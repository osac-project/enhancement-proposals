# Admins search platform logs

OSAC adds one log store on the management cluster. A `ClusterLogForwarder` on the management cluster and one in every OSAC-provisioned cluster send node journals, kubelet, and OpenShift control-plane logs to a `LokiStack`, and drop any line that matches a configured secret pattern. A new log gate puts the store behind the Loki read API, with one Route for Cloud Provider Admins and one for Cloud Infrastructure Admins, and admins can filter by cluster. Both admins can search the last 30 days and see when each cluster and source last sent a log. Each provisioned cluster gets its collector from a platform job after the cluster is Ready, and existing Ready clusters are backfilled.

Design for logs collection and aggregation (OSAC-6982).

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
- **Provisioned cluster**: a cluster created from an OSAC `ClusterOrder`.
- **OLM**: Operator Lifecycle Manager, which installs and upgrades the operators.
- **Service CA**: the cluster certificate authority that signs the gateway certificate.
- **Tenant**: an isolated log namespace inside a `LokiStack`; this design uses one.

## Collect

1. **The installer subscribes to the Loki Operator and the Red Hat OpenShift Logging Operator.** It waits for the `LokiStack` and `ClusterLogForwarder` CRDs before it creates either resource.
2. **The management forwarder reads two inputs and stamps the management cluster.** `infrastructure` covers node journals, kubelet, and OpenShift control-plane components; `application` covers only the `osac`, `osac-csi`, and `osac-observability` namespaces, so tenant namespaces are not collected. Every record gets `cluster: management`.
3. **A `drop` filter tests each configured pattern against the log message.** A matching record is dropped before it reaches the store; the pattern list is empty by default, so nothing is dropped until a Cloud Infrastructure Admin sets it.
4. **All logs share one tenant.** The outputs point at the `LokiStack` gateway path `/api/logs/v1/application`; the `LokiStack` runs in `openshift-logging` with `tenants.mode: openshift-logging`, and the `infrastructure` tenant stays empty.
5. **The `ClusterOrder` controller deploys the guest collector from a post-ready AAP job.** After a cluster is Ready, the controller creates its writer account and launches a job that installs the Logging operator and a `ClusterLogForwarder`; the job uses the `infrastructure` input, the same patterns, and `cluster: <OSAC cluster ID>` in the output label keys, and the controller backfills every Ready cluster without a successful logging job. A failed job leaves the cluster Ready and appears in the order's job history.

## Store

6. **The `LokiStack` uses size `1x.extra-small` by default,** with an installer override.
7. **The store writes chunks and index to one bucket through an existing Secret in `openshift-logging`.** The Secret has `bucketnames`, `endpoint`, `access_key_id`, `access_key_secret`, and `region`; a pre-install check fails when logs are enabled and the Secret is missing.
8. **One global retention window applies to every stream.** It is 30 days by default, and zero fails the render; the chart gives the same value to the `LokiStack` and the gate. The compactor deletes older chunks in the background.

## Query

9. **Two Routes reach the log gate.** `loki-query-admin` uses OSAC Keycloak and role `cloud-provider-admin`; `loki-query-admin-openshift` uses OpenShift login and group `osac-cloud-infrastructure-admins`. Neither Route offers a browser sign-in.
10. **The gate accepts seven read paths and exposes the cluster label as `cluster`.** It forwards `GET` on `query`, `query_range`, `labels`, `label/<name>/values`, `series`, `index/stats`, and `status/buildinfo`, plus form-encoded `POST` on the query and listing paths; any other path gets 501. It rewrites a `cluster` selector and label listing to the stored `openshift_labels_cluster` label, so one query covers the management cluster and every provisioned cluster.
11. **The gate keeps every query inside the retention window.** It moves `start` forward to now minus the window, or `time` for an instant query. When `start` and `end` are both older than the window, it returns an empty result in Loki's response shape without calling the store.
12. **A request without a token gets 401; a valid token without the required role or group gets 403; an unreachable store gets 503.** An empty search is a 200 with no streams, never an error.
13. **The gate calls the gateway with its own ServiceAccount token and the service CA.** A `ClusterRoleBinding` grants it `get` on the same `application` and `logs` resource; the admin's token stops at the gate.

