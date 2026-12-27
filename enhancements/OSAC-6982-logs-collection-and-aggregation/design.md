---
title: admins-search-platform-logs
authors: [Amit Oren]
creation-date: 2026-12-01
last-updated: 2026-12-27
tracking-link: [https://redhat.atlassian.net/browse/OSAC-6982]
prd: prd.md
---

# Admins search platform logs

OSAC keeps the log store and the query gate on the management cluster, and adds an OpenTelemetry (OTel) Collector gateway there that is the only writer to the store. Every collector sends to the gateway with the OpenTelemetry Protocol (OTLP), and the gateway checks each writer against OSAC inventory, maps it and its HostedCluster namespace to a cluster ID, and rejects unknown, revoked, or conflicting writers. ACM owns collector deployment: MCOA or ACM policies render the forwarder on every provider cluster, and provisioned CaaS worker clusters are enrolled in ACM so the same policies reach them. Both admin roles query the same store through the Loki read API, filter by cluster, and see when each source last sent a log.

Design for logs collection and aggregation (OSAC-6982). See [PRD](prd.md).

## Today and with this design

| | Today | With this design |
|---|---|---|
| Where logs live | Pod and node local; rotation deletes them | One `LokiStack`, 30 days by default |
| Who writes to the store | Nobody; logs stay local | The OTel gateway only; collectors never hold Loki credentials |
| Collector ownership | None | ACM on every provider cluster; the management cluster's own forwarder runs as `local-cluster` |
| Admin search | `oc logs` and `oc adm node-logs`, one source at a time | Loki read API through two gated Routes, filtered by cluster |
| Tenant workloads | Not collected | Not collected; platform namespaces can be excluded per namespace by an admin |

## How it works

```mermaid
flowchart LR
    subgraph FLEET["Provider clusters (ACM-enrolled)"]
        MGT["Management cluster CLF"]
        VIRT["Virt-cluster CLF"]
        BM["BMaaS hub CLF"]
        CaaS["CaaS worker CLF"]
    end
    subgraph MGMT["Management cluster"]
        SPECS["Per-cluster CLF specs (hub)"]
        GATEWAY["OTel gateway (new)"]
        ORDERS["ClusterOrder controller"]
        LS[("LokiStack")]
        GATE["Log gate (new)"]
    end
    SPECS -->|"render"| MGT
    SPECS -->|"render"| VIRT
    SPECS -->|"render"| BM
    SPECS -->|"render"| CaaS
    MGT -->|"OTLP mTLS"| GATEWAY
    VIRT -->|"OTLP mTLS"| GATEWAY
    BM -->|"OTLP mTLS"| GATEWAY
    CaaS -->|"OTLP mTLS"| GATEWAY
    ORDERS -.->|"writer inventory"| GATEWAY
    GATEWAY -->|"writes"| LS
    LS --> S3[("S3-compatible bucket")]
    ADM(["Admins"]) -->|"Loki API"| GATE
    GATE -->|"reads"| LS
    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class GATEWAY,GATE,SPECS new
```

- **Enable.** The ACM hub admin turns on logs and places collectors on every provider cluster; OSAC installs the store, gateway, and gate.
- **Collect.** ACM renders one `ClusterLogForwarder` per cluster; collectors send OTLP to the gateway, which is the only writer to the store.
- **Query.** The gate authenticates both admin roles and proxies Loki reads, with an optional cluster filter.
- **Report.** `/sources` returns the newest log per cluster and source.

Each step has its own section below.

## Definitions

- **MCO/MCOA**: the ACM operators that run observability on the hub and render a collector on each managed cluster.
- **`ClusterLogForwarder` (CLF)**: the resource that selects and filters logs on one cluster and forwards them.
- **OTel gateway**: the Red Hat build of OpenTelemetry Collector on the management cluster; the only component that writes to the store.
- **OTLP**: the OpenTelemetry Protocol; how collectors send logs to the gateway.
- **`mcoa-instance`**: the `ClusterLogForwarder` MCOA renders on a managed cluster.
- **`LokiStack`**: the OSAC-owned resource that runs the store and its authenticated gateway; OSAC installs the Loki Operator that reconciles it, because MCOA does not install a store.
- **Log gate**: the Deployment that authenticates the two admin logins and proxies Loki reads and `/sources`.
- **Provisioned cluster**: a cluster created from an OSAC `ClusterOrder`.

## Enable

1. **The ACM hub admin turns on logs in the `MultiClusterObservability` resource.** `capabilities.platform.logs.collection.enabled` makes MCO install MCOA on the hub; `userWorkloads.logs.collection.clusterLogForwarder.enabled` admits the application input. The admin gives the required `storageConfig.metricObjectStorage` Secret. The design needs an ACM release where MCOA logs is supported and the MCOA cross-namespace secret check (CVE-2026-89060) is fixed.
2. **The admin places collectors on every provider cluster: the management cluster as `local-cluster`, a dedicated VMaaS virt-cluster when one exists, the BMaaS hub cluster, and provisioned CaaS worker clusters.** CaaS worker clusters are enrolled in ACM when their order becomes Ready; tenant clusters are never enrolled and never collected. Ordinary ACM policy targets verified OSAC orders, not the default cluster set.
3. **OSAC installs the Loki Operator, the `LokiStack`, the OTel gateway, and the log gate on the management cluster.** MCOA has no store and never creates the `LokiStack`; OSAC owns both the operator and the store. The installer installs OSAC-6980's `osac-observability` chart and image first; this EP extends that chart with the logs resources and adds the log-gate binary to the image. A pre-install check fails when logs are enabled and the object-store Secret is missing. The admin enables MCOA logs only after that release is healthy, so a co-located hub reuses OSAC's Loki Operator instead of installing its own.

## Collect

4. **ACM renders one `ClusterLogForwarder` spec per cluster, from a per-cluster spec on the hub.** MCOA copies only a spec in `open-cluster-management-observability` (shared) or in the cluster's `ManagedClusterAddOn` namespace (per-cluster); ACM `ConfigurationPolicy` applies the same spec shape on provider clusters where MCOA's logging workflow is not confirmed. OSAC ships one template per role: a provider cluster's spec takes the `infrastructure` input and the platform namespaces it owns; the management cluster's spec takes `infrastructure`, the OSAC and platform namespaces, and one pipeline per HostedCluster control-plane namespace labelled with its OSAC cluster ID. On worker clusters the `infrastructure` input explicitly allows only platform containers, so tenant workload containers in `default` are never collected. The admin re-applies the management spec when clusters are created or deleted.
5. **Every collector sends OTLP to the gateway; the gateway is the only writer to the store.** The output replaces the `loki` write Route: collectors hold only a gateway credential, and Loki credentials stay on the hub. The gateway runs at least two replicas on separate nodes, exposes an OTLP/HTTP ingestion Route with no collector diagnostics on it, and gives local collectors an internal Service. Local collectors keep their forwarder's small buffer for gateway outages.
6. **The gateway authenticates each writer and maps it to a cluster ID before accepting any record.** Each writer gets its own identity (mutual TLS preferred) bound to the fulfillment cluster ID or to the management cluster; the `ClusterOrder` controller distributes the endpoint, CA, and credential, rotates it before expiry, and revokes it on order deletion, and the order finalizer keeps cleanup. The gateway checks the writer and, for hosted control-plane records, the HostedCluster namespace against the order inventory before it stamps `cluster`; a worker journal from `caas-42` and its API-server pod on the shared host get the same `caas-42`. It rejects unknown or revoked writers and conflicting mappings and counts rejections without logging payloads. Namespace reuse is rejected as ambiguous rather than assigned to the new order.
7. **A `drop` filter tests each configured pattern against the log message at each source.** A matching record is dropped before it leaves the source cluster; the pattern list is empty by default, so nothing is dropped until a Cloud Infrastructure Admin sets it.
8. **All logs share one tenant.** The gateway writes to the `LokiStack`'s application tenant. The `LokiStack` runs in `openshift-logging` with `tenants.mode: openshift-logging`, and the `infrastructure` tenant stays empty. Red Hat must confirm that one `LokiStack` receiving OTLP from multiple clusters is supported on the target release; Grafana Loki OSS is the fallback, and the provider owns its lifecycle.
9. **The `LokiStack` uses size `1x.extra-small` by default, with an installer override, and writes chunks and index to one bucket.** `1x.extra-small` is the smallest production-supported size (about 100 GB/day and 25 queries/s, 14 vCPU and 31 GiB requests), chosen as a starting point, not a measured fit; the admin raises `.lokistackSize` from observed ingest. The bucket is reached through an existing Secret in `openshift-logging` with `bucketnames`, `endpoint`, `access_key_id`, `access_key_secret`, and `region`.
10. **One global retention window applies to every stream.** It is 30 days by default, and zero fails the render; the chart gives the same value to the `LokiStack` and the gate. The compactor deletes older chunks in the background.
11. **A Cloud Infrastructure Admin can exclude any collected namespace.** The installer's `global.observability.logs.collectedNamespaces` names every collected namespace by default — the OSAC application, platform-operator, and OSAC infrastructure namespaces plus the HostedCluster control-plane namespaces — and removing a name stops that namespace's collection without disabling the feature. The pattern list and namespace list are separate settings.

## Query

12. **Two Routes reach the log gate.** `loki-query-admin` authenticates the OSAC Keycloak issuer and the `osac-ui,osac-cli` audience, then checks the caller's role bindings in the fulfillment API for `cloud-provider-admin` using the caller's token; it does not read a Keycloak realm role, and the gate needs no fulfillment RBAC. `loki-query-admin-openshift` checks a TokenReview and a SubjectAccessReview for group `osac-cloud-infrastructure-admins`; neither Route offers a browser sign-in.
13. **The gate accepts seven read paths and exposes the cluster label as `cluster`.** It forwards `GET` on `query`, `query_range`, `labels`, `label/<name>/values`, `series`, `index/stats`, and `status/buildinfo`, plus form-encoded `POST` on the query and listing paths; any other `/loki/api/v1` path gets 501, and `/sources` is a gate endpoint served on both Routes. The gateway maps the resource attribute `cluster` to an indexed stream label through the `LokiStack`'s OTLP stream-label settings, so the gate needs no label rewrite.
14. **The gate keeps every query inside the retention window.** It moves `start` forward to now minus the window. When an instant query's `time` is older than the window, or both `start` and `end` are older, it returns an empty result in Loki's response shape without calling the store; it does not move `time` to the boundary.
15. **`GET /sources` returns one entry per cluster, node, and log type,** named `<cluster>/<node>/<log type>`, with the newest log time in the retention window or null; null means the source sent no log in the window. The expected set is the management cluster plus every Ready `ClusterOrder`: management sources are every Node for `infrastructure` and the Nodes running the collected namespaces' pods for `application`, a provisioned cluster's expected nodes come from the inventory the controller writes, and its log type is `infrastructure`; each source is `(cluster, node, log_type)`, so pods and components on one node share the node's source. For each expected source, the gate runs a backward `query_range` with `limit 1` through a fixed-size worker pool with a 30-second timeout, caches results for 5 minutes, and returns `503` when the inventory or the store is unavailable.

## Failure handling

| Failure | Behavior | Recovery | Admin sees |
|---|---|---|---|
| The gateway is unreachable | Collectors buffer; the oldest records drop when a buffer fills | Restore the gateway | A gap in the stored logs |
| The store is unreachable or full | The gateway retries from bounded queues; the store rejects writes when full | Restore the store or free capacity | A gap in the stored logs |
| A provisioned cluster loses connectivity | Its collector buffers | The buffer drains when the link returns | A gap in that cluster's logs |
| An unknown or revoked writer connects | The gateway rejects the connection and counts it | Fix the credential or mapping | Rejection metrics rise; no logs from that writer |
| A pattern or namespace changes | The chart updates the specs; ACM re-renders collectors | Converge on the new settings | Existing clusters converge |
| MCOA or the Cluster Logging Operator is not ready | No forwarder on the affected clusters; OSAC's release waits only for the Loki Operator | The admin fixes the MCO CR or the subscription | No logs for those clusters; `/sources` shows null |
| The inventory or store is unavailable | `/sources` returns 503 | Restore the service | `/sources` reports the outage |

## Security

- **Only the two admin roles read the store.** The Loki gateway is reachable only from the OTel gateway, the log gate, and the Loki components; NetworkPolicies allow those and nothing else. The gate reads with its own ServiceAccount token and the service CA; the admin's token stops at the gate.
- **The OTel gateway is the only writer.** Collectors never hold Loki credentials. Writer identities are separate from read credentials, revocation is checked on every gateway replica, and removing a writer never erases historical logs.
- **Collection excludes tenant namespaces and tenant workload containers.** Every spec lists its platform namespaces, the application input covers only those, and worker-cluster infrastructure inputs allow only platform containers. Both admin roles read every stream; there is no tenant route.
- **A writer cannot claim another cluster's logs.** The `cluster` label comes from the authenticated writer and the inventory mapping, never from the record.
- **Hub-side configs and Secrets live only in the allowed namespaces,** `open-cluster-management-observability` or the cluster's `ManagedClusterAddOn` namespace; MCOA rejects anything else. Keep unrelated hub credentials out of them.

## Guard rails

- **The controller names the writer identity by cluster and the job by cluster and config generation.** A restart or a concurrent reconcile adopts the existing objects.
- **Collector delivery is at-least-once.** A retry can store a duplicate line; the store keeps both.
- **Deleting a `ClusterOrder` runs the existing finalizer, which removes its writer identity, inventory ConfigMap, and ACM enrollment.** The finalizer retries cleanup, tolerates already-missing objects, and is removed last; the collector is deleted with the cluster.

## Observability

The gate exposes request and 5xx counts, and `/sources` shows the newest log age. The gateway exposes rejection, queue-saturation, and export-failure metrics, and the collectors and `LokiStack` expose their own metrics; all feed ACM Observability, and alerts on those and on store capacity are OSAC-6990. A management-cluster compromise exposes every collected log; centralizing adds blast radius without a second trust boundary. Disabling logs removes the Helm-managed store, gateway, gate, Routes, and per-cluster writer identities; the S3 bucket and its data remain.

## Where the code goes

- **New:** the `osac-observability` chart from OSAC-6980, extended with the `LokiStack`, OTel gateway, logs ConfigMap, log gate workloads, read Routes, RBAC, and NetworkPolicies; the log-gate binary in that chart's image; the Loki Operator Subscription and wait hooks in `osac-deps`; the spec templates in this EP; the `global.observability.logs` values and schema.
- **Changed:** the `osac-operator` `ClusterOrder` controller, which enrolls worker clusters in ACM, creates each cluster's writer identity and inventory ConfigMap, and cleans them up in the finalizer; the OSAC-6980 image build, which adds the log-gate binary.
- **Unchanged:** the fulfillment API, CLI, and UI; the AAP job templates and roles; the `ClusterOrder` CRD; the tenant workloads in provisioned clusters; MCO, MCOA, and the Cluster Logging Operator, which MCOA installs; the OSAC-owned Loki Operator and `LokiStack` API.

## API

| # | Route | Login | Clients |
|---|---|---|---|
| 1 | `loki-query-admin` | OSAC Keycloak authentication; fulfillment role `cloud-provider-admin` | Loki clients with a bearer token |
| 2 | `loki-query-admin-openshift` | OpenShift login, group `osac-cloud-infrastructure-admins` | Loki clients with a bearer token |

3. `GET` on `/loki/api/v1/query`, `/query_range`, `/labels`, `/label/<name>/values`, `/series`, `/index/stats`, and `/status/buildinfo`; form-encoded `POST` on `query`, `query_range`, `series`, `labels`, and `label/<name>/values`. Both Routes also serve `GET /sources`.
4. `GET /sources` returns `[{"source":"<cluster>/<node>/<log type>","lastLogAt":"..."}]`; a cluster with no log in the retention window returns `[{"source":"<cluster>//","lastLogAt":null}]`, and unavailable inventory or store returns 503.
5. Provisioned clusters send OTLP to the gateway ingestion Route with their per-cluster credential; admins do not use it.
6. Installer settings: `global.observability.logs.enabled`, `.retentionDays` (30), `.redactionPatterns` (empty), `.collectedNamespaces` (full default list), `.lokistackSize` (`1x.extra-small`), `.objectStorageSecret` (required).

## Alternatives

- **Direct per-cluster writes to Loki**: fewer moving parts, but a write token cannot bind a record to a cluster, so any writer could stamp any cluster label.
- **One store per cluster**: requires merged queries and history survives cluster deletion; does not meet the single-store requirement.
- **An authenticated ingestion proxy in front of the OTel Collector**: needed only if the supported Collector configuration cannot enforce the writer-to-cluster mapping.

## Not in this design

Tenant workload logs and tenant access, OSAC-6488 imported clusters, VM guest OS and bare-metal BMC logs, alerting, audit, must-gather, metrics, and traces; token rotation; collecting tenant clusters or their workload containers; the OSAC-6980 metrics revision that follows from adopting MCO's Thanos. Milestone, Enclave Wizard schema, documentation, and E2E coverage are deferred to implementation planning under OSAC-6982.
