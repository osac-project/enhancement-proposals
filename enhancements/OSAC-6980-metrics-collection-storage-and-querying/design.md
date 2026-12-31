# Admins query OSAC metrics

OSAC stores metrics from the management cluster in one Thanos deployment and lets admins query them through two Routes. User workload monitoring (UWM) collects OSAC's own services, while the platform Prometheus collects nodes, control planes, KubeVirt, and HyperShift. Cloud Provider Admins see every series; Cloud Infrastructure Admins see only platform series. Tenant query access and metrics from other clusters are not in this design.

Design for OSAC-6980, first increment OSAC-7991 (PR 2573).

## Today and with this design

| | Today | With this design |
|---|---|---|
| Where metrics are kept | On the management cluster, for 15 days | Also in Thanos, for 365 days by default |
| OSAC's own services | Not collected | Collected by UWM every 30 seconds |
| Admins | Query one cluster at a time | Query the store through two gated Routes |
| Tenant applications | Kept on the cluster | Still kept there; dropped before the store |
| Tenant admins | Can't query | Not in this design (OSAC-7993) |

## How it works

```mermaid
flowchart LR
    subgraph MGMT["Management cluster"]
        CMO["Platform Prometheus"]
        UWM["UWM Prometheus"]
        subgraph OBS["osac-observability (new)"]
            TH["Thanos"]
            GATE["Admin gates"]
        end
    end
    OS[("Object store")]
    ADM(["Admins"])

    CMO -->|"remote write"| TH
    UWM -->|"remote write"| TH
    TH --> OS
    ADM --> GATE
    GATE --> TH

    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class TH,GATE new
    style MGMT fill:#ffffff,stroke:#888888,color:#000
    style OBS fill:#f1faf4,stroke:#2e7d4f,color:#000
```

- **Collect.** UWM scrapes OSAC's own services; the platform Prometheus scrapes the platform.
- **Write.** Both Prometheus instances remote-write to Thanos.
- **Keep.** Thanos keeps the samples in an object store.
- **Query.** Admins query through two gated Routes; the Cloud Provider Admin sees everything and the Cloud Infrastructure Admin sees platform series.

Each step has its own section below.

## Definitions

- **CMO**: Cluster Monitoring Operator, the OpenShift component that runs the platform Prometheus.
- **UWM**: user workload monitoring, the separate OpenShift Prometheus that scrapes user projects.
- **Thanos**: the long-term store and query layer used here.
- **Remote-write**: Prometheus sending a copy of each sample to another server.
- **Visibility class**: the `platform` or `provider` label on every stored series, which decides which admin role sees it.
- **Management cluster**: the cluster that runs the fulfillment service and the OSAC control plane. It is not necessarily the cluster that runs the VMs.

## Collect

1. **The platform Prometheus keeps collecting what it collects today.** CMO collects node, control-plane, KubeVirt, HyperShift, and hosted control-plane metrics on the management cluster.
2. **UWM collects OSAC's own services.** `global.observability.enabled` sets `enableUserWorkload: true`; UWM scrapes fulfillment, both operators, metering, and the adapters every 30 seconds by default. With the switch off, no OSAC ServiceMonitor renders.
3. **UWM writes through its own ConfigMap.** The installer copies the service CA into the UWM namespace and writes `prometheus.remoteWrite` in `user-workload-monitoring-config`; the platform Prometheus keeps `prometheusK8s.remoteWrite` in `cluster-monitoring-config`.
4. **The operators use a token Secret.** UWM rejects `bearerTokenFile`, so each operator ServiceMonitor authenticates with a dedicated token Secret and verifies the service CA through a ConfigMap. No `insecureSkipVerify`.
5. **Tenant application metrics are dropped before the store.** The remote-write rules keep `kube_pod_*` and `container_*` only for OSAC namespaces, and drop `kserve_`, `vllm_`, and `dcgm_`. Removing an allowlist entry stops future samples; samples already stored remain until retention.
6. **The reserved `openshift.io/cluster-monitoring` label is not used.** Red Hat reserves it for core OpenShift and certified components; UWM is the supported path for OSAC's namespaces. The installer removes any such label left by an older revision.

## Write

