---
title: cloud-provider-admin-dashboards
authors:
  - amoren@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-6984
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-6980-metrics-collection-storage-and-querying/design.md"
replaces: []
superseded-by: []
---

# Admin dashboards: OSAC UI for the Provider Admin, ACM console for the Infrastructure Admin

## Summary

A new OSAC UI dashboards panel embeds three dashboards — platform overview with a tenant table, tenant detail, and services health — reading the MCO hub Thanos through the OSAC query gates. The installer also adds 8 VM dashboards to the OSAC Perses project, surfaced beside ACM's built-in dashboards in the ACM console for the Infrastructure Admin; those show resource use per VM, and organization/project attribution for that persona is a longer-term goal. See [PRD](prd.md) for detailed requirements.

## Motivation

OSAC-6980 gives the personas a PromQL endpoint but no at-a-glance view. The Provider Admin cares about tenancy, so tenant-annotated views belong behind the Keycloak identity in the OSAC UI. Perses 0.56 beta is the first line with React 19 peers, so the OSAC UI can embed Perses views natively instead of linking out.

### Definitions

- **Perses / `PersesDashboard` / `PersesDatasource`:** the dashboard server shipped with the Multicluster Observability add-on (MCOA) and its CRDs, reconciled by the Perses operator.
- **MCO hub store:** MCOA's hub Thanos, the sole metrics backend; retention is bounded by it (an OSAC-6980 decision).
- **The two gates:** `thanos-query-admin` (Keycloak OIDC, azp/aud `osac-ui,osac-cli`, role `cloud-provider-admin`, scope platform or provider) and `thanos-query-admin-openshift` (TokenReview + group `osac-cloud-infrastructure-admins`, scope platform). OSAC-6980 components; each enforces an allowlist and injects the visibility matcher.
- **Visibility scope:** `platform` (infrastructure series) vs `provider` (adds tenant-attributed series).
- **`osac:*` attributed series:** derived series carrying `osac_tenant`/`osac_project`; the only series with tenant attribution.
- **Covered cluster:** a managed cluster the OSAC-6980 collection is configured to scrape.

### Goals

- Render the OSAC dashboards inside the OSAC UI as a new panel, not an external link.
- Read the hub Thanos through the query gates only.
- Keep tenant attribution on the `osac:*` series behind the gates.
- Use the built-in ACM dashboards for the Infrastructure Admin without modifying them.

### Non-Goals

- Tenant grouping inside ACM's own dashboards (deferred upstream to ACM). The eight VM dashboards here are OSAC-owned copies, not modifications of ACM's; their tenant attribution serves the Provider Admin's filtered views, not the Infrastructure Admin's console path. Organization/project labels in the Infrastructure Admin's view are deferred to [OSAC-9744](https://redhat.atlassian.net/browse/OSAC-9744): the OpenShift gate is platform-only, and an authorized least-privilege attribution contract must be agreed with OSAC-6980 first.
- Alerting rules, delivery, and channels — the PRD title's "alerting" is legacy naming.
- Tenant Admin/User dashboards, and the collection, storage, attributed catalog, and gate upstream (OSAC-6980).

### Guard Rails

Auth invariants every component must preserve:

- Each viewer's own token authenticates to a gate; no shared service account.
- The gate Route is the only browser path to the store; the gate injects the visibility matcher on every query.
- The viewer's token is never forwarded upstream; the gate's own mTLS certificate carries the hop to Thanos.
- Missing or ambiguous tenant attribution shows no data — never wrong-tenant data.

## Proposal

```mermaid
flowchart LR
    subgraph HUB["ACM hub cluster"]
        subgraph OUI["OSAC UI"]
            PANEL["Dashboards panel (new)"]
            PROXY["OSAC UI proxy"]
        end
        STORE[("Hub Thanos")]
        subgraph CONSOLE["ACM console"]
            ACMDSH["ACM dashboards"]
            OSGRP["OSAC VM dashboards (new)"]
        end
        DSH["OSAC dashboards (new)"]
        GATE["OSAC query gates"]
    end
    PANEL --> PROXY
    PROXY --> DSH
    ACMC["Infrastructure Admin"] --> ACMDSH
    ACMDSH -.queries.-> STORE
    OSGRP -.queries.-> GATE
    DSH -.queries.-> GATE
    GATE -.proxied queries.-> STORE
    KCM["Keycloak"] -.tokens.-> DSH
    ACMC --> OSGRP

    classDef new fill:#d8f0df,stroke:#2e7d4f,color:#000
    class PANEL,DSH,OSGRP new
```

### Workflow Description

**Provider Admin.** The tenant-attributed Provider Admin view — the OSAC UI panel (Keycloak identity, embedded dashboards, tenant-table drill-down) behind the Keycloak gate — is this design's target, and the workflow below describes that end state.

