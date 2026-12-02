---
title: cloud-provider-admin-dashboards
authors:
  - amoren@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7001
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-6980-metrics-collection-storage-and-querying/design.md"
replaces: []
superseded-by: []
---

# Cloud Provider Admin dashboards with Perses

## Summary

Keep the OSAC-6980 metrics pipeline unchanged and add the Red Hat build of Perses, through the Cluster Observability Operator (COO), as the Cloud Provider Admin dashboard surface in the OpenShift console. A platform overview dashboard and a tenant detail dashboard read the existing Thanos store through the `thanos-query-admin` gate. A Keycloak service account with `cloud-provider-admin` is refreshed into the Perses datasource, and OpenShift RBAC limits the dashboards to the Cloud Provider Admin group. See [PRD](prd.md) for detailed requirements.

## Motivation

The OSAC-6980 pipeline gives the Cloud Provider Admin a PromQL endpoint but no way to see the platform at a glance. The PRD asks for dashboards, but the OSAC UI is React 19 and Perses panel embedding requires React 18. The Red Hat build of Perses, integrated with COO, is the supported Red Hat dashboard path and runs in the OpenShift console. This design links to it from the OSAC UI and keeps the OSAC-6980 query boundary.

The PRD's Cloud Infrastructure Admin stories are out of scope for this design; the PRD is being narrowed to the Cloud Provider Admin.

### Goals

- Reuse the OSAC-6980 Thanos store and `thanos-query-admin` gate.
- Use the Red Hat build of Perses through COO; do not add a second dashboard server.
- Keep the Cloud Provider Admin's `cloud-provider-admin` data scope.
- Ship the dashboards as Kubernetes resources with the OSAC installation.

### Non-Goals

- Moving metrics from UWM or the platform Prometheus to a COO `MonitoringStack`.
- Cloud Infrastructure Admin or tenant dashboards.
- Alerting rules, alert delivery, or notification channels.
- Metrics OSAC does not collect.
- Dashboard authoring in the OSAC UI.

## Proposal

```mermaid
flowchart LR
    subgraph CONSOLE["OpenShift console"]
        UI["Perses dashboards"]
    end
    subgraph OBS["osac-observability"]
        PERSES["Perses server (new)"]
        DS["Perses datasource (new)"]
        GATE["thanos-query-admin gate"]
        THANOS["Thanos Query"]
        REFRESH["token refresher (new)"]
    end
    KC["Keycloak"]
    PROM["UWM + platform Prometheus"]
    UI --> PERSES
    PERSES --> DS
    DS --> GATE
    GATE --> THANOS
    PROM --> THANOS
    REFRESH --> KC
    REFRESH --> DS

    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class PERSES,DS,REFRESH new
```

### Workflow Description

1. A Cloud Provider Admin signs in to the OpenShift console and opens **Observe > Dashboards (Perses)**. The admin has an OpenShift identity in the `osac-cloud-provider-admins` group.
2. The admin selects the `osac-observability` project and opens **OSAC platform overview**.
3. The dashboard shows control-plane health, node and hypervisor capacity, cluster control-plane health, collection health, and a tenant table.
4. The admin opens a tenant row in **OSAC tenant detail**, filtered to that tenant's namespace, and sees VM and volume usage.
5. The admin changes the time range or the freshness threshold. The dashboard queries the OSAC Thanos store through the `thanos-query-admin` gate.
6. The OSAC UI shows a **Dashboards** link for the `admin` role. The link opens the OpenShift console Perses page in a new tab.

### API Extensions

- New `PersesDashboard` resources: `osac-platform-overview` and `osac-tenant-detail`.
- New `PersesGlobalDatasource` resource: `osac-thanos`.
- New Kubernetes Secret and CronJob for the Keycloak service-account token.
- New OSAC UI configuration `console.url` for the OpenShift console link.
- No new OSAC gRPC service, CRD, or fulfillment API.

## UX Alignment

The dashboard is a Perses page in the OpenShift console, not an OSAC UI page. The OSAC UI adds only a navigation link. No `osac-ux` `@temp-api` file applies because there is no new OSAC resource or field.

## Implementation Details/Notes/Constraints

### Keep the metrics pipeline

The OSAC-6980 design is unchanged: UWM scrapes OSAC services, the platform Prometheus scrapes the platform, both remote-write to Thanos, and the two admin gates front Thanos. This design consumes that store.

### Enable COO Perses

The installer creates the COO `UIPlugin` named `monitoring` with `spec.monitoring.perses.enabled: true`. The COO must be installed on the target OpenShift version; COO 1.5 and later use the Red Hat build of Perses by default.