7. **The management cluster writes to Thanos directly.** The platform Prometheus and UWM send samples over TLS to Thanos Receive, which stores them in the object store.
8. **A store outage leaves a gap.** Each Prometheus buffers about two hours of samples and resends them; a longer outage loses that window.

## Keep

9. **Thanos keeps samples for 365 days by default in an object store with the S3 API.** The Cloud Infrastructure Admin sets retention in the installer; the same window applies to every role, and samples keep their original resolution unless downsampling is on. Compactor removes blocks past the window; if Compactor stops, older blocks stay queryable until it runs again.

## Query

10. **Two Routes serve API clients only.** `thanos-query-admin` uses OSAC Keycloak and requires `cloud-provider-admin`; `thanos-query-admin-openshift` uses OpenShift login and the `osac-cloud-infrastructure-admins` group. Neither Route offers a browser sign-in. A gate serves five Prometheus endpoints: `query`, `query_range`, `series`, `labels`, and `label/<name>/values`; every other path returns a Prometheus-format 501. No token is 401; a valid token without the role or group is 403.
11. **Every stored series has a visibility class.** The remote-write job stamps `visibility=platform` by default and `provider` for `global.observability.collection.providerOnlyMetrics` (metering by default). The Cloud Provider Admin sees both; the Cloud Infrastructure Admin is scoped to `platform`.
12. **The gate rewrites every query and listing.** It adds `visibility="platform"` to every vector selector and to `series`, `labels`, and label values. A query it cannot parse gets 400, not an unfiltered forward.
13. **A scoped query that matches no allowed series returns an empty 200.** For example, a Cloud Infrastructure Admin query for a metering series returns empty, not 403. The gate returns 403 only for a valid token without the role or group, so an empty result matches a series that does not exist and does not reveal what another role can see.
14. **Admins can see which clusters stopped reporting.** The age of each cluster's newest `up` sample is the signal; this increment covers the management cluster.

## Security

15. **NetworkPolicies close Thanos.** Only the two admin gates, the management Prometheus, and Thanos's own pods can reach Thanos; each gate accepts only the OpenShift router. No tenant or workload pod can reach the store.
16. **Enabling the store needs cluster-admin.** The installer edits `cluster-monitoring-config` to enable UWM and writes `user-workload-monitoring-config`; both are cluster-scoped. It upserts only OSAC's keys, preserves unrelated entries, and stops on a conflicting remote-write target.
17. **The object store is created outside OSAC.** The bucket, its credentials Secret, and cert-manager must exist before the install; the installer creates the `osac-observability` namespace and checks the Secret.

## Where the code goes

- **New:** the `osac-observability` chart and helper image in `osac-installer`; the admin gates and the remote-write helper.
- **Changed:** installer values and schema, the component ServiceMonitors, and the two operator metrics charts.
- **Unchanged:** no OSAC API, CRD, or proto; tenant access and other clusters are future work.

## API

| Route | Who uses it | Sign-in |
|---|---|---|
| `thanos-query-admin` | Cloud Provider Admins | OSAC Keycloak, `cloud-provider-admin` |
| `thanos-query-admin-openshift` | Cloud Infrastructure Admins | OpenShift login, `osac-cloud-infrastructure-admins` |

- The Routes serve `query`, `query_range`, `series`, `labels`, and `label/<name>/values`.
- A non-admin request returns 401 or 403 as above; the gate returns 400 for a query it cannot parse. Admins are not subject to tenant fair-use limits; tenant limits are not in this design.
- `global.observability.enabled` turns the store on. The installer sets retention, the OSAC scrape interval, downsampling, the object-store Secret, and the provider metric list.

## Alternatives

- **Use CMO for OSAC's services too.** Rejected: it needs the reserved `openshift.io/cluster-monitoring` label, which is for core OpenShift and Red Hat certified components. UWM is the supported path.
- **Run a separate OSAC Prometheus.** Rejected: it would collect the platform metrics a second time.
- **Use ACM multicluster observability.** Rejected: not every OSAC deployment has ACM.

## Not in this design

Tenant query access (OSAC-7993), metrics from other clusters, VMs on a dedicated VM cluster, alerts and dashboards (OSAC-6984), logs (OSAC-6982), GPU metrics (OSAC-7246), bare-metal hardware health (OSAC-6986), canonical metric names (OSAC-6978), and deploying the object store.
