---
title: admins-search-platform-logs
authors: [Amit Oren]
creation-date: 2026-12-01
last-updated: 2026-12-20
tracking-link: [https://redhat.atlassian.net/browse/OSAC-6982]
prd: prd.md
---

# Admins search platform logs

OSAC keeps the log store on the management cluster and adopts ACM's collectors for every cluster. The ACM hub admin turns on logs in the `MultiClusterObservability` resource and owns one `ClusterLogForwarder` spec per cluster on the hub, and MCOA, the multicluster observability add-on, installs the Cluster Logging Operator on each managed cluster, renders a forwarder from that spec, and copies the write token. Every record carries a `cluster` label, a matching secret pattern is dropped before storage, and a new log gate puts the store behind the Loki read API with one Route per admin role, so both admins can search all clusters, filter by cluster, and see when each source last sent a log.

Design for logs collection and aggregation (OSAC-6982). See [PRD](prd.md).

## Today and with this design

| | Today | With this design |
|---|---|---|
| Collection | Per-cluster collector installed by hand | MCOA renders one forwarder per managed cluster from a hub spec |
| Where logs live | Pod and node local; rotation deletes them | One `LokiStack`, 30 days by default |
| Provisioned clusters | Each cluster's logs stay on its nodes | Their infrastructure logs land in the same store |
| Admin search | `oc logs` and `oc adm node-logs`, one source at a time | Loki read API through two gated Routes, filtered by cluster |
| Collection gaps | Not visible | `/sources` shows the newest log per cluster and source |

## How it works

```mermaid
flowchart LR
    subgraph HUB["ACM hub"]
        MCO["MCO + MCOA"]
        SPECS["Per-cluster CLF specs (new)"]
    end
    subgraph MGMT["Management cluster (a spoke)"]
        NODES["Node journals"]
        CLF["mcoa-instance forwarder (new)"]
        LS["LokiStack (new)"]
        GATE["Log gate (new)"]
    end
    subgraph PROV["Provisioned cluster"]
        NODES2["Node journals"]
        CLF2["mcoa-instance forwarder (new)"]
    end
    S3[("Object store (S3 API)")]
    ADM(["Admins"])
    SPECS -->|"render"| MCO
    MCO -->|"install + spec"| CLF
    MCO -->|"install + spec"| CLF2
    NODES --> CLF
    NODES2 --> CLF2
    CLF -->|"drop + write"| LS
    CLF2 -->|"Route + token"| LS
    LS --> S3
    ADM -->|"Loki API"| GATE
    GATE -->|"read"| LS
    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class SPECS,CLF,CLF2,LS,GATE new
```

- **Enable.** The ACM hub admin turns on logs, and OSAC installs the store, the write Route, and the gate on the management cluster.
- **Collect.** The admin owns one `ClusterLogForwarder` spec per cluster on the hub; MCOA renders the forwarder on each cluster and writes to the store.
- **Query.** The gate authenticates both admin roles and proxies Loki reads, with an optional cluster filter.
- **Report.** `/sources` returns the newest log per cluster and source.

Each step has its own section below.

## Definitions

- **ACM hub**: the cluster running Red Hat Advanced Cluster Management; it is the management cluster or a separate cluster, decided at deployment.
- **MCO/MCOA**: the ACM operators that run observability on the hub and render a collector on each managed cluster.
- **`mcoa-instance`**: the `ClusterLogForwarder` MCOA renders on a managed cluster.
- **`LokiStack`**: the Loki Operator resource that runs the store and its authenticated gateway.
- **Log gate**: the Deployment that authenticates the two admin logins and proxies Loki reads and `/sources`.
- **Provisioned cluster**: a cluster created from an OSAC `ClusterOrder`.

## Enable

1. **The ACM hub admin turns on logs in the `MultiClusterObservability` resource.** `capabilities.platform.logs.collection.enabled` makes MCO install MCOA on the hub; `userWorkloads.logs.collection.clusterLogForwarder.enabled` admits the application input. The admin gives the required `storageConfig.metricObjectStorage` Secret. The design needs an ACM release where MCOA logs is supported and the MCOA cross-namespace secret check (CVE-2026-89060) is fixed.
2. **The admin places MCOA on the management cluster and every OSAC-provisioned cluster.** The `ClusterManagementAddOn` placement selects clusters by an OSAC label; imported clusters (OSAC-6488) and tenant workloads are left out. A placement that selects every cluster by default is the admin's choice to avoid. The management cluster must be a managed cluster of the hub in both topologies.
3. **OSAC installs the Loki Operator, the `LokiStack`, the `loki-write` Route, and the log gate on the management cluster.** The installer installs OSAC-6980's `osac-observability` chart and image first; this EP extends that chart with the logs resources and adds the log-gate binary to the image. A pre-install check fails when logs are enabled and the object-store Secret is missing. Loki Operator remains the store's operator everywhere; MCOA may install the Loki Operator on the hub for its own use.

## Collect

4. **The ACM hub admin owns one `ClusterLogForwarder` spec per cluster on the hub.** MCOA copies only a spec in `open-cluster-management-observability` (shared) or in the cluster's `ManagedClusterAddOn` namespace (per-cluster). OSAC ships one template per role: a provisioned cluster's spec takes the `infrastructure` input, the patterns, and `cluster: <OSAC cluster ID>`; the management cluster's spec takes `infrastructure`, the `osac`, `osac-csi`, and `osac-observability` namespaces, and one pipeline per HostedCluster control-plane namespace labelled with its OSAC cluster ID. The admin re-applies the management spec when clusters are created or deleted.
5. **MCOA installs the Cluster Logging Operator and renders `mcoa-instance` on each managed cluster.** MCOA creates the spoke-side `mcoa-logcollector` ServiceAccount and binds the logging ClusterRoles. The spoke forwards its logs to the store.
6. **A `drop` filter tests each configured pattern against the log message.** A matching record is dropped before it reaches the store; the pattern list is empty by default, so nothing is dropped until a Cloud Infrastructure Admin sets it.
7. **All logs share one tenant.** Spokes write with the `loki` output to the `loki-write` Route with a per-cluster token; the management cluster may use the in-cluster `lokiStack` output. The `LokiStack` runs in `openshift-logging` with `tenants.mode: openshift-logging`, and the `infrastructure` tenant stays empty.
8. **Every provisioned cluster gets a write-only ServiceAccount on the management cluster.** The `ClusterOrder` controller keeps creating it and grants `create` on `loki.grafana.com` resource `application`, name `logs`; the account, its token Secret on the hub, and the inventory ConfigMap carry `osac.openshift.io/owner-reference` to the order. The hub admin puts the token Secret and the write Route's CA ConfigMap in the cluster's `ManagedClusterAddOn` namespace, and MCOA copies both to the spoke; deleting the account revokes the cluster. Rotation is out of scope.

## Store

9. **The `LokiStack` uses size `1x.extra-small` by default, with an installer override, and writes chunks and index to one bucket.** The bucket is reached through an existing Secret in `openshift-logging` with `bucketnames`, `endpoint`, `access_key_id`, `access_key_secret`, and `region`.
10. **One global retention window applies to every stream.** It is 30 days by default, and zero fails the render; the chart gives the same value to the `LokiStack` and the gate. The compactor deletes older chunks in the background.

## Query

11. **Two Routes reach the log gate.** `loki-query-admin` authenticates the OSAC Keycloak issuer and the `osac-ui,osac-cli` audience, then checks the caller's role bindings in the fulfillment API for `cloud-provider-admin` using the caller's token; it does not read a Keycloak realm role, and the gate needs no fulfillment RBAC. `loki-query-admin-openshift` checks a TokenReview and a SubjectAccessReview for group `osac-cloud-infrastructure-admins`; neither Route offers a browser sign-in.
12. **The gate accepts seven read paths and exposes the cluster label as `cluster`.** It forwards `GET` on `query`, `query_range`, `labels`, `label/<name>/values`, `series`, `index/stats`, and `status/buildinfo`, plus form-encoded `POST` on the query and listing paths; any other `/loki/api/v1` path gets 501, and `/sources` is a gate endpoint served on both Routes. The gate rewrites a `cluster` selector and label listing to the stored `openshift_labels_cluster` label, so one query covers the management cluster and every provisioned cluster.
13. **The gate keeps every query inside the retention window.** It moves `start` forward to now minus the window. When an instant query's `time` is older than the window, or both `start` and `end` are older, it returns an empty result in Loki's response shape without calling the store; it does not move `time` to the boundary.
14. **A request without a token gets 401; a valid token without the required role or group gets 403; an unreachable store gets 503.** An empty search is a 200 with no streams, never an error.

## Sources

15. **`GET /sources` returns one entry per cluster, node, and log type,** named `<cluster>/<node>/<log type>`, with the newest log time in the retention window or null; null means the source sent no log in the window. The expected set is the management cluster plus every Ready `ClusterOrder`: management sources are every Node for `infrastructure` and the Nodes running the OSAC namespaces' pods and the HostedCluster control-plane pods for `application`, a provisioned cluster's expected nodes come from the inventory the controller writes, and its log type is `infrastructure`; each source is `(cluster, node, log_type)`, so pods and components on one node share the node's source. For each expected source, the gate runs a backward `query_range` with `limit=1`, in a fixed-size worker pool with a 30-second timeout, and caches the result for 5 minutes.
16. **When the API or store is unreachable, `/sources` returns 503.** It does not return an empty list, because that would look like every source stopped. A cluster with no inventory returns one null entry.

## Failures

| Failure | Behavior | Recovery | User sees |
|---|---|---|---|
| A cluster's spec is missing or wrong | MCOA keeps its last rendered forwarder; no spec, no forwarder | The admin applies the spec | No logs or a wrong `cluster` label; `/sources` shows null |
| The store is unreachable or full | The forwarder retries from its buffer; the store rejects writes when full and the oldest records drop when the buffer fills | Restore the store or free capacity | A gap in the stored logs |
| A provisioned cluster loses connectivity | The forwarder retries from its buffer | The buffer drains when the link returns | A gap in that cluster's logs |
| The patterns or retention change | The chart updates `osac-observability-logs-config`; the admin re-applies the affected specs | MCOA re-renders the forwarders | Existing clusters converge |
| MCOA or the Cluster Logging Operator is not ready | No forwarder is rendered on the affected clusters; OSAC's release waits only for the Loki Operator | The admin fixes the MCO CR or the subscription | No logs for those clusters; `/sources` shows null |
| The bucket Secret becomes invalid | The store stops accepting writes | Fix the Secret and restart the store | New logs are missing; old logs remain |

## Guard rails

- **Collector delivery is at-least-once.** A retry can store a duplicate line; the store keeps both.
- **Deleting a `ClusterOrder` runs the existing finalizer, which deletes its account, inventory ConfigMap, and hub token Secret, retries until cleanup succeeds, and tolerates already-missing objects.** The admin removes the spec; MCOA removes the spoke forwarder with the cluster.

## Security

- **Only the two admin roles read the store.** The gateway is reachable only from the collectors, the gate, and the ingress router on the write Route; NetworkPolicies allow those and the Loki components, and nothing else. The gate reads with its own ServiceAccount token and the service CA; the admin's token stops at the gate. The write Route exposes only the application tenant's push path.
- **Every forwarder writes with a write-only account.** The management collector uses `logcollector` or MCOA's spoke ServiceAccount; every provisioned cluster uses its per-cluster ServiceAccount. The gateway checks the token with a TokenReview and a SubjectAccessReview; deleting the account revokes the cluster.
- **Collection excludes tenant namespaces.** Every spec limits its application input to the named OSAC namespaces and HostedCluster namespaces. Both admin roles read every stream; there is no tenant route.
- **Secret lines are dropped before storage when a configured pattern matches.** A secret that matches no pattern can still reach the store, as the PRD states.
- **The object-store Secret is created outside the chart.** Credentials are never in installer values.
- **Hub-side configs and Secrets live only in the allowed namespaces,** `open-cluster-management-observability` or the cluster's `ManagedClusterAddOn` namespace; MCOA rejects anything else. Keep unrelated hub credentials out of them.

## Risks and observability

| Risk | Mitigation |
|---|---|
| The admin-owned spec lifecycle drifts | `/sources` nulls show it; the spec template is in the EP |
| The write token is long-lived | Revocation is deleting the account; rotation is a follow-up |
| MCOA logs support varies by ACM release | The enable step pins the minimum release |

The gate exposes request and 5xx counts, and `/sources` shows the newest log age. The collectors and the `LokiStack` expose their own metrics to the existing monitoring, and alerts on those and on store capacity are OSAC-6990. A management-cluster compromise exposes every collected log; centralizing adds blast radius without a second trust boundary. Disabling logs removes the Helm-managed store, gate, Routes, and per-cluster accounts; the S3 bucket and its data remain.

## Where the code goes

- **New:** the `osac-observability` chart from OSAC-6980, extended with the write Route, `LokiStack`, logs ConfigMap, log gate workloads, read Routes, RBAC (including a cluster-wide `ClusterOrder` list, a management-cluster `Node` list, the inventory ConfigMaps, the OSAC namespaces' pods, and the HostedCluster control-plane pods), and NetworkPolicies; the log-gate binary in that chart's image; the Loki Operator Subscription and wait hooks in `osac-deps`; the spec templates in this EP; the `global.observability.logs` values and schema.
- **Changed:** the `osac-operator` `ClusterOrder` controller, which creates each cluster's write account and inventory ConfigMap and cleans them up in the finalizer; the OSAC-6980 image build, which adds the log-gate binary.
- **Unchanged:** the fulfillment API, CLI, and UI; the AAP job templates and roles; the `ClusterOrder` CRD; the tenant workloads in provisioned clusters; the Loki Operator, Cluster Logging Operator, MCO, and MCOA, which ACM owns.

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

- **Keep OSAC's own collector (the AAP job):** it needs no hub admin and backfills itself, but OSAC runs one collector per cluster that MCOA already provides.
- **Put the store on the ACM hub:** one observability host, but OSAC's gate, admin auth, and `ClusterOrder` listing become hub-side and need hub admin rights OSAC does not have.
- **A shared spec for every spoke:** one object to maintain, but every cluster gets the same `cluster` label and the filter breaks.

## Not in this design

Tenant workload logs and tenant access, OSAC-6488 imported clusters, VM guest OS and bare-metal logs, alerting, audit, must-gather, metrics, and traces; token rotation; the OSAC-6980 metrics revision that follows from adopting MCO's Thanos.
