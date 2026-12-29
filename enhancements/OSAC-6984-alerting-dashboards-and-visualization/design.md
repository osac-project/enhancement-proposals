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

- Tenant grouping inside ACM's dashboards; deferred to an upstream request to ACM.
- Editing, forking, or copying MCOA's dashboard builders.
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

**Provider Admin.** The admin signs in to the OSAC UI with the Keycloak identity and opens the Dashboards panel. The panel lists the three OSAC dashboards: platform overview (with the tenant table), tenant detail, and services health. The admin opens one; the panel fetches the dashboard resource through the OSAC UI proxy, which reads the hub Perses, and renders it with embedded Perses views. Metrics queries do not use the proxy: the `PersesDatasource` points at the `thanos-query-admin` gate Route, so each query goes from the browser straight to the gate, and from the gate to the hub Thanos. The admin changes the time range, filters the tenant table by organization and project, and opens one tenant's detail view from a row. A covered cluster whose last sample is older than the collection interval is marked stale in the overview.

**Infrastructure Admin.** The admin opens the ACM console and its built-in dashboards (nodes, etcd, API server, fleet). No OSAC component sits in this path; access is the ACM console's RBAC for the `osac-cloud-infrastructure-admins` group.

### API Extensions

No new OSAC gRPC service, CRD, admission webhook, or fulfillment API. The installer adds `PersesDashboard` and `PersesDatasource` resources (CRDs owned by the Perses operator shipped with MCOA) in the OSAC Perses project; MCOA does not reconcile the OSAC project, so the resources are OSAC-owned. The installer applies them on upgrade and removes them on uninstall; drift is reconciled by the installer's apply on the next upgrade or re-install.

## UX Alignment

No `osac-ux/libs/ui-components/src/api/v1/` file matches: this enhancement adds no Fulfillment API resource or field. The dashboards panel is OSAC-UI-local frontend work.

### Implementation Details/Notes/Constraints

- **Panel embedding.** The panel embeds Perses `ViewDashboard` components from the `@perses-dev` packages, pinned to the 0.56 beta line (first with React 19 peers; the OSAC UI is React 19). Native embedding is the selected path. The iframe fallback applies only if the beta proves unstable at Dev Preview; switching swaps the render layer only — the panel's URL contract stays — and the fallback is validated by the same E2E rendering scenarios run against an iframe build.
- **Query path.** The `PersesDatasource` points at the `thanos-query-admin` gate Route; the gate's upstream is the MCO hub query API. The browser reaches the Route directly — not the OSAC UI proxy — and the gate stays the only path to the store; which MCO query endpoint the gate fronts is the metrics design's (OSAC-6980) decision.
- **Installer resources.** The installer chart applies three OSAC-native `PersesDashboard` resources — platform overview (tenant table), tenant detail, services health — plus one `PersesDatasource`, into a namespace it also creates; `observability.dashboards.{enabled,namespace}` gates them, and `observability.dashboards.acmMimics` additionally enables eight tenant-aware VM dashboards. The datasource and the dashboards must share that namespace: Perses resolves a dashboard's datasource only within the same project. Every panel query in the dashboards references that datasource by name, so no installer configuration beyond the resource values is needed.
- **Authorization.** The panel uses the viewer's OSAC UI OIDC session: the browser holds a Keycloak access token, Perses's oauth guard attaches it, and the datasource's `client.oauth` sends it as the bearer token on every query to the gate Route. The `thanos-query-admin` gate (Keycloak mode) validates the OIDC token, checks its audience, and requires the `cloud-provider-admin` realm role — the exact audience value the gate accepts is OSAC-6980's decision. `client.kubernetesAuth` is not used here: it forwards OpenShift OAuth tokens and serves only the OpenShift-mode gate (`thanos-query-admin-openshift`), not this panel path. The UI proxy rejects dashboard-resource requests whose session lacks the role, and the UI hides the panel for the same reason.
- **Tenant attribution.** The dashboards group by `osac_tenant` and `osac_project` on the attributed `osac:*` series produced by the OSAC-6980 work. Raw series without tenant labels appear only in ACM's dashboards, grouped by cluster and namespace. Missing or ambiguous ownership shows no data, not wrong-tenant data; the dashboards surface the gap as an empty panel.
- **Stale detection.** The overview computes staleness in the panel query as `time() - max by (cluster) (timestamp(up))`: each cluster is one row, stale when its newest `up` sample across all of its scrape jobs is older than the configured collection interval (default: one scrape interval). A cluster with no `up` series at all is also stale, never healthy. The services-health dashboard shows one row per job (`fulfillment-*`, `osac-metering`, `echo-adapter`): `up == 0` is unhealthy, and a missing series for a job means not scraped — shown as stale/unknown, not healthy.

### Security Considerations

