# Logs Collection and Aggregation

| Field     | Value                                             |
|-----------|---------------------------------------------------|
| Author(s) | Amit Oren                                         |
| Jira      | https://redhat.atlassian.net/browse/OSAC-6982     |
| Date      | 2026-12-01                                        |

## Problem Statement

OSAC deploys no log store. A Cloud Infrastructure Admin diagnosing a node or OS failure reads `oc adm node-logs` node by node and `oc logs` pod by pod, on the management cluster and again inside each cluster OSAC runs workloads on; a Cloud Provider Admin investigating a cross-component incident does the same across OSAC's own services. Local rotation and pod restarts delete the lines before the investigation reaches them, and there is no way to search across nodes, units, and components at once. Every incident takes longer to diagnose, and the evidence needed to find the root cause can be gone by the time someone looks.

## In Scope

- Logs from every OSAC control-plane component on the management cluster — the fulfillment gRPC server, REST gateway, controller, console proxy, the osac-operator, the bare-metal fulfillment operator, the metering service, and the metering adapters — are collected into one store.
- Infrastructure logs from the management cluster and every provider-operated cluster OSAC runs workloads on — a dedicated VMaaS virt-cluster, the BMaaS hub cluster, and the worker clusters of provisioned CaaS clusters — are collected into the same store.
- The control-plane logs of every cluster OSAC provisions are collected into that store, attributed to that cluster.
- Platform-component logs from the management cluster — including ACM, HyperShift, KubeVirt, cert-manager, and the OSAC infrastructure services — are collected, and a Cloud Infrastructure Admin can exclude any collected namespace.
- A Cloud Provider Admin and a Cloud Infrastructure Admin query the store through a standalone log query API over time and label filters, platform-wide, including by cluster; a standard log query client works unmodified, and no other caller receives log data. There is no OSAC API, CLI, or UI change.
- A line matching a configured secret pattern is redacted or dropped before storage; a Cloud Infrastructure Admin maintains the pattern list for each environment, so a stored line does not contain the matched secret.
- A Cloud Infrastructure Admin sets one retention window per environment. A query wholly inside the window returns the stored logs; a query wholly past it returns none; the window is the same for every role.
- Both admin roles can see, for each cluster and each collected source, when that source last sent a log.

## Out of Scope

- Tenant workload logs and all tenant-scoped access — no Tenant Admin or Tenant User query, no tenant route or tenant isolation, and no tenant namespaces or workload containers inside OSAC-provisioned clusters.
- Logs from clusters imported through OSAC-6488 — OSAC does not own their lifecycle — and VM guest OS and bare-metal OS or BMC logs.
- Alerting and dashboards, including log-based alerts — OSAC-6984.
- Audit logs, including audit of log queries, traces, and metrics — OSAC-63, OSAC-6978, and OSAC-6980.
- Must-gather and diagnostic bundles — OSAC-7262 and PDRIVE-1255.
- Per-tenant retention, and log store capacity and pipeline health beyond source last-seen — OSAC-6990.
- Guaranteeing that a secret which matches no configured pattern never reaches storage.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to search the logs of every OSAC control-plane component in one place by time and label through the log query API, so that I can diagnose a cross-component incident without opening each pod's log in turn.
- As a Cloud Provider Admin, I want to search logs from earlier in the retention window, so that I can investigate what happened before a pod restarted or its node rotated the log.
- As a Cloud Provider Admin, I want to see when each cluster and collected source last sent a log, so that I can see which sources have gone quiet and how stale their logs are.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to search node OS journal, kubelet, and control-plane logs across the management cluster and every provider-operated cluster by cluster, node, unit, and time, so that I can diagnose a node or OS failure without logging into each node in each cluster.
- As a Cloud Infrastructure Admin, I want to exclude any collected namespace from collection, so that a component can be kept out of the store without disabling the feature.
- As a Cloud Infrastructure Admin, I want the stored logs to have configured secret patterns removed before storage, so that credentials from application logs are not retained in readable form.
- As a Cloud Infrastructure Admin, I want to set one retention window per environment, so that log storage stays within the environment's policy and I know how far back a search can reach.

## Dependencies

- Cloud Provider Admins are authorized by the fulfillment database's roles and role bindings (OSAC-3058); the log query API does not use a Keycloak realm role. Cloud Infrastructure Admins authenticate through OpenShift OAuth and the `osac-cloud-infrastructure-admins` group.
- The OpenShift log sources of every collected cluster — journald, container runtime logs, and control-plane component logs — must be available for collection; this feature does not add logging to those components.
- Provider clusters must be enrolled in ACM so their collectors can be deployed and their logs attributed; the management cluster must be enrolled as `local-cluster`.
