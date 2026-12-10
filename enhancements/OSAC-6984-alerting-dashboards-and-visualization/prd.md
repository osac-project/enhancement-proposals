# Cloud Provider Admin platform dashboards

| Field     | Value                                                                 |
|-----------|-----------------------------------------------------------------------|
| Author(s) | Amit Oren                                                             |
| Jira      | https://redhat.atlassian.net/browse/OSAC-6984                         |
| Date      | 2026-12-03                                                            |
| Service   | Platform-wide — BMaaS, CaaS, VMaaS                                    |

## Problem Statement

Cloud Provider Admins cannot see the health and resource usage of the platform at a glance. Once OSAC-6980 ships, the only way to read the collected metrics is a PromQL query or each cluster's OpenShift console. When a tenant reports a slow VM or a degrading cluster, an admin must correlate control-plane load, node saturation, and per-VM pressure by hand across covered clusters (the management cluster, OSAC-provisioned clusters, and clusters imported through OSAC-6488). Incident triage stays manual and slow, and tenants wait while the provider reconstructs the picture.

## In Scope

This increment delivers a platform dashboard and a tenant detail view that open in the OpenShift console, linked from the OSAC UI, open to Cloud Provider Admins only, who see all tenants' collected VM and volume metrics and every covered cluster's metrics.

## Out of Scope

- Alerting rules, alert delivery, and notification channels.
- Cloud Infrastructure Admin dashboards; these move to a follow-up Feature under the same Outcome.
- Tenant Admin and Tenant User dashboards; tenant-scoped metrics query is OSAC-7993.
- Metrics OSAC does not collect, such as network saturation, GPU, and guest OS.
- Logs, traces, audit, and operational runbooks.
- Per-tenant cluster health; cluster health is platform-wide in this increment.
- Deep observability pipeline health — OSAC-6990.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want a platform dashboard, linked from the OSAC UI, that opens in the OpenShift console and shows OSAC control-plane health, node and hypervisor capacity, covered-cluster health, and a tenant table, so that I can triage a tenant incident without opening each cluster's console.
- As a Cloud Provider Admin, I want the dashboard to mark a covered cluster stale when its last sample is older than the collection interval, so that I can spot a cluster that has stopped reporting before a tenant does.
- As a Cloud Provider Admin, I want a tenant row to open a tenant detail view with that tenant's per-VM CPU, memory, network, and storage use, and its volume claim phase, capacity, and in-use state, so that I can investigate one tenant without leaving the dashboard.
- As a Cloud Provider Admin, I want to change the time range and see historical values within the retention window, so that I can compare an incident with the hours before it.
- As a Cloud Provider Admin, I want the dashboards to be part of the OSAC installation and available to Cloud Provider Admins, so that my team does not build or wire them.

## Assumptions

- Cloud Provider Admins have an OpenShift identity so they can open the OpenShift console and the dashboards; OSAC-6980 authenticates Cloud Provider Admins through Keycloak, so this access must be granted before the dashboards are usable.

## Dependencies

- **Metrics Collection, Storage and Querying (OSAC-6980):** Provides the long-term store and the admin query interface the dashboards read. This Feature is blocked by it.
- **Resource and Tenant Correlation and RBAC (OSAC-6988):** Provides explicit tenant attribution and the all-tenant table. The tenant table in this increment is a per-namespace list from OSAC-6980; the tenant detail view for a named tenant also uses OSAC-6980's per-tenant series.
