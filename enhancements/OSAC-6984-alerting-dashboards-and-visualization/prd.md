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

- A Cloud Provider Admin opens a dashboards panel in the OSAC UI that shows services health, collection health, and a tenant table grouped by organization and project, opens one tenant's detail view from a row, and changes the time range to see history within the retention window.
- A Cloud Infrastructure Admin opens the built-in ACM dashboards in the ACM console, as provided by ACM, and sees the covered clusters' infrastructure health: nodes, control planes, and fleet status. OSAC ships no dashboard for this persona.
- The dashboards mark a covered cluster (a cluster whose metrics OSAC collects) stale when its last sample is older than the collection interval.

## Out of Scope

- Alerting rules, alert delivery, and notification channels.
- Tenant Admin and Tenant User dashboards; tenant-scoped metrics query is OSAC-7993.
- Metrics OSAC does not collect, such as network saturation, GPU, and guest OS.
- Logs, traces, audit, and operational runbooks.
- Tenant grouping inside the built-in ACM dashboards.
- Deep observability pipeline health — OSAC-6990.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want a dashboards panel in the OSAC UI that shows OSAC services health, collection health, and a tenant table grouped by organization and project, so that I can triage a tenant incident without leaving the OSAC UI.
- As a Cloud Provider Admin, I want a tenant row to open that tenant's per-VM CPU, memory, and storage use and its volume claim state, so that I can investigate one tenant.
- As a Cloud Provider Admin, I want the dashboard to mark a covered cluster stale when its last sample is older than the collection interval, so that I can spot a cluster that stopped reporting before a tenant does.
- As a Cloud Provider Admin, I want to change the time range and see historical values within the retention window, so that I can compare an incident with the hours before it.

## Assumptions

- Cloud Infrastructure Admins have an identity that opens the ACM console.
- Cloud Provider Admins have the OSAC UI admin role.

## Dependencies

- **Metrics Collection, Storage and Querying (OSAC-6980):** provides the hub store, the query gates, and per-tenant attribution of the collected metrics. This Feature is blocked by it and targets the release following OSAC-6980.
- **ACM with the MCO add-on:** provides the hub Thanos store and the built-in dashboards; the OSAC dashboards are installed with the OSAC installation.
