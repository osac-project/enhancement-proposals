---
title: cloud-provider-admin-dashboards
authors:
  - amoren@redhat.com
creation-date: 2026-12-29
last-updated: 2026-12-29
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7001
see-also:
  - "design.md"
---

# Testplan — OSAC-6984 Admin dashboards

Feature and design context: see [design.md](design.md). The design's Test Plan section names the required scenarios; this file holds the cases.

## Overview

- **Feature:** dashboards panel in the OSAC UI (3 OSAC-native dashboards + 8 `acmMimics` VM dashboards), two `PersesDatasource` resources, and the two OSAC query gates as the only query path.
- **Test cases:** 14 (3 unit, 7 integration, 4 E2E).
- **Coverage:** proxy auth, gate auth on both modes, installer apply/remove semantics, datasource routing, tenant attribution, stale detection (present, stale, and all-series-missing cases), session refresh, and the ACM-console path.

## Test Cases

### Unit Tests

#### TC-U-01: Proxy rejects sessions without the admin role

**Tier/owner:** Unit, osac-ui `[DEV]`.

- **Preconditions:** an OSAC UI session exists without the Keycloak realm role `cloud-provider-admin`.
- **Steps:** request a dashboard resource through the OSAC UI proxy.
- **Expected:** the proxy rejects the request; no dashboard resource is returned.

#### TC-U-02: Datasource queries only its gate Route

**Tier/owner:** Unit, osac-installer (rendered resource validation) `[DEV]`.

- **Preconditions:** the `PersesDatasource` resources are applied.
- **Steps:** inspect every datasource query URL in both applied resources; issue a query from the panel.
- **Expected:** every query URL is its gate Route (`osac-thanos-keycloak` → `thanos-query-admin`, `osac-thanos-admin` → `thanos-query-admin-openshift`); the viewer's token is forwarded only to that Route, never to any other host or to Thanos directly.

#### TC-U-03: Stale threshold computation

**Tier/owner:** Unit, osac-installer (dashboard template query) `[DEV]`.

- **Preconditions:** the staleness query `time() - max by (cluster) (timestamp(up{visibility=~"platform|provider"}))` with the `stale_seconds` threshold variable (30/60/300/900).
- **Steps:** evaluate against fixture series — (a) a cluster whose newest `up` sample is within the threshold, (b) a cluster older than the threshold, (c) a covered cluster with no `up` series at all, (d) a services-health job (`fulfillment-*`, `osac-metering`, `echo-adapter`) with a missing series.
- **Expected:** (a) not stale; (b) stale; (c) no row is produced — the cluster is absent from the staleness panel, never shown healthy, and the collection-health `absent()` alert is the compensating control (documented limitation); (d) the job produces no row — never shown healthy.

### Integration Tests

#### TC-I-01: Installer applies and removes dashboard resources per values

**Tier/owner:** Integration (kind with MCO and the OSAC gates), osac-installer `[DEV]`.

- **Preconditions:** a kind cluster with MCO and both gates deployed; installer values as below.
- **Steps:** install with `observability.dashboards.enabled=true`, `acmMimics=false`; re-install with `acmMimics=true`; uninstall; re-install with `enabled=false`.
- **Expected:** only the 3 OSAC-native `PersesDashboard` CRs and both datasources exist initially; the 8 VM dashboards appear only with `acmMimics=true`; uninstall and `enabled=false` remove all OSAC-owned resources; dashboards and datasources share the installer namespace; MCOA's own dashboards are untouched throughout.

#### TC-I-02: Keycloak gate accepts the admin token contract

**Tier/owner:** Integration, osac-observability (gate) `[DEV]`.

- **Preconditions:** a Keycloak token with azp/aud `osac-ui,osac-cli` and realm role `cloud-provider-admin`.
- **Steps:** query the `thanos-query-admin` Route with the token; repeat with a token whose audience differs.
- **Expected:** the valid token passes and returns series through the hub Thanos; the wrong-audience token is rejected.

