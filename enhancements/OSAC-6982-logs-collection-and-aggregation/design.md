---
title: admins-search-platform-logs
authors: [Amit Oren]
creation-date: 2026-12-01
last-updated: 2026-12-03
tracking-link: [https://redhat.atlassian.net/browse/OSAC-6982]
prd: prd.md
---

# Admins search platform logs

OSAC adds one log store on the management cluster. A `ClusterLogForwarder` on the management cluster collects the management cluster's node, kubelet, and control-plane logs, the OSAC namespaces, and each provisioned cluster's HostedCluster control-plane logs; a forwarder in every OSAC-provisioned cluster collects that cluster's node journals and kubelet. Both write to a `LokiStack` and drop any line that matches a configured secret pattern. A new log gate puts the store behind the Loki read API, with one Route for Cloud Provider Admins and one for Cloud Infrastructure Admins, and admins can filter by cluster; both admins can search the retention window, 30 days by default, and see when each cluster and source last sent a log. Each provisioned cluster gets its collector from a platform job after the cluster is Ready, and existing Ready clusters are backfilled.

Design for logs collection and aggregation (OSAC-6982). See [PRD](prd.md).

## Today and with this design

| | Today | With this design |
|---|---|---|
| Where logs live | Pod and node local; rotation deletes them | One `LokiStack`, 30 days by default |
| Provisioned clusters | Each cluster's logs stay on its nodes | Their infrastructure logs land in the same store |
| Admin search | `oc logs` and `oc adm node-logs`, one source at a time | Loki read API through two gated Routes, filtered by cluster |
| Lines with secrets | Stored as emitted wherever they land | Dropped before storage when a pattern matches |
| Collection gaps | Not visible | `/sources` shows the newest log per cluster and source |

## How it works

```mermaid
flowchart LR
    subgraph MGMT["Management cluster"]
        NODES["Node journals"]
        CLF["ClusterLogForwarder (new)"]
        LS["LokiStack (new)"]
        GATE["Log gate (new)"]
    end
    subgraph PROV["Provisioned cluster"]
        NODES2["Node journals"]
        CLF2["ClusterLogForwarder (new)"]
    end
    S3[("Object store (S3 API)")]
    ADM(["Admins"])
    NODES --> CLF
    CLF -->|"drop + write"| LS
    NODES2 --> CLF2
    CLF2 -->|"Route + token"| LS
    LS --> S3
    ADM -->|"Loki API"| GATE
    GATE -->|"read"| LS
    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class CLF,CLF2,LS,GATE new
```

- **Collect.** Forwarders on the management cluster and in every provisioned cluster send infrastructure logs; the management forwarder also sends the three OSAC namespaces.
- **Store.** The `LokiStack` keeps one tenant in an S3 bucket for 30 days.
- **Query.** The gate authenticates both admin roles and proxies Loki reads, with an optional cluster filter.
- **Report.** `/sources` returns the newest log per cluster and source.

Each step has its own section below.

## Definitions

- **`ClusterLogForwarder`**: the Logging operator resource that selects logs and sends them to an output.
- **`LokiStack`**: the Loki Operator resource that runs the store and its authenticated gateway.
- **Log gate**: the Deployment that authenticates the two admin logins and proxies Loki reads and `/sources`.
- **Provisioned cluster**: a cluster created from an OSAC `ClusterOrder`.
- **Service CA**: the cluster certificate authority that signs the gateway certificate.
- **Tenant**: an isolated log namespace inside a `LokiStack`; this design uses one.

## Collect

1. **The installer subscribes to the Loki Operator and the Red Hat OpenShift Logging Operator.** It waits for the `LokiStack` and `ClusterLogForwarder` CRDs before the chart creates the store and the controller creates the management forwarder. The installer installs OSAC-6980's `osac-observability` chart and image first; this EP extends that chart with the logs resources and adds the log-gate binary to the image.
2. **The management forwarder reads the base inputs and one HostedCluster input per provisioned cluster.** The base `infrastructure` input covers node journals, kubelet, and OpenShift control-plane components; the base `application` input covers only the `osac`, `osac-csi`, and `osac-observability` namespaces, so tenant namespaces are not collected. The controller adds `<status.clusterReference.namespace>-<status.clusterReference.hostedClusterName>` as a separate application pipeline labelled with the OSAC cluster ID, and every base record gets `cluster: management`.
3. **A `drop` filter tests each configured pattern against the log message.** A matching record is dropped before it reaches the store; the pattern list is empty by default, so nothing is dropped until a Cloud Infrastructure Admin sets it.
4. **All logs share one tenant.** The outputs point at the `LokiStack` gateway path `/api/logs/v1/application`; the `LokiStack` runs in `openshift-logging` with `tenants.mode: openshift-logging`, and the `infrastructure` tenant stays empty.
5. **The `ClusterOrder` controller deploys the guest collector from a post-ready AAP job.** After a cluster is Ready, the controller creates its writer account, lists the cluster's Nodes, and launches a job that installs the Logging operator and a `ClusterLogForwarder`; the job uses the `infrastructure` input, the same patterns, and `cluster: <OSAC cluster ID>` in the output label keys, and the controller backfills every Ready cluster without a successful logging job. The job name includes the config generation, and the controller appends each attempt to a `status.loggingJobs` list of the existing `JobStatus` type, bounded by the existing job-history limit, and sets a `LoggingReady` condition that is True on success and False with a job-state reason while running or failed; the fulfillment API does not project the field. A failed job is recreated with exponential backoff, a superseded running job finishes and the new generation is queued, and every reconcile re-checks the guest forwarder and writes a per-cluster inventory ConfigMap listing the node names for the gate.

## Store

6. **The `LokiStack` uses size `1x.extra-small` by default,** with an installer override.
7. **The store writes chunks and index to one bucket through an existing Secret in `openshift-logging`.** The Secret has `bucketnames`, `endpoint`, `access_key_id`, `access_key_secret`, and `region`; a pre-install check fails when logs are enabled and the Secret is missing.
8. **One global retention window applies to every stream.** It is 30 days by default, and zero fails the render; the chart gives the same value to the `LokiStack` and the gate. The compactor deletes older chunks in the background.

## Query

9. **Two Routes reach the log gate.** `loki-query-admin` authenticates the OSAC Keycloak issuer and the `osac-ui,osac-cli` audience, then checks the caller's role bindings in the fulfillment API for `cloud-provider-admin` using the caller's token; it does not read a Keycloak realm role, and the gate needs no fulfillment RBAC. `loki-query-admin-openshift` checks a TokenReview and a SubjectAccessReview for group `osac-cloud-infrastructure-admins`; neither Route offers a browser sign-in.
10. **The gate accepts seven read paths and exposes the cluster label as `cluster`.** It forwards `GET` on `query`, `query_range`, `labels`, `label/<name>/values`, `series`, `index/stats`, and `status/buildinfo`, plus form-encoded `POST` on the query and listing paths; any other `/loki/api/v1` path gets 501, and `/sources` is a gate endpoint served on both Routes. The `openshiftLabels` filter stores the external `cluster` value as `openshift.labels.cluster`, which the output maps to `openshift_labels_cluster`; the gate rewrites a `cluster` selector and label listing to that stored label, so one query covers the management cluster and every provisioned cluster.
11. **The gate keeps every query inside the retention window.** It moves `start` forward to now minus the window. When an instant query's `time` is older than the window, or both `start` and `end` are older, it returns an empty result in Loki's response shape without calling the store; it does not move `time` to the boundary.
12. **A request without a token gets 401; a valid token without the required role or group gets 403; an unreachable store gets 503.** An empty search is a 200 with no streams, never an error.
13. **The gate calls the gateway with its own ServiceAccount token and the service CA.** A `ClusterRoleBinding` grants it `get` on the same `application` and `logs` resource; the admin's token stops at the gate.

## Sources

14. **`GET /sources` returns one entry per cluster, node, and log type,** named `<cluster>/<node>/<log type>`, with the newest log time in the retention window or null; null means the source sent no log in the window. The expected set is the management cluster plus every Ready `ClusterOrder`: management sources are every Node for `infrastructure` and the Nodes running the three OSAC namespaces' pods and the HostedCluster control-plane pods for `application`, a provisioned cluster's expected nodes come from the inventory the controller writes, and its log type is `infrastructure`; each source is `(cluster, node, log_type)`, so pods and components on one node share the node's source. For each expected source, the gate runs a backward `query_range` with `limit=1` on `openshift_labels_cluster`, `kubernetes_host`, and `log_type` through a fixed-size worker pool with a 30-second timeout, caches the result for 5 minutes, and returns null when the query has no entry; a cluster with no inventory returns one `<cluster>//` entry with null.
15. **When the API or store is unreachable, `/sources` returns 503.** It does not return an empty list, because that would look like every source stopped.

## Failures

| Failure | Behavior | Recovery | User sees |
|---|---|---|---|
| A guest logging job fails | The cluster stays Ready; the job is failed in `status.loggingJobs` | The controller retries with backoff on the next reconcile | No logs for that cluster; `/sources` returns null |
| The store is unreachable or full | The forwarder retries from its buffer; the store rejects writes when full and the oldest records drop when the buffer fills | Restore the store or free capacity | A gap in the stored logs |
| A provisioned cluster loses connectivity | The forwarder retries from its buffer | The buffer drains when the link returns | A gap in that cluster's logs |
| The controller restarts during backfill | The job name includes the config generation, so a running job is adopted; a failed job is recreated and a superseded running job finishes | Backfill resumes | No duplicate collectors |
| The patterns or retention change | The chart updates `osac-observability-logs-config`; a generation change re-runs the job for Ready clusters and rewrites each guest forwarder | The job applies the new settings | Existing clusters converge |
| The operators or store are not ready | The Helm release waits and fails | Fix the Subscription or Secret and upgrade | The release stays failed; no forwarder is created |
| The bucket Secret becomes invalid | The store stops accepting writes | Fix the Secret and restart the store | New logs are missing; old logs remain |

## Guard rails

- **The controller names the account and token by cluster and the job by cluster and config generation.** A restart or a concurrent reconcile adopts the existing objects.
- **Collector delivery is at-least-once.** A retry can store a duplicate line; the store keeps both.
- **Deleting a `ClusterOrder` runs the existing finalizer, which removes its HostedCluster pipeline from the management forwarder, deletes its account, token Secret, and inventory ConfigMap, retries until cleanup succeeds, and tolerates already-missing objects.** The finalizer is removed only after cleanup; the guest collector is deleted with the cluster.

## Security

- **Only the two admin roles read the store.** The gateway is reachable only from the collectors, the gate, and the ingress router on the write Route; NetworkPolicies allow those and the Loki components, and nothing else. The write Route exposes only the application tenant's push path.
- **Every forwarder writes with a write-only account.** The management collector uses `logcollector`; the controller creates a ServiceAccount per provisioned cluster in `openshift-logging`, grants it `create` on `loki.grafana.com` resource `application`, name `logs`, and puts its token in a Secret; the account, token Secret, and inventory ConfigMap carry `osac.openshift.io/owner-reference` to the order. The gateway checks the token with a TokenReview and a SubjectAccessReview; the logging job writes the token and the write Route's CA into a Secret in the cluster, and the forwarder reads both. Deleting the account revokes the cluster.
- **Collection excludes tenant namespaces.** The management forwarder collects the three OSAC namespaces and the HostedCluster control-plane namespaces, and every guest forwarder uses the `infrastructure` input only. Both admin roles read every stream; there is no tenant route. No new CRDs are added, so tenant and owner annotations do not apply to log data.
- **Secret lines are dropped before storage when a configured pattern matches.** A secret that matches no pattern can still reach the store, as the PRD states.
- **The object-store Secret is created outside the chart.** Credentials are never in installer values.
- **Node names and cluster IDs appear only in `/sources` and log labels,** behind the same two admin logins.

## Risks and observability

| Risk | Mitigation |
|---|---|
| The write token is long-lived | Revocation is deleting the account; rotation is a follow-up. |
| Redaction is empty by default | No line is dropped until an admin sets patterns; the API section states the default. |
| A failed backfill is not alerted | The order's job history and `/sources` show it; OSAC-6990 owns pipeline alerts. |

The gate exposes request and 5xx counts, the controller records logging-job failures in `status.loggingJobs`, and `/sources` shows the newest log age. The collectors and the `LokiStack` expose their own metrics to the existing monitoring, and alerts on those and on store capacity are OSAC-6990. A management-cluster compromise exposes every collected log; centralizing adds blast radius without a second trust boundary. Disabling logs removes the Helm-managed store, gate, and Routes and makes the controller remove each guest forwarder, account, and HostedCluster pipeline; the S3 bucket and its data remain.

## Where the code goes

- **New:** the guest collector AAP job and Ansible role; the management `ClusterLogForwarder`, per-cluster ServiceAccount, token, node inventory ConfigMap, `status.loggingJobs` field, and backfill in the `ClusterOrder` controller; the `osac-observability` chart from OSAC-6980, which this design extends with the write Route, `LokiStack`, collector token Secret, logs ConfigMap, log gate workloads, read Routes, RBAC (including a cluster-wide `ClusterOrder` list, a management-cluster `Node` list, the inventory ConfigMaps, the three OSAC namespaces' pods, and the HostedCluster control-plane pods), and NetworkPolicies; the log-gate binary is added to that chart's image; the two operator Subscriptions and wait hooks in `osac-deps`; the `global.observability.logs` values and schema.
- **Changed:** the `osac-operator` `ClusterOrder` controller, which creates and owns the management `ClusterLogForwarder`, watches the chart's `osac-observability-logs-config` ConfigMap for settings, backfill, and disable, adds each Ready cluster's HostedCluster control-plane pipeline, runs the finalizer cleanup, and records `status.loggingJobs`; the `ClusterOrder` CRD `loggingJobs` field; the `osac-aap` job templates and roles; the OSAC-6980 `osac-observability` image build, which adds the log-gate binary; and the umbrella chart values and schema.
- **Unchanged:** the fulfillment API, CLI, and UI; the component charts, because every component already writes to its container log; the tenant workloads in provisioned clusters.

## API

| # | Route | Login | Clients |
|---|---|---|---|
| 1 | `loki-query-admin` | OSAC Keycloak authentication; fulfillment role `cloud-provider-admin` | Loki clients with a bearer token |
| 2 | `loki-query-admin-openshift` | OpenShift login, group `osac-cloud-infrastructure-admins` | Loki clients with a bearer token |

3. `GET` on `/loki/api/v1/query`, `/query_range`, `/labels`, `/label/<name>/values`, `/series`, `/index/stats`, and `/status/buildinfo`; form-encoded `POST` on `query`, `query_range`, `series`, `labels`, and `label/<name>/values`. Both Routes also serve `GET /sources`.
4. `{cluster="<cluster ID>"}` selects one provisioned cluster; `{cluster="management"}` selects the management cluster.
5. `GET /sources` returns `[{"source":"<cluster>/<node>/<log type>","lastLogAt":"..."}]`; a source with no log in the retention window has `lastLogAt: null`, and a cluster with no inventory returns `[{"source":"<cluster>//","lastLogAt":null}]`.
6. Provisioned clusters write to the `loki-write` Route with their per-cluster token; admins do not use it.
7. Installer settings: `global.observability.logs.enabled`, `.retentionDays` (30), `.redactionPatterns` (empty), `.lokistackSize` (`1x.extra-small`), `.objectStorageSecret` (required).

## Alternatives

- **Two tenants or a self-managed Loki:** two tenants would make the gate merge results, and self-managed Loki moves schema and retention onto OSAC; one operator-managed tenant is simpler.
- **A Vector collector:** it gives mask-in-place and heartbeats, but adds a custom collector; the Logging operator's drop meets the PRD with less code.
- **An mTLS write proxy:** it gives short-lived credentials, but adds a proxy and certificate lifecycle; per-cluster tokens reuse the gateway's auth and are write-only.

## Not in this design

Tenant workload logs and tenant access, OSAC-6488 imported clusters, VM guest OS and bare-metal logs, alerting, audit, must-gather, metrics, and traces. Milestone, Enclave Wizard schema, documentation, and E2E coverage are deferred to implementation planning under OSAC-6982.