### Connect Perses to the OSAC Thanos gate

Create a `PersesGlobalDatasource` in `osac-observability`:

```yaml
apiVersion: perses.dev/v1alpha2
kind: PersesGlobalDatasource
metadata:
  name: osac-thanos
  namespace: osac-observability
spec:
  config:
    default: true
    plugin:
      kind: PrometheusDatasource
      spec:
        proxy:
          kind: HTTPProxy
          spec:
            url: https://thanos-query-admin.<namespace>.svc:8443
            secret: osac-perses-thanos-token
```

The datasource trusts the service CA bundle. The URL is the internal Service behind the OSAC-6980 `thanos-query-admin` Route. The `osac-perses-thanos-token` Secret holds the Perses `authorization` spec with a bearer token. The token belongs to a Keycloak client named `osac-perses` and a service account with the `cloud-provider-admin` role. The gate checks the role and returns the full CPA view, including metering.

The Service URL and port must match the OSAC-6980 implementation. The design uses the Service, not the Route, and adds no NetworkPolicy exception.

### Refresh the token

A CronJob in `osac-observability` runs every 30 minutes:

1. Requests a client-credentials token from Keycloak for `osac-perses`.
2. Writes the token into the `osac-perses-thanos-token` Secret.
3. Touches the `PersesGlobalDatasource` annotation so the Perses operator reconciles the Secret.

The Keycloak token lifetime is one hour. A failed refresh leaves the previous token in place until it expires; then panels return 401. The refresher logs each failure and exposes `osac_perses_token_refresh_total{result}` and `osac_perses_token_refresh_last_success_timestamp_seconds`.

### Define the dashboards

The dashboards use the queries in the OSAC-6978 metric catalog. The platform overview has these rows:

- **Control plane:** request rate, error ratio, p95 latency, database latency, event-publish errors, operator reconcile errors.
- **Business and capacity:** metering heartbeat lag, skipped events, dead-letter depth; node CPU and memory headroom; per-VM CPU, memory, steal, and wait.
- **Clusters and collection:** control-plane `up`, API server 5xx, API latency; newest `up` sample age per cluster and per scrape job.
- **Tenants:** one row per tenant namespace with VM count, CPU, and memory; the tenant column links to the tenant detail dashboard with `var-tenant=<namespace>`.

The tenant detail dashboard has one `tenant` variable from `label_values(kubevirt_vmi_info, namespace)` and these rows:

- **VMs:** count and state, CPU, memory, network, and storage for `namespace="$tenant"`.
- **Volumes:** claim phase, capacity, and in-use state for the tenant's volumes.

A `stale_seconds` variable defaults to the configured scrape interval (30 seconds). The collection row marks a cluster or scrape job stale when `time() - timestamp(up) > $stale_seconds`.

Per-tenant cluster control-plane filtering is not in this design: cluster series do not carry a tenant label, and the CPA datasource does not apply the tenant query predicate. Cluster health is fleet-wide on the platform dashboard.

### Link from the OSAC UI

Add a `Dashboards` navigation item for the `admin` role. The item uses the configured `console.url` and opens the OpenShift console Perses page. The link opens in a new tab. The page selection and namespace are left to the user.

### RBAC

- The `osac-observability` project is visible in the console only to the `osac-cloud-provider-admins` OpenShift group. The `PersesDashboard` and datasource RBAC use the COO viewer roles.
- The `osac-perses-thanos-token` Secret is readable only by the Perses operator and the refresher.
- The Keycloak `osac-perses` client has only the `cloud-provider-admin` role.
- The OSAC UI link is shown only for the `admin` role.

## Security Considerations

The console login and the data query use different identities. The Cloud Provider Admin signs in to the OpenShift console with an OpenShift identity. The Perses datasource uses a Keycloak service-account token with `cloud-provider-admin`. The project RBAC restricts viewers to the `osac-cloud-provider-admins` group, so every viewer is a Cloud Provider Admin and the service-account scope matches the viewer scope.

The token is a shared credential. Store it in a Secret, restrict RBAC, rotate it every 30 minutes, and use a dedicated Keycloak client. The OSAC-6980 gate remains the only path to Thanos; there is no NetworkPolicy exception and no direct query path. No tenant user or Tenant Admin can see the dashboards.

## Failure Handling and Recovery

