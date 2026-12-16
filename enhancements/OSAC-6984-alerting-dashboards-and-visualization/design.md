---
title: cloud-provider-admin-dashboards
authors:
  - amoren@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-03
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

- Moving metrics from user workload monitoring (UWM) or the platform Prometheus to a COO `MonitoringStack`.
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
    subgraph COO["COO namespace"]
        PERSES["Perses server"]
    end
    subgraph OBS["osac-observability"]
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
    class DS,REFRESH new
```

### Workflow Description

1. The `osac-cloud-provider-admins` OpenShift group exists with the Cloud Provider Admin users; the install guide creates the group and adds members. The admin signs in to the OpenShift console and opens **Observe > Dashboards (Perses)**.
2. The admin selects the `osac-observability` project and opens **OSAC platform overview**.
3. The dashboard shows control-plane health, node and hypervisor capacity, cluster control-plane health, collection health, and a tenant table.
4. The admin opens a tenant row in **OSAC tenant detail**, filtered to that tenant's namespace, and sees VM and volume usage.
5. The admin changes the time range or the freshness threshold. The dashboard queries the OSAC Thanos store through the `thanos-query-admin` gate.

### API Extensions

- New `PersesDashboard` resources: `osac-platform-overview` and `osac-tenant-detail`.
- New `PersesDatasource` resource `osac-thanos` in the `osac-observability` project.
- New Kubernetes Secret and token refresher Deployment for the Keycloak service-account token.
- New OSAC UI configuration `console.url` and installer values `observability.dashboards.*`.
- No new OSAC gRPC service, CRD, or fulfillment API.

## UX Alignment

The dashboard is a Perses page in the OpenShift console, not an OSAC UI page. The OSAC UI adds only a navigation link. No `osac-ux` `@temp-api` file applies because there is no new OSAC resource or field.

## Implementation Details/Notes/Constraints

### Keep the metrics pipeline

The OSAC-6980 design is unchanged: UWM scrapes OSAC services, the platform Prometheus scrapes the platform, both remote-write to Thanos, and the two admin gates front Thanos. This design consumes that store.

### Enable COO Perses

The installer server-side-applies the shared COO `UIPlugin` named `monitoring`, setting only `spec.monitoring.perses.enabled: true` and preserving other fields. It pins COO 1.5.5 or later and adds `observability.dashboards.enabled`, `observability.dashboards.consoleURL`, and `observability.dashboards.cooChannel` to the chart values and schema.

### Connect Perses to the OSAC Thanos gate

Create a `PersesDatasource` in the `osac-observability` project:

```yaml
apiVersion: perses.dev/v1alpha2
kind: PersesDatasource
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
            url: https://thanos-query-admin-osac-observability.<cluster-domain>
            secret: osac-perses-thanos-token
  client:
    tls:
      enable: true
      caCert:
        type: file
        certPath: /ca/router-ca.crt