The gate authenticates the viewer's own Keycloak token — there is no shared service account — so a stolen credential is a stolen user session with its own expiry. The gate remains the authorization boundary: the datasource points only at the gate, and the gate's NetworkPolicy accepts only the router (the browser reaches the gate through the Route). Tenant identity never reaches the MCO store; attribution lives only on the derived `osac:*` series behind the gate.

### Failure Handling and Recovery

| Situation | What the user sees | Recovery |
|---|---|---|
| Keycloak unavailable or the token expires | Panels show an error | The panel re-authenticates on its next request; the next success restores queries |
| Perses server, dashboard-resource fetch, or a gate query fails | The panel shows an error state, not a blank page | The proxy retries on the next panel open; MCOA reconciles the Perses server; the gate is OSAC-6980's component |
| Thanos returns no or partial series, or a covered cluster stops reporting | Empty panels; the stale row marks the cluster after the collection interval | The OSAC-6980 collection pipeline recovers; the stale mark clears on the next fresh sample |

### RBAC / Tenancy

No new OSAC resource, tenant annotation, or OPA policy. The dashboards panel is visible only to the OSAC UI `admin` role (Keycloak `cloud-provider-admin`); the proxy rejects unscoped dashboard-resource requests and the gate rejects unscoped queries. No Tenant Admin or Tenant User can open the panel or query the gate. The built-in ACM dashboards use the ACM console's own RBAC; the Infrastructure Admin sees only the platform/infrastructure series, never tenant annotations.

### Observability and Monitoring

No new observability changes. Existing monitoring mechanisms apply: the proxy and gates are OSAC services scraped by the OSAC-6980 collection, and the services-health dashboard itself shows their freshness.

## Alternatives (Not Implemented)

- **Embed via iframe or link out to the hub console's Perses page:** not selected; native embedding is the chosen path, with the iframe only as the unstable-beta fallback (see Panel embedding) and the link-out superseded because the Provider Admin stays in the OSAC UI.
- **Edit or fork ACM's dashboards or the MCOA builders:** rejected. MCOA builds and reconciles its own dashboards in its own projects; OSAC ships its own instead.
- **Native PatternFly charts without Perses:** rejected. It duplicates Perses rendering and loses dashboard-as-code resources.

## Risks and Mitigations

- **Perses 0.56 beta instability in React 19.** Mitigated by the iframe fallback (same panel contract) and a `@perses-dev` pin that moves only with an OSAC release.
- **Gate or Thanos outage.** Mitigated by the stale mark and the panel error state; the OSAC-6980 pipeline recovers the data path.
- **Installer drift on the dashboard resources.** Mitigated by the installer apply on every upgrade and re-install.
- **Stolen admin credential.** Mitigated by the gate's NetworkPolicy scope, short-lived Keycloak token lifetimes, and gate logs that record every query for audit.

## Drawbacks

- Embedding a beta Perses line couples the OSAC UI release to the `@perses-dev` pin until Perses 0.56 reaches stable.
- Metrics queries bypass the OSAC UI proxy, so the panel depends on the gate Route's availability and the panel cannot add proxy-side caching.

## Test Plan

### Unit Tests

- The UI proxy rejects dashboard-resource requests whose session lacks the `cloud-provider-admin` realm role.
- The datasource forwards the viewer's token to the gate and never sends a query outside the gate Route.
- The stale threshold computation marks a cluster stale when the newest `up` sample age across its jobs exceeds the configured interval; a cluster with no `up` series, and a services-health job with a missing series, are stale/unknown, never healthy.

### Integration Tests

- In a kind cluster with MCO and the OSAC gates: the panel's query reaches the hub Thanos through the gate and returns series; the installer applies the three `PersesDashboard` resources and the datasource, and removes them on uninstall.
- A direct query to the gate Route without a token fails with 401/403; with a tenant-role token it fails as well, and a tenant-role session cannot fetch dashboard resources through the proxy. Every datasource query URL in the applied `PersesDatasource` is the gate Route, and the datasource and dashboards share the installer namespace.

### E2E Tests

- The Provider Admin opens the OSAC UI, opens the Dashboards panel, and sees the tenant table grouped by organization and project.
- A tenant row opens the tenant detail view filtered to that tenant.
- A stopped reporting cluster is marked stale in the overview.
- A refreshed Keycloak session continues queries without an error panel.
- The Infrastructure Admin opens the built-in ACM dashboards in the ACM console and sees covered clusters.

## Graduation Criteria

- Dev Preview: the panel renders the three dashboards in the integration environment against the MCO hub store; Tech Preview: session refresh and stale marking survive an extended soak without error panels.
- GA: the five E2E scenarios pass against the pinned `@perses-dev` version.

## Upgrade / Downgrade Strategy

Upgrade applies the new dashboard resources and installer values; the panel appears for the `admin` role. Downgrade removes only OSAC-owned resources; MCOA's dashboards and the MCO backend are untouched. The `@perses-dev` pin moves only with an OSAC release.