| Situation | What happens | Recovery |
|---|---|---|
| Keycloak unavailable or the token expires | Panels return 401. | The refresher retries every 30 minutes; the next success restores queries. |
| OSAC Thanos gate unavailable | Panels return an error. | The OSAC-6980 pipeline recovers; the dashboard re-queries. |
| Perses operator does not re-sync the Secret | Panels keep using the old token and return 401 after expiry. | The refresher updates the `PersesGlobalDatasource` annotation; verify the operator watches the Secret. |
| COO or the Perses UI plugin is not installed | The dashboards do not appear in the console. | The installer checks COO and the `UIPlugin`; the OSAC UI link shows the console page without the dashboard. |
| A covered cluster stops reporting | The collection row marks it stale after `stale_seconds`. | The OSAC-6980 pipeline health signal identifies the cluster. |

## RBAC / Tenancy

No new OSAC resource, tenant annotation, or OPA policy is added. The dashboards are in the `osac-observability` project and are restricted to the `osac-cloud-provider-admins` OpenShift group. No tenant role can open the dashboards. The datasource queries with the `cloud-provider-admin` role and sees every tenant, which matches the Cloud Provider Admin persona.

## Observability and Monitoring

The token refresher exposes:

- `osac_perses_token_refresh_total{result}`: one increment per refresh attempt.
- `osac_perses_token_refresh_last_success_timestamp_seconds`: the last successful refresh.

The refresher logs failures. This design adds no alert rule; alerting and observability-of-observability are out of scope. The collection row in the dashboard shows the freshness of the metrics the dashboard uses.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| COO Perses support level differs by OpenShift version. | Pin the COO version and verify the support matrix for the target OpenShift release. |
| The Cloud Provider Admin has no OpenShift identity. | Make the `osac-cloud-provider-admins` group part of the platform setup; document it in the PRD and install guide. |
| The shared service-account token is stolen. | Dedicated Keycloak client, short token lifetime, Secret RBAC, 30-minute rotation. |
| The Perses operator does not pick up Secret changes. | The refresher updates the datasource annotation; verify during implementation. |

## Drawbacks

- The Cloud Provider Admin leaves the OSAC UI to open the dashboard.
- The persona needs an OpenShift identity in addition to the Keycloak identity.
- The design adds COO, Perses, a Keycloak client, and a token refresher to operate.
- The dashboard is a link, not an embedded OSAC UI page.

## Alternatives (Not Implemented)

- **Grafana:** Rejected. AGPLv3 and not the Red Hat-supported COO dashboard path.
- **Standalone Perses with Keycloak OIDC:** Rejected. It preserves the Keycloak identity but leaves the supported COO console path and adds a separate login.
- **Native PatternFly dashboards:** Rejected. Perses panel embedding requires React 18 and the OSAC UI is React 19; a native renderer duplicates Perses.
- **Move metrics to a COO `MonitoringStack`:** Rejected. It replaces UWM with a second Prometheus while CMO still collects platform metrics, and it reopens the OSAC-6980 design.
- **In-cluster Thanos Querier:** Rejected. It has only local retention and bypasses the OSAC-6980 store and gate.
- **Direct OSAC Thanos Query service:** Rejected. It bypasses the `thanos-query-admin` gate.

## Open Questions

1. Does the Perses operator re-sync a changed datasource Secret without a `PersesGlobalDatasource` update? The refresher assumes it does not and updates the annotation.
2. Does the target COO version support the `PersesGlobalDatasource` `v1alpha2` schema and the Red Hat build of Perses? The installer must pin a version that does.

## Test Plan

Not required until targeted at a release. Candidate scenarios:

- The platform overview renders data from the OSAC Thanos gate.
- A tenant row opens the tenant detail dashboard filtered to that namespace.
- The collection row marks a stopped cluster after `stale_seconds`.
- A user outside `osac-cloud-provider-admins` cannot see the dashboard.
- The refresher rotates the token and the dashboard keeps querying.
- A gate 401 shows an error panel.

## Graduation Criteria

Not targeting a release yet. Expected stages: Dev Preview, Tech Preview, GA with the supported COO Perses version.

## Upgrade / Downgrade Strategy

No OSAC CRD or API change. Upgrade adds the COO resources, the Perses dashboards, and the OSAC UI link. Downgrade removes them; the OSAC-6980 metrics pipeline and the OSAC UI continue to work.

## Version Skew Strategy

The COO, Perses operator, and OpenShift console must be compatible. The installer pins the COO channel and the Perses CRD API version. The OSAC UI link depends on the console's Perses page path; a console upgrade can change the path and break the link.

## Support Procedures

- Dashboard missing: check COO, the `UIPlugin`, the Perses operator, and the `PersesDashboard` status.
- Panels return 401: check the token refresher, the Keycloak client, and the Secret.
- Panels return no data or the user cannot see the dashboard: check the OSAC-6980 Thanos gate, the metric catalog queries, membership in `osac-cloud-provider-admins`, and the project RoleBindings.
