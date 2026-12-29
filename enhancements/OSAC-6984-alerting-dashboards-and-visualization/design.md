---
title: cloud-provider-admin-dashboards
authors:
  - amoren@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-28
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7001
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-6980-metrics-collection-storage-and-querying/design.md"
replaces: []
superseded-by: []
---

# Admin dashboards: OSAC UI for the Provider Admin, ACM console for the Infrastructure Admin

## Summary

The Cloud Provider Admin opens three dashboards — platform overview with a tenant table, tenant detail, and services health — inside the OSAC UI: a new dashboards panel embeds Perses views and reads the MCO hub Thanos through the OSAC query gates. The Cloud Infrastructure Admin opens the built-in ACM dashboards in the ACM console; OSAC adds no dashboards for that persona. See [PRD](prd.md) for detailed requirements.

## Motivation

The OSAC-6980 work gives the personas a PromQL endpoint but no way to see the platform at a glance. The Provider Admin cares about tenancy — which tenant hogs resources, faces issues, or has downtime — so the tenant-annotated views belong behind the Keycloak identity in the OSAC UI. The Infrastructure Admin cares only about infrastructure status — nodes, control planes, fleet health — which the built-in ACM dashboards already provide. The Perses 0.56 beta line is the first with React 19 peers, so the OSAC UI (React 19) can embed Perses views natively instead of linking out to a console.

### Goals

- Render the OSAC dashboards inside the OSAC UI as a new panel, not an external link.
- Read the MCO hub Thanos through the OSAC query gates only.
- Keep tenant attribution on the derived `osac:*` series behind the gates.
- Use the built-in ACM dashboards for the Infrastructure Admin without modifying them.

### Non-Goals

- Tenant grouping inside the built-in ACM dashboards; deferred to an upstream request to ACM. The eight tenant-aware VM dashboards this design ships are OSAC-owned copies, not modifications of ACM's dashboards (see Implementation Details).
- Alerting rules, alert delivery, and notification channels. The PRD title's "alerting" is legacy naming; the scope of both documents excludes alerting.
- Tenant Admin and Tenant User dashboards (the tenant query authorizer work), and the collection, storage, attributed catalog, and gate upstream (the metrics design, OSAC-6980).

## Proposal

```mermaid
flowchart LR
    subgraph HUB["ACM hub cluster"]
        subgraph OUI["OSAC UI"]
            PANEL["Dashboards panel (new)"]
            PROXY["OSAC UI proxy"]
        end
        STORE[("Hub Thanos")]
        ACMDSH["ACM dashboards"]
        DSH["OSAC dashboards (new)"]
        GATE["OSAC query gates"]
    end
    PANEL --> PROXY
    PROXY --> DSH
    PANEL --> GATE
    GATE --> STORE
    KCM["Keycloak"] --> GATE
    ACMC["ACM console"] --> ACMDSH

    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class PANEL,DSH new
```

### Workflow Description

**Provider Admin.** The admin signs in to the OSAC UI with the Keycloak identity and opens the Dashboards panel. The panel lists the three OSAC dashboards: platform overview (with the tenant table), tenant detail, and services health. When `acmMimics` is enabled, the tenant row opens the per-VM dashboards (vm-inventory and vm-utilization) filtered to that tenant, and the rest of the VM set (rightsizing, over/underestimation, top-consumers, service-level, time-in-status) is reachable from the panel's dashboard list for per-tenant capacity analysis. The admin opens one; the panel fetches the dashboard resource through the OSAC UI proxy, which reads the hub Perses, and renders it with embedded Perses views. Metrics queries do not use the proxy: the `PersesDatasource` points at the `thanos-query-admin` gate Route, so each query goes from the browser straight to the gate, and from the gate to the hub Thanos. The admin changes the time range, filters the tenant table by organization and project, and opens one tenant's detail view from a row. A covered cluster whose last sample is older than the collection interval is marked stale in the overview.

**Infrastructure Admin.** The admin opens the ACM console and its built-in dashboards (nodes, etcd, API server, fleet). No OSAC component sits in this path; access is the ACM console's RBAC for the `osac-cloud-infrastructure-admins` group.

### API Extensions

No new OSAC gRPC service, CRD, admission webhook, or fulfillment API: the extension surface is installer-applied Perses resources and existing routes. The installer adds `PersesDashboard` and `PersesDatasource` resources — CRDs owned by the Perses operator shipped with the Multicluster Observability add-on (MCOA) — into the OSAC Perses project; MCOA does not reconcile the OSAC project, so the resources are OSAC-owned. The installer applies them on upgrade and removes them on uninstall; drift is reconciled by the installer's apply on the next upgrade or re-install.