## Sources

14. **`GET /sources` returns one entry per cluster and source,** named `<cluster>/<node>/<log type>`, with the newest log time in the last 24 hours or null. The gate lists Ready `ClusterOrder` objects for the expected clusters, reads `openshift_labels_cluster`, `kubernetes_host`, and `log_type` values from the store, and caches the answer for 5 minutes; a cluster with no logs returns a null entry.
15. **When the API or store is unreachable, `/sources` returns 503.** It does not return an empty list, because that would look like every source stopped.

## Security

- **Only the two admin roles read the store.** The gateway is cluster-internal; NetworkPolicies allow the collectors, the gate, and the Loki components, and nothing else.
- **Every forwarder writes with a write-only account.** The management collector uses `logcollector`; the controller creates a ServiceAccount per provisioned cluster in `openshift-logging`, grants it `create` on the `application` tenant, and puts its token in a Secret. Deleting the account revokes the cluster.
- **The write Route reaches the gateway, not the read gate.** It serves the application tenant's push path, and the per-cluster token is its only credential. The token is long-lived; rotating it is out of scope.
- **Collection excludes tenant namespaces.** The management application input lists three OSAC namespaces, and every guest forwarder uses the `infrastructure` input only.
- **Secret lines are dropped before storage when a configured pattern matches.** A secret that matches no pattern can still reach the store, as the PRD states.
- **The object-store Secret is created outside the chart.** Credentials are never in installer values.
- **Node names and cluster IDs appear only in `/sources` and log labels,** behind the same two admin logins.

## Where the code goes

- **New:** the guest collector AAP job and Ansible role; the per-cluster ServiceAccount, token, logging-job history, and backfill in the `ClusterOrder` controller; the write Route, `LokiStack`, forwarder, collector token Secret, log gate binary, gate workloads, read Routes, RBAC (including a cluster-wide `ClusterOrder` and `Node` list), and NetworkPolicies, all from the `osac-observability` chart; the two operator Subscriptions and wait hooks in `osac-deps`; the `global.observability.logs` values and schema.
- **Changed:** the `ClusterOrder` controller, the `osac-aap` job templates and roles, the `osac-observability` image build, and the umbrella chart values and schema.
- **Unchanged:** the fulfillment API, CLI, and UI; the component charts, because every component already writes to its container log; the tenant workloads in provisioned clusters.

## API

| Route | Login | Clients |
|---|---|---|
| `loki-query-admin` | OSAC Keycloak, role `cloud-provider-admin` | Loki clients with a bearer token |
| `loki-query-admin-openshift` | OpenShift login, group `osac-cloud-infrastructure-admins` | Loki clients with a bearer token |

- `GET` on `/loki/api/v1/query`, `/query_range`, `/labels`, `/label/<name>/values`, `/series`, `/index/stats`, and `/status/buildinfo`; form-encoded `POST` on `query`, `query_range`, `series`, `labels`, and `label/<name>/values`.
- `{cluster="<cluster ID>"}` selects one provisioned cluster; `{cluster="management"}` selects the management cluster.
- `GET /sources` returns `[{"source":"<cluster>/<node>/<log type>","lastLogAt":"..."}]`; `lastLogAt` is null when no log arrived in 24 hours.
- Provisioned clusters write to the `loki-write` Route with their per-cluster token; admins do not use it.
- Installer settings: `global.observability.logs.enabled`, `.retentionDays` (30), `.redactionPatterns` (empty), `.lokistackSize` (`1x.extra-small`), `.objectStorageSecret` (required).

## Alternatives

- **Two tenants or a self-managed Loki:** two tenants would make the gate merge results, and self-managed Loki moves schema and retention onto OSAC; one operator-managed tenant is simpler.
- **A Vector collector:** it gives mask-in-place and heartbeats, but adds a custom collector; the Logging operator's drop meets the PRD with less code.
- **An mTLS write proxy:** it gives short-lived credentials, but adds a proxy and certificate lifecycle; per-cluster tokens reuse the gateway's auth and are write-only.

## Not in this design

Tenant workload logs and tenant access, OSAC-6488 imported clusters, VM guest OS and bare-metal logs, alerting, audit, must-gather, metrics, and traces.