#### TC-I-03: Gates reject unauthenticated and wrong-role queries

**Tier/owner:** Integration, osac-observability (gate) `[DEV]`.

- **Preconditions:** both gate Routes deployed.
- **Steps:** query each Route with no token; with a tenant-role token (Keycloak gate); with an OpenShift token lacking `osac-cloud-infrastructure-admins` (OpenShift gate); with a tenant-role OSAC UI session against the proxy.
- **Expected:** 401/403 for the tokenless query; role rejections on the respective gates; the proxy refuses dashboard resources to the tenant-role session.

#### TC-I-04: Panel query path reaches hub Thanos through the gate

**Tier/owner:** Integration, osac-observability + osac-ui `[DEV]`.

- **Preconditions:** panel installed with the Keycloak datasource enabled and its credentials Secret present.
- **Steps:** render the platform overview from the browser context of an admin session.
- **Expected:** queries traverse browser → `thanos-query-admin` gate → hub Thanos and return series; the visibility matcher is injected; the viewer's token is not forwarded upstream.

#### TC-I-05: Tenant attribution joins

**Tier/owner:** Integration, osac-installer (dashboard queries) `[DEV]`.

- **Preconditions:** `osac:*` attributed series and `osac_vm_owner_info` present for some VMs; one VM with missing ownership.
- **Steps:** render the tenant table and a VM dashboard.
- **Expected:** rows group by `osac_tenant`/`osac_project`; the VM join maps `exported_namespace` to `namespace`; the VM with missing ownership shows no data in the tenant view — never data attributed to another tenant.

#### TC-I-06: Services health rows

**Tier/owner:** Integration, osac-installer (dashboard queries) `[DEV]`.

- **Preconditions:** `up{job=~"fulfillment-.*|osac-metering|echo-adapter"}` series with one job at 0 and one job absent.
- **Steps:** render the services-health dashboard.
- **Expected:** `up == 0` shows unhealthy; the absent job shows no row, never healthy (limitation covered by TC-U-03 case d).

#### TC-I-07: Keycloak datasource stays disabled without its Secret

**Tier/owner:** Integration, osac-installer `[DEV]`.

- **Preconditions:** `observability.dashboards.datasource.keycloak.enabled=true` but the credentials Secret absent.
- **Steps:** install; then create the Secret and re-apply.
- **Expected:** the datasource is not applied initially (panel queries fail with an error state); after the Secret exists and the value is re-enabled, the installer applies it and queries work.

### E2E Tests

#### TC-E-01: Provider Admin sees the tenant table

**Tier/owner:** E2E, `[QE]`.

- **Steps:** sign in as Provider Admin, open the Dashboards panel.
- **Expected:** the three OSAC dashboards are listed; the platform overview shows the tenant table grouped by organization and project.

#### TC-E-02: Tenant row opens filtered views

**Tier/owner:** E2E, `[QE]`.

- **Steps:** open a tenant row with `acmMimics` on.
- **Expected:** the tenant detail view is filtered to that tenant; vm-inventory and vm-utilization are reachable filtered to the tenant; the remaining VM dashboards are in the panel list.

#### TC-E-03: Stopped-reporting cluster marked stale

**Tier/owner:** E2E, `[QE]`.

- **Steps:** stop a covered cluster's reporting; wait past the selected `stale_seconds` threshold.
- **Expected:** the overview marks the cluster stale; the mark clears on the next fresh sample. (A cluster that never reported appears in the collection-health `absent()` alert, not in the staleness panel.)

#### TC-E-04: Session refresh and the ACM-console path

**Tier/owner:** E2E, `[QE]`.

- **Steps:** refresh the Keycloak session mid-render; separately, sign in as Infrastructure Admin and open the ACM console dashboards.
- **Expected:** queries continue without an error panel after refresh; the ACM dashboards show covered clusters with the console's own RBAC and no OSAC component in the path.