| Interface | Owner | Caller | Permission |
|---|---|---|---|
| 11 `PersesDashboard` CRs — 3 OSAC-native (platform overview, tenant detail, services health) + 8 tenant-aware VM dashboards — in the installer namespace | OSAC installer; reconciled by the Perses operator | OSAC UI proxy, serving the dashboards panel | OSAC UI session with Keycloak realm role `cloud-provider-admin` |
| `PersesDatasource` `osac-thanos-admin` (`kubernetesAuth`, enabled) | OSAC installer | Browser datasource queries; OpenShift-token path (ACM console path) | `thanos-query-admin-openshift` gate: OpenShift TokenReview + group `osac-cloud-infrastructure-admins`, scope platform |
| `PersesDatasource` `osac-thanos-keycloak` (`client.oauth`, disabled until its credentials Secret exists) | OSAC installer | Browser datasource queries; OSAC UI panel path | `thanos-query-admin` gate: Keycloak OIDC, realm `osac`, azp/aud `osac-ui,osac-cli`, realm role `cloud-provider-admin`, scope platform or provider |
| OSAC UI proxy route (dashboard-resource fetch) | OSAC UI | Dashboards panel | OSAC UI session with `cloud-provider-admin`; sessions without the role are rejected |
| Gate Route `thanos-query-admin` | OSAC-6980 | Browser (datasource) | Keycloak OIDC token with azp/aud `osac-ui,osac-cli` (chart default, overridable via `keycloak.adminAudience`) and realm role `cloud-provider-admin` |
| Gate Route `thanos-query-admin-openshift` | OSAC-6980 | Browser (datasource) | OpenShift TokenReview + group `osac-cloud-infrastructure-admins` |

Both gates enforce a five-endpoint allowlist, inject the visibility matcher, and reach the hub Thanos over the gate's own mTLS certificate — the viewer's token is never forwarded upstream. Each gate's NetworkPolicy admits only router ingress on port 9092; the browser reaches the Route directly.

## UX Alignment

No `osac-ux/libs/ui-components/src/api/v1/` file matches: this enhancement adds no Fulfillment API resource or field. The dashboards panel is OSAC-UI-local frontend work.

## Implementation Details/Notes/Constraints