**Provider Admin, target workflow.** In the panel, the Dashboards panel lists the three OSAC dashboards; with `acmMimics` enabled, a tenant row opens vm-inventory and vm-utilization filtered to that tenant. Dashboard resources are fetched through the OSAC UI proxy; metrics queries bypass it — the `PersesDatasource` points at the `thanos-query-admin` gate Route, so each query goes browser → gate → Thanos. The admin changes the time range, filters the tenant table, and opens a tenant's detail view.

*Phase 1 milestone.* Before the panel lands, the dashboards are reachable in the ACM console: the console's Perses plugin (MCOA's Perses in the COO namespace) lists the OSAC project's dashboards, and the queries use the `osac-thanos-admin` datasource in that project. The console path serves platform visibility only: the OpenShift gate admits OpenShift identities in the `osac-cloud-infrastructure-admins` group, so a Provider Admin needs that group membership for phase-1 access. Tenant attribution never passes this gate; it arrives with the panel.

**Infrastructure Admin.** The admin opens the ACM console's built-in dashboards (nodes, etcd, API server, fleet) and, beside them, OSAC's 8 VM dashboards in the same console. Queries go through `osac-thanos-admin` with the console session token; access is the console's RBAC for `osac-cloud-infrastructure-admins`. The gate is platform-only, so these dashboards show resource use without organization/project labels; tenant attribution for this persona is a longer-term goal (OSAC-9744, see Non-Goals).

### API Extensions

No new OSAC gRPC service, CRD, admission webhook, or fulfillment API: the extension surface is installer-applied Perses resources and existing routes. The installer adds `PersesDashboard`/`PersesDatasource` resources — CRDs owned by MCOA's Perses operator — into the OSAC Perses project, which MCOA does not reconcile, so they are OSAC-owned.

