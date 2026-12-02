# Administrator dashboards for platform and infrastructure health

| Field     | Value                                                                 |
|-----------|-----------------------------------------------------------------------|
| Author(s) | Amit Oren                                                             |
| Jira      | https://redhat.atlassian.net/browse/OSAC-6984                         |
| Date      | 2026-12-02                                                            |

## Problem Statement

Cloud Provider Admins and Cloud Infrastructure Admins cannot see the health and resource usage of the platform at a glance. OSAC collects metrics from its own components, the nodes and hypervisors hosting tenant resources, and the control planes of covered clusters, but the only way to read them is a PromQL query or each cluster's OpenShift console. When a tenant reports a slow VM or a degrading cluster, an admin must correlate control-plane load, node saturation, and per-VM pressure by hand across clusters. Incident triage stays manual and slow, and tenants wait while the provider reconstructs the picture.

## In Scope

- A Cloud Provider Admin can open a platform dashboard in the OSAC UI that shows OSAC control-plane health, node and hypervisor capacity, covered-cluster health, and each tenant's provisioned resource usage.
- A Cloud Infrastructure Admin can open an infrastructure dashboard in the OSAC UI that shows node capacity and saturation, per-VM hypervisor pressure, cluster control-plane health, and metrics collection health for the management cluster and every covered cluster.
- Each dashboard shows only the series its viewer can query, so a dashboard never widens the metrics query boundary; the Cloud Provider Admin dashboard includes the control-plane and business series that role can query, such as metering, and the Cloud Infrastructure Admin dashboard covers the platform and infrastructure series that role can query.
- A user can change the dashboard time range and see current and historical values within the metrics retention window.
- A dashboard shows when the data behind a panel is stale or a covered cluster has stopped reporting, so an admin can distinguish an infrastructure fault from a collection fault.
- A fresh OSAC installation includes both dashboards; a customer does not build them.

## Out of Scope

- Alerting rules, alert evaluation, alert delivery, and notification channels; alerting moves to a separate Feature, and tenant-facing delivery stays with Tenant Notification Delivery (OSAC-7789).
- Tenant Admin and Tenant User dashboards; tenant-scoped metrics query is Tenants query only their organization's and projects' metrics (OSAC-7993).
- A Tenant User resource-health view; health checks, health-state transitions, and the unified health status are Health and Availability Monitoring (OSAC-6986), and the UI already shows each resource's status.
- Metrics OSAC does not collect: network saturation and fabric convergence, storage tier capacity and attach/detach latency, GPU, BMC hardware health, tenant workload, and guest OS.
- Logs, traces, audit, and operational runbooks.
- Monitoring the dashboards and the observability pipeline itself — Observability of Observability (OSAC-6990).

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want a platform dashboard in the OSAC UI that shows control-plane health, node and hypervisor capacity, covered-cluster health, and per-tenant resource usage, so that I can see the cloud at a glance and answer a tenant's incident report without opening each cluster's console.
- As a Cloud Provider Admin, I want the dashboard to include the control-plane and business series my role can query, such as metering, so that billing and control-plane health sit in the same view as infrastructure health.
- As a Cloud Provider Admin, I want the dashboard to show when a covered cluster has stopped reporting or a panel is stale, so that I can tell a collection gap from a platform outage.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want an infrastructure dashboard in the OSAC UI that shows node capacity and saturation, per-VM hypervisor pressure, and cluster control-plane health across the management cluster and every covered cluster, so that I can find a noisy neighbor or a saturated node before tenants are affected.
- As a Cloud Infrastructure Admin, I want the same dashboard to show whether metrics collection is working, so that I can tell an infrastructure fault from a collection fault.

### Cloud Provider Admin and Cloud Infrastructure Admin

- As a Cloud Provider Admin or Cloud Infrastructure Admin, I want to change the dashboard time range and see current and historical values within the retention window, so that I can compare an incident with the hours before it.
- As a Cloud Provider Admin or Cloud Infrastructure Admin, I want the dashboards to be part of the OSAC installation, so that my team does not build and maintain them.

## Assumptions

- The OSAC UI can give a Cloud Infrastructure Admin access to the infrastructure dashboard; the UI has no such role today, so the design decides the sign-in path.

## Dependencies

- **Metrics Collection, Storage and Querying (OSAC-6980):** Provides the long-term store and the two admin query routes the dashboards read. This Feature is blocked by it.