- **Panel embedding.** The panel embeds Perses `ViewDashboard` components from the `@perses-dev` packages, pinned to the 0.56 beta line (first with React 19 peers; the OSAC UI is React 19). Native embedding is the selected path. The iframe fallback applies only if the beta proves unstable at Dev Preview; switching swaps the render layer only — the panel's URL contract stays — and the fallback is validated by the same E2E rendering scenarios against an iframe build.
- **Query path.** Metrics queries do not use the OSAC UI proxy: each goes from the browser straight to a gate Route, and the gate stays the only path to the store. The OSAC UI panel path uses `osac-thanos-keycloak` (`client.oauth`): the browser holds the Keycloak access token from the OSAC UI OIDC session, Perses's oauth guard attaches it, and the datasource sends it as the bearer token on every query to the `thanos-query-admin` gate Route. The gate accepts azp/aud `osac-ui,osac-cli` (chart default, overridable via `keycloak.adminAudience`) and requires the realm role `cloud-provider-admin` — verified against the live gate, so the OSAC-6980 audience contract is answered, not open. `osac-thanos-admin` uses `kubernetesAuth` to forward the viewer's OpenShift token to the `thanos-query-admin-openshift` gate (the ACM console path, validated live); the panel path does not use it. The Keycloak datasource ships disabled until its credentials Secret (clientID/clientSecret) exists. Which MCO query endpoint the gates front is the metrics design's (OSAC-6980) decision.
- **Installer resources.** The installer chart (osac monorepo PR #3513, branch `OSAC-6984-acm-dashboards`) applies 11 `PersesDashboard` resources into a namespace it also creates: the 3 OSAC-native dashboards plus 8 tenant-aware VM dashboards (vm-inventory, vm-utilization, vm-rightsizing, vm-overestimation, vm-underestimation, vm-top-consumers, vm-service-level, vm-time-in-status), and the two `PersesDatasource` resources above. `observability.dashboards.{enabled,namespace}` gate the resources, `observability.dashboards.acmMimics` additionally enables the 8 VM dashboards, and `observability.dashboards.datasource.{openshift.enabled, keycloak.{enabled,tokenURL,credentialsSecret}}` gate the datasources. Datasources and dashboards must share the namespace: Perses resolves a dashboard's datasource only within the same project, and every panel query references the datasource by name.
- **acmMimics scope.** The 8 VM dashboards are OSAC-owned copies rendered from ACM's MCOA dashboard builders, joined with `osac_vm_owner_info` for tenant attribution; they live in the OSAC project as separate `PersesDashboard` CRs. They are not modifications of ACM's dashboards, so they do not violate the PRD's exclusion — "tenant grouping inside the built-in ACM dashboards" covers ACM's own dashboards only. The PRD's scope decision stands: ACM's dashboards stay untouched; tenant awareness lives in OSAC's copies.
- **Wizard uptake.** The new installer values and their schema changes trigger the Enclave Wizard pipeline (values schema, plugin uptake, Wizard controls). The values are plain boolean/string/object with standard schema constructs, so the Wizard renders them automatically; the explicit uptake control is deferred to the installer Wizard uptake work owned by the installer team, tracked as part of the OSAC-6984 implementation tasks.
- **Tenant attribution.** The dashboards group by `osac_tenant` and `osac_project` on the attributed `osac:*` series produced by the OSAC-6980 work; the VM dashboards join those series against `osac_vm_owner_info`, with `label_replace` mapping `exported_namespace` to `namespace`. Raw series without tenant labels appear only in ACM's dashboards, grouped by cluster and namespace. Missing or ambiguous ownership shows no data, not wrong-tenant data; the dashboards surface the gap as an empty panel.
- **Stale detection.** The overview computes staleness in the panel query as `time() - max by (cluster) (timestamp(up))`: each cluster is one row, stale when its newest `up` sample across all of its scrape jobs is older than the configured collection interval (default: one scrape interval). A cluster with no `up` series at all is also stale, never healthy. The services-health dashboard shows one row per job (`fulfillment-*`, `osac-metering`, `echo-adapter`): `up == 0` is unhealthy, and a missing series for a job means not scraped — shown as stale/unknown, not healthy.

## Security Considerations

The gate authenticates the viewer's own Keycloak token — there is no shared service account — so a stolen credential is a stolen user session with its own expiry. The gate remains the authorization boundary: the datasources point only at the gate Routes, and each gate's NetworkPolicy accepts only the router (the browser reaches the gate through the Route). The viewer's token is never forwarded upstream: the gate's own mTLS certificate carries the hop to the store. Tenant identity never reaches the MCO store; attribution lives only on the derived `osac:*` series behind the gate.

## Failure Handling and Recovery

| Situation | What the user sees | Recovery |
|---|---|---|
| Keycloak unavailable or the token expires | Panels show an error | The panel re-authenticates on its next request; the next success restores queries |
| Perses server, dashboard-resource fetch, or a gate query fails | The panel shows an error state, not a blank page | The proxy retries on the next panel open; MCOA reconciles the Perses server; the gate is OSAC-6980's component |
| Thanos returns no or partial series, or a covered cluster stops reporting | Empty panels; the stale row marks the cluster after the collection interval | The OSAC-6980 collection pipeline recovers; the stale mark clears on the next fresh sample |
| Keycloak datasource credentials Secret missing | The Keycloak datasource stays disabled; panel queries fail | Creating the Secret and re-enabling `observability.dashboards.datasource.keycloak` lets the installer apply the enabled datasource |

## RBAC / Tenancy

No new OSAC resource, tenant annotation, or OPA policy. The dashboards panel is visible only to the OSAC UI `admin` role (Keycloak `cloud-provider-admin`); the proxy rejects unscoped dashboard-resource requests and the gates reject unscoped queries. No Tenant Admin or Tenant User can open the panel or query the gates. The built-in ACM dashboards use the ACM console's own RBAC (`osac-cloud-infrastructure-admins` on the OpenShift-mode gate); the Infrastructure Admin sees only the platform/infrastructure series, never tenant annotations.

## Observability and Monitoring

No new observability changes. Existing monitoring mechanisms apply: the proxy and gates are OSAC services scraped by the OSAC-6980 collection, and the services-health dashboard itself shows their freshness.

## Risks and Mitigations

- **Perses 0.56 beta instability in React 19.** Mitigated by the iframe fallback (same panel contract) and a `@perses-dev` pin that moves only with an OSAC release.
- **Gate or Thanos outage.** Mitigated by the stale mark and the panel error state; the OSAC-6980 pipeline recovers the data path.
- **Installer drift on the dashboard resources.** Mitigated by the installer apply on every upgrade and re-install.
- **Stolen admin credential.** Mitigated by the gates' NetworkPolicy scope, short-lived Keycloak token lifetimes, and gate logs that record every query for audit.

## Drawbacks

- Embedding a beta Perses line couples the OSAC UI release to the `@perses-dev` pin until Perses 0.56 reaches stable.
- Metrics queries bypass the OSAC UI proxy, so the panel depends on the gate Routes' availability and the panel cannot add proxy-side caching.

## Alternatives (Not Implemented)

- **Embed via iframe or link out to the hub console's Perses page:** not selected; native embedding is the chosen path, with the iframe only as the unstable-beta fallback (see Panel embedding) and the link-out superseded because the Provider Admin stays in the OSAC UI.
- **Modify ACM's own dashboards:** rejected. MCOA builds and reconciles its own dashboards in its own projects; OSAC ships its own copies rendered from the MCOA builders as separate CRs (see acmMimics scope).
- **Native PatternFly charts without Perses:** rejected. It duplicates Perses rendering and loses dashboard-as-code resources.

## Test Plan

### Unit Tests

- The UI proxy rejects dashboard-resource requests whose session lacks the `cloud-provider-admin` realm role.
- The datasource forwards the viewer's token to its gate Route and never sends a query outside it.
- The stale threshold computation marks a cluster stale when the newest `up` sample age across its jobs exceeds the configured interval; a cluster with no `up` series, and a services-health job with a missing series, are stale/unknown, never healthy.

### Integration Tests

- In a kind cluster with MCO and the OSAC gates: the panel's query reaches the hub Thanos through the gate and returns series; the installer applies the 3 OSAC-native `PersesDashboard` resources and both datasources — the 8 VM dashboards only when `acmMimics` is set — and removes them on uninstall.
- The `thanos-query-admin` gate accepts a Keycloak token with azp/aud `osac-ui,osac-cli` and the `cloud-provider-admin` realm role, and rejects a token with any other audience.
- A direct query to either gate Route without a token fails with 401/403; a tenant-role token fails on the Keycloak gate, an OpenShift token without `osac-cloud-infrastructure-admins` fails on the OpenShift gate, and a tenant-role session cannot fetch dashboard resources through the proxy. Every datasource query URL in the applied `PersesDatasource` resources is its gate Route, and the datasources and dashboards share the installer namespace.

### E2E Tests

- The Provider Admin opens the OSAC UI, opens the Dashboards panel, and sees the tenant table grouped by organization and project.
- A tenant row opens the tenant detail view filtered to that tenant; with `acmMimics` on, it also reaches the vm-inventory and vm-utilization dashboards filtered to that tenant.
- A stopped reporting cluster is marked stale in the overview.
- A refreshed Keycloak session continues queries without an error panel.
- The Infrastructure Admin opens the built-in ACM dashboards in the ACM console and sees covered clusters.

## Graduation Criteria

- Dev Preview: the panel renders the three dashboards in the integration environment against the MCO hub store; Tech Preview: session refresh and stale marking survive a 72-hour soak without error panels.
- User-facing documentation (panel guide, ACM-console path, enable/disable procedure) is tracked with the OSAC-6984 implementation tasks; the feature targets the first OSAC release following OSAC-6980's gate availability.
- GA: the five E2E scenarios pass against the pinned `@perses-dev` version.

## Upgrade / Downgrade Strategy

Upgrade applies the new dashboard resources and installer values; the panel appears for the `admin` role. Downgrade removes only OSAC-owned resources; MCOA's dashboards and the MCO backend are untouched. The `@perses-dev` pin moves only with an OSAC release.

## Version Skew Strategy

The feature adds no node or control-plane coupling: it is installer-applied Perses resources plus a UI panel. The dashboards may briefly coexist with an older OSAC-6980 gate or hub Thanos during staggered upgrades — the panel then shows empty panels or the error state, never wrong-tenant data, and recovers once both sides are present. The gates' audience and role contract is owned and versioned by the OSAC-6980 chart; the integration scenario pins the current contract (azp/aud `osac-ui,osac-cli`). The `@perses-dev` pin moves only with an OSAC release, so the panel and the hub Perses server can skew briefly during upgrade; the panel renders whatever the hub Perses serves.

## Support Procedures

Symptoms and where to look: error panels point at the gates or Perses — check the `thanos-query-admin` / `thanos-query-admin-openshift` gate logs (they record every query) and the Perses server pod; empty tenant panels point at missing `osac:*` attribution or missing `osac_vm_owner_info` ownership (shown as no data, never wrong-tenant data); stale cluster rows point at the OSAC-6980 collection pipeline. To disable the feature, set `observability.dashboards.enabled` to `false` (`acmMimics` to `false` disables only the 8 VM dashboards): the installer removes the OSAC-owned resources on its next apply. This has no consequence for running workloads or the MCO backend — the dashboards are read-only views — and re-enabling restores the feature without consistency risk.