```

The installer adds the ingress CA (`router-ca`) to the Perses server trust bundle; the datasource reads it at `/ca/router-ca.crt`. The URL is the OSAC-6980 `thanos-query-admin` Route host, so Perses reaches the gate through the router and the gate's NetworkPolicy still accepts only the router. The `osac-perses-thanos-token` Secret holds the Perses `authorization` spec with a bearer token. The token belongs to a Keycloak client named `osac-perses`; the installer adds it to `global.observability.keycloak.adminAudience` and gives the service account the realm role `cloud-provider-admin`. The gate accepts the token and returns the full Cloud Provider Admin (CPA) view, including metering.

### Refresh the token

A Deployment `osac-perses-token-refresher` in `osac-observability` refreshes every 30 minutes and serves `/metrics` on port 8080:

1. Requests a client-credentials token from Keycloak for `osac-perses`.
2. Writes the token into the `osac-perses-thanos-token` Secret.
3. Touches the `PersesDatasource` annotation so the Perses operator reconciles the Secret.

The installer sets the `osac-perses` client access-token lifespan to one hour and creates the `osac-perses-credentials` Secret. A failed refresh leaves the previous token in place until it expires; then panels return 401. The refresher logs failures and exposes `osac_perses_token_refresh_total{result}` and `osac_perses_token_refresh_last_success_timestamp_seconds`; a ServiceMonitor selects it.

### Define the dashboards

The dashboards use the queries in the OSAC-6978 metric catalog. The platform overview has these rows:

- **Control plane:** request rate, error ratio, p95 latency, database latency, event-publish errors, operator reconcile errors.
- **Business and capacity:** metering heartbeat lag, skipped events, dead-letter depth; node CPU and memory headroom; per-VM CPU, memory, steal, and wait.
- **Clusters and collection:** control-plane `up`, API server 5xx, API latency; newest `up` sample age per cluster and per scrape job.
- **Tenants:** `count by (namespace) (kubevirt_vm_info)` gives one row per namespace with VMs; the tenant column links to the tenant detail dashboard with `var-tenant=<namespace>`. Tenants with no VM series, such as cluster-only tenants, do not appear.

The tenant detail dashboard has one `tenant` variable from `label_values(kubevirt_vm_info, namespace)` and these rows:

- **VMs:** count and state, CPU, memory, network, and storage for `namespace="$tenant"`.
- **Volumes:** claim phase, capacity, and in-use state for the tenant's volumes.

A `stale_seconds` variable defaults to the configured scrape interval (30 seconds). The collection row marks a cluster or scrape job stale when `time() - timestamp(up) > $stale_seconds`.

Per-tenant cluster control-plane filtering is not in this design: cluster series do not carry a tenant label, and the CPA datasource does not apply the tenant query predicate. Cluster health is fleet-wide on the platform dashboard.

### Link from the OSAC UI

Add a `Dashboards` navigation item for the `admin` role. The item uses the configured `console.url` and opens the `osac-observability/osac-platform-overview` dashboard in a new tab; the tenant detail is one click away.

### RBAC

- The `osac-observability` project is visible in the console only to the `osac-cloud-provider-admins` OpenShift group. The `PersesDashboard` and datasource RBAC use the COO viewer roles.
- The installer creates the empty `osac-perses-thanos-token` Secret. The refresher Role allows `get/update` on that Secret and `patch` on the `PersesDatasource`; the Perses operator reads the Secret.
- The Keycloak `osac-perses` service account has only the realm role `cloud-provider-admin`.
- The OSAC UI link is shown only for the `admin` role.

## Security Considerations

The console login and the data query use different identities. The Cloud Provider Admin signs in to the OpenShift console with an OpenShift identity. The Perses datasource uses a Keycloak service-account token with `cloud-provider-admin`. The project RBAC restricts viewers to the `osac-cloud-provider-admins` group, so every viewer is a Cloud Provider Admin and the service-account scope matches the viewer scope.

The token is a shared credential. Store it in a Secret, restrict RBAC, rotate it every 30 minutes, and use a dedicated Keycloak client. The OSAC-6980 gate remains the only path to Thanos; Perses reaches it through the Route, and the gate's NetworkPolicy still accepts only the router. No tenant user or Tenant Admin can see the dashboards.

## Failure Handling and Recovery

| Situation | What happens | Recovery |
|---|---|---|
| Keycloak unavailable or the token expires | Panels return 401. | The refresher retries every 30 minutes; the next success restores queries. |
| OSAC Thanos gate unavailable | Panels return an error. | The OSAC-6980 pipeline recovers; the dashboard re-queries. |
| COO or the Perses UI plugin is not installed | The dashboards do not appear in the console. | The installer checks COO and the `UIPlugin`; the OSAC UI link shows the console page without the dashboard. |
| A covered cluster stops reporting | The collection row marks it stale after `stale_seconds`. | The OSAC-6980 pipeline health signal identifies the cluster. |

## RBAC / Tenancy

No new OSAC resource, tenant annotation, or OPA policy is added. The dashboards are in the `osac-observability` project and are restricted to the `osac-cloud-provider-admins` OpenShift group. No tenant role can open the dashboards. The datasource queries with the `cloud-provider-admin` role and sees every tenant, which matches the Cloud Provider Admin persona.

## Observability and Monitoring

The token refresher exposes:

- `osac_perses_token_refresh_total{result}`: one increment per refresh attempt; `osac_perses_token_refresh_last_success_timestamp_seconds` records the last success.

The refresher logs failures. This design adds no alert rule; alerting and observability-of-observability are out of scope. The collection row in the dashboard shows the freshness of the metrics the dashboard uses.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| COO Perses support level differs by OpenShift version. | Pin COO 1.5.5 or later and verify the support matrix for the target OpenShift release. |
| The Cloud Provider Admin has no OpenShift identity. | The install guide creates the `osac-cloud-provider-admins` group and adds the CPA users. An empty group hides the dashboards. |
| The shared service-account token is stolen. | Dedicated Keycloak client, one-hour token lifetime, Secret RBAC, 30-minute rotation. |

## Drawbacks

- The Cloud Provider Admin leaves the OSAC UI to open the dashboard.
- The persona needs an OpenShift identity in addition to the Keycloak identity.
- The dashboard is a link, not an embedded OSAC UI page.

## Alternatives (Not Implemented)

- **Grafana:** Rejected. AGPLv3 and not the Red Hat-supported COO dashboard path.
- **Standalone Perses with Keycloak OIDC:** Rejected. It preserves the Keycloak identity but leaves the supported COO console path and adds a separate login.
- **Native PatternFly dashboards (including the existing mock `/admin/observability` page):** Rejected. Perses panel embedding requires React 18 and the OSAC UI is React 19; the mock page has no live data and a native renderer duplicates Perses.
- **Move metrics to a COO `MonitoringStack`:** Rejected. It replaces UWM with a second Prometheus while the Cluster Monitoring Operator (CMO) still collects platform metrics, and it reopens the OSAC-6980 design.
- **Bypassing the gate (in-cluster Thanos Querier or direct OSAC Thanos):** Rejected. Local retention or no authorization boundary.

## Test Plan

Candidate tests; not required until release targeting.

- **Unit:** a Keycloak failure or Secret write failure keeps the old token and increments the failure metric; a successful write patches the `PersesDatasource` annotation.
- **Integration:** in the integration environment, the datasource reconciles and the Perses pod reaches the gate through the Route; a user outside `osac-cloud-provider-admins` cannot see the dashboard.
- **E2E:** the overview renders from Thanos; a tenant row opens the tenant detail; a stopped cluster is marked stale; the refresher rotates the token; a gate 401 shows an error panel.

## Graduation Criteria

- Dev Preview: both dashboards render in the integration environment against UWM and Thanos.
- Tech Preview: token rotation survives two hours without a 401.
- GA: the five E2E scenarios pass on the pinned COO 1.5.5+ version.

## Upgrade / Downgrade Strategy

No OSAC CRD or API change. Upgrade server-side-applies the shared `UIPlugin` field and adds the `osac-observability` dashboards, datasource, refresher, and OSAC UI link. Downgrade removes only OSAC-owned resources and the `perses.enabled` field; other COO consumers keep Perses.

## Version Skew Strategy

The COO, Perses operator, and OpenShift console must be compatible. The installer pins the COO channel and the Perses CRD API version. The OSAC UI link depends on the console's Perses page path; a console upgrade can change the path and break the link.

## Support Procedures

- Dashboard missing: check COO, the `UIPlugin`, the Perses operator, and the `PersesDashboard` status.
- Panels return 401: check the token refresher, the Keycloak client, and the Secret.
- Panels return no data or the user cannot see the dashboard: check the OSAC-6980 Thanos gate, the metric catalog queries, membership in `osac-cloud-provider-admins`, and the project RoleBindings.