| Interface | Owner | Caller | Permission |
|---|---|---|---|
| 11 `PersesDashboard` CRs: 3 OSAC-native + 8 VM | OSAC installer; Perses operator | OSAC UI proxy (phase 2); ACM console path (phase 1, platform-only) | OSAC UI session with realm role `cloud-provider-admin`; phase-1 console viewers need OpenShift group `osac-cloud-infrastructure-admins` |
| `PersesDatasource` `osac-thanos-admin` (`kubernetesAuth`, enabled) | OSAC installer | Browser queries; ACM console path | `thanos-query-admin-openshift` gate |
| `PersesDatasource` `osac-thanos-keycloak` (`client.oauth`, forwards each viewer's own OSAC UI session token) | OSAC installer | Browser queries; OSAC UI panel path | `thanos-query-admin` gate |
| OSAC UI proxy route (dashboard-resource fetch) | OSAC UI | Dashboards panel | `cloud-provider-admin`; others rejected |
| Gate Routes `thanos-query-admin` / `-openshift` | OSAC-6980 | Browser (datasource) | Keycloak OIDC (azp/aud `osac-ui,osac-cli`, overridable via `keycloak.adminAudience`) + realm role `cloud-provider-admin`, else 403 / TokenReview + `osac-cloud-infrastructure-admins` |

Both gates reach Thanos over the gate's own mTLS certificate. Each NetworkPolicy admits only router ingress on 9092; the browser reaches the Route directly.

## UX Alignment

No `osac-ux/libs/ui-components/src/api/v1/` file matches: this enhancement adds no Fulfillment API resource or field; the panel is OSAC-UI-local frontend work.

## Implementation Details/Notes/Constraints

- **Panel embedding.** The panel embeds Perses `ViewDashboard` from `@perses-dev`, pinned to the 0.56 beta line (first with React 19 peers), running inside the OSAC UI — no iframe and no link-out; the panel renders Perses components natively as part of the OSAC UI bundle.
- **Query path, panel.** The panel path uses `osac-thanos-keycloak` (`client.oauth`): Perses's oauth guard attaches the viewer's own OSAC UI Keycloak session token, and the datasource sends it as the bearer token on every query to `thanos-query-admin`.
- **Query path, console.** `osac-thanos-admin` uses `kubernetesAuth` to forward the OpenShift token to `thanos-query-admin-openshift` — the ACM console path for the 8 VM dashboards (validated live). The OSAC UI panel does not use it. The MCO query endpoint the gates front is OSAC-6980's decision.
- **Query path, shared contract.** The gate validates azp/aud `osac-ui,osac-cli` plus the `cloud-provider-admin` realm role, else 403 — verified against the live gate, so the audience contract is answered, not open. Both datasources forward the viewer's own token (guard rail above), so the installer provisions no Keycloak client and no credentials Secret.
- **Installer resources (Deployment).** The installer chart (osac monorepo PR #3513) applies the 11 `PersesDashboard` CRs — 3 OSAC-native (platform overview, tenant detail, services health) plus 8 tenant-aware VM dashboards (vm-inventory, vm-utilization, vm-rightsizing, vm-overestimation, vm-underestimation, vm-top-consumers, vm-service-level, vm-time-in-status) — and the two datasources into one namespace (Perses resolves a datasource only within its project). `observability.dashboards.{enabled,namespace}` gate the resources, `acmMimics` additionally enables the 8 VM dashboards, and `observability.dashboards.datasource.{openshift.enabled, keycloak.{enabled,tokenURL}}` gate the datasources. Applied on upgrade and re-install (drift reconciles on the next apply); removed on uninstall or `enabled=false`.
- **acmMimics scope.** The 8 VM dashboards are OSAC-owned copies rendered from ACM's MCOA builders, attributed via the recorded `osac:*` series; they live in the OSAC project as separate CRs beside ACM's, so the PRD's exclusion — "tenant grouping inside the built-in ACM dashboards" — is not violated.
- **Tenant attribution.** The dashboards group by `osac_tenant` and `osac_project` on the recorded `osac:*` series (OSAC-6980's rules join ownership once at record time, fail-closed); the VM dashboards join resource series to `osac:vm_owner:unique` on `(name, namespace)`. Unmatched resources show no data (guard rail above).
- **Stale detection.** The staleness panel computes `time() - max by (cluster) (timestamp(up{visibility=~"platform|provider"}))`: one row per cluster, stale when `now - last sample` exceeds the value selected by the `stale_seconds` variable. That variable's default equals the configured collection interval — the OSAC-6980 collection config exposes it as an installer value, and the dashboard template renders the default from it, not a hardcoded 30s — and the other choices are fixed multiples of it (2x, 10x, 30x).
- **Unknown state, clusters.** A covered cluster with no `up` series at all joins the expected-cluster inventory (`or <expected-clusters info metric>`, e.g. a `kubevirt_hco_system_health_status`-derived fleet list or the fulfillment ClusterOrder inventory once exposed) and shows **unknown**, not absent. Until the inventory metric lands (OSAC-6980 dependency), the panel uses the static expected-cluster list from the installer values. The collection-health panel keeps the `absent()`-based alert as the alerting path.
- **Unknown state, services.** Services health shows one row per job matched by `up{job=~"fulfillment-.*|osac-metering|echo-adapter"}`: `up == 0` is unhealthy; a job whose expected series is missing renders `up=unknown` via the same expected-job inventory join — never silent, never shown healthy. Missing expected series always render a visible state (guard rail above).

### Scale

- 11 dashboards; each render issues roughly 10–40 queries, with refresh intervals of 30s–1m.
- Expected admin population is small (single digits), so steady-state gate load is tens to a few hundred concurrent queries fleet-wide.
- Retention is bounded by the MCO hub store (OSAC-6980's decision), not a dashboards concern.
- First bottleneck: concurrent query fan-out at the gate — the Thanos querier behind it fans out per query, and the gate is shared with OSAC-6980's other consumers. If admin load grows, the mitigation is a longer refresh interval, not new capacity.

### Wizard uptake (Tech debt management)

The new installer values and their schema changes flow through the Enclave Wizard pipeline. The uptake chain:

1. Installer values + JSON-schema change (PR #3513) — plain boolean/string/object values with standard constructs, so the Wizard renders them automatically.
2. Enclave plugin uptake task (installer team) — depends on (1) landing.
3. Wizard control + render verification task (installer team) — depends on (1) landing.

The explicit uptake control is deferred to (2)/(3) and tracked as [OSAC-9746](https://redhat.atlassian.net/browse/OSAC-9746).

## Security Considerations

The gate authenticates the viewer's own token — a stolen credential is a stolen session with its own expiry. The gate remains the authorization boundary: datasources point only at gate Routes, and each NetworkPolicy accepts only the router. Tenant identity never reaches the MCO store. The guard rails above are the invariants under review.

## Failure Handling and Recovery

| Situation | What the user sees | Recovery |
|---|---|---|
| Keycloak unavailable or token expires | Panels show an error | Panel re-authenticates on its next request |
| Perses, resource fetch, or a gate query fails | Error state, not a blank page | Proxy retries on next panel open; MCOA reconciles Perses; the gate is OSAC-6980's |
| No/partial series, or a covered cluster stops reporting | Empty panels; stale row after the threshold; a covered cluster or expected service with no series shows **unknown**, never silence | OSAC-6980 pipeline recovers; unknown and stale marks clear on the next fresh sample |
| OSAC UI unavailable | Provider Admin has no dashboards surface; no data is lost (definitions are stateless CRs, history is in Thanos). The Infrastructure Admin's ACM console path is unaffected | Automatic on UI return; no re-provisioning. A Provider Admin who also holds an OpenShift identity can use the platform-only VM dashboards in the ACM console meanwhile |

## RBAC / Tenancy

No new OSAC resource, tenant annotation, or OPA policy. One role contract end to end: the Keycloak realm role `cloud-provider-admin`, which the OSAC UI maps to its internal `admin` role (the panel-visibility check) and the gate requires in `realm_access.roles` (the query check); both names refer to the same Keycloak role. The panel is visible only to sessions with that role; the proxy rejects unscoped resource requests and the gates reject unscoped queries. No Tenant Admin or User can open the panel or query the gates. The ACM dashboards use the console's RBAC; the Infrastructure Admin sees only platform series.

## Observability and Monitoring

No new observability changes. Existing monitoring applies: the proxy and gates are scraped by the OSAC-6980 collection, and services health shows their freshness.

## Risks and Mitigations

- **Perses 0.56 beta instability in React 19.** Mitigated by the `@perses-dev` pin, which moves only with an OSAC release; instability would surface as panel render errors in the OSAC UI, fixed by moving the pin in a release.
- **Gate or Thanos outage.** Mitigated by the stale mark and the error state; the OSAC-6980 pipeline recovers.
- **Installer drift.** Mitigated by the installer apply on every upgrade and re-install.
- **Stolen admin credential.** Mitigated by NetworkPolicy scope, short-lived Keycloak tokens, and gate logs recording every query.

## Drawbacks

- Embedding a beta Perses line couples the OSAC UI release to the `@perses-dev` pin until 0.56 reaches stable.
- Queries bypass the OSAC UI proxy, so the panel depends on gate Route availability and cannot add proxy-side caching.
- Until the expected-inventory metric lands (OSAC-6980), the unknown state for never-reporting clusters and missing services comes from the static expected list in the installer values, so it can lag a newly added or removed cluster until the next apply.

## Alternatives (Not Implemented)

- **Embed via iframe or link out to the hub Perses page:** not selected; Perses components run natively inside the OSAC UI, and link-out is superseded because the Provider Admin stays in the OSAC UI.
- **Modify ACM's own dashboards:** rejected; MCOA reconciles its own dashboards in its own projects, and OSAC ships separate copies rendered from the MCOA builders.
- **Native PatternFly charts without Perses:** rejected; it duplicates Perses rendering and loses dashboard-as-code.

## Open Questions

None.

## Test Plan

Required scenarios, with preconditions, expected results, tiers, and owners, are elaborated in [testplan.md](testplan.md); the summary:

- **Unit:** proxy rejects sessions without `cloud-provider-admin`; datasource queries go only to their gate Route; stale threshold computation, and a missing expected cluster or service job renders `unknown`, never healthy and never silent.
- **Integration:** installer applies/removes resources per values (`acmMimics` gates the 8 VM dashboards); gate token/audience/role acceptance and rejection on both gates and the proxy.
- **E2E:** Provider Admin sees the tenant table; a tenant row opens filtered views; a stopped-reporting cluster is marked stale; session refresh continues queries; the Infrastructure Admin sees covered clusters in the ACM console.

## Graduation Criteria

- Phase 1 milestone: the three OSAC-native dashboards render in the ACM console with platform visibility for OpenShift-identity viewers in `osac-cloud-infrastructure-admins` (E5). Dev Preview: the panel renders the three dashboards against the MCO hub store in the integration environment. Tech Preview: session refresh and stale marking survive a 72-hour soak without error panels. GA: the E2E scenarios pass against the pinned `@perses-dev` version.
- User-facing documentation (panel guide, ACM-console path, enable/disable) is tracked with the OSAC-6984 tasks; the feature targets the first OSAC release following OSAC-6980's gate availability.

## Upgrade / Downgrade Strategy

Upgrade applies the new resources and values; the panel appears for the `cloud-provider-admin` role. Downgrade removes only OSAC-owned resources; MCOA's dashboards and the MCO backend are untouched.

## Version Skew Strategy

No node or control-plane coupling. Dashboards may briefly coexist with an older gate or Thanos during staggered upgrades — the panel shows empty panels or the error state (guard rail above), and recovers once both sides are present. The gates' audience/role contract is owned by the OSAC-6980 chart; the integration scenario pins the current contract. The `@perses-dev` pin moves only with an OSAC release, so the panel and hub Perses can skew briefly.

## Support Procedures

Error panels point at the gates or Perses — check the gate logs (every query is recorded) and the Perses pod. Empty tenant panels point at missing `osac:*` attribution or `osac:vm_owner:unique` ownership. Stale rows point at the OSAC-6980 collection. To disable, set `observability.dashboards.enabled=false` (`acmMimics=false` disables only the 8 VM dashboards); the installer removes the OSAC-owned resources on its next apply, with no consequence for running workloads or the MCO backend.
