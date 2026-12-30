# Admin dashboards

| Field     | Value                                                                 |
|-----------|-----------------------------------------------------------------------|
| Author(s) | Amit Oren                                                             |
| Jira      | https://redhat.atlassian.net/browse/OSAC-6984                         |
| Date      | 2026-12-28                                                            |
| Service   | Platform-wide — BMaaS, CaaS, VMaaS                                    |

## Problem Statement

Cloud Provider Admins cannot see the health, usage, and tenancy of the platform at a glance. Once OSAC-6980 ships, the only way to read the collected metrics is a PromQL query. When a tenant reports a slow VM or a degrading cluster, the admin correlates control-plane load, node saturation, and per-tenant usage by hand. Cloud Infrastructure Admins face the same gap for infrastructure health: they open each cluster's console one at a time. Incident triage stays manual, and tenants wait while the provider reconstructs the picture.

## In Scope

- Cloud Provider Admin: a dashboards panel in the OSAC UI, signed in with the Keycloak admin identity.
- Cloud Infrastructure Admin: the VM dashboards OSAC adds to the ACM console, signed in with the OpenShift identity that already opens the console.
- Coverage: the covered clusters (clusters whose metrics OSAC collects), within the metrics retention window.

## Out of Scope

- Alerting rules, alert delivery, and notification channels.
- Tenant Admin and Tenant User dashboards; tenant-scoped metrics query is OSAC-7993.
- Metrics OSAC does not collect, such as network saturation, GPU, and guest OS.
- Logs, traces, audit, and operational runbooks.
- Tenant grouping inside the built-in ACM dashboards.
- Organization and project labels in the Infrastructure Admin's dashboards: a longer-term goal, blocked on an authorized data contract (see the design).
- Deep observability pipeline health — OSAC-6990.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want a dashboards panel in the OSAC UI that shows each OSAC service's up/down status, each covered cluster's last-sample freshness, and a tenant table grouped by organization and project, so that I can triage a tenant incident without leaving the OSAC UI.
- As a Cloud Provider Admin, I want a tenant row to open that tenant's per-VM CPU, memory, and storage use and its volume claim state, so that I can investigate one tenant.
- As a Cloud Provider Admin, I want the dashboard to mark a covered cluster stale when its last sample is older than the collection interval, so that I can spot a cluster that stopped reporting before a tenant does.
- As a Cloud Provider Admin, I want to change the time range and see historical values within the retention window, so that I can compare an incident with the hours before it.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want the VM dashboards OSAC adds to the ACM console to show each VM's resource use, so that I can spot a degrading VM without leaving the console I already use. Showing each VM's organization and project is a longer-term goal, not part of this increment.

## Assumptions

- Cloud Infrastructure Admins have an identity that opens the ACM console.
- Cloud Provider Admins have the OSAC UI admin role.

## Dependencies

- **Metrics Collection, Storage and Querying (OSAC-6980):** provides the hub store, the query gates, and per-tenant attribution of the collected metrics. This Feature is blocked by it and targets the release following OSAC-6980.
- **ACM with the MCO add-on:** provides the hub Thanos store and the built-in dashboards; the OSAC dashboards are installed with the OSAC installation.
