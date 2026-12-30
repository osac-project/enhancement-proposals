# Test Plan: Admin dashboards (OSAC-6984)

Elaborated scenarios for the design's Test Plan. Tiers per the [integration testing policy](../../docs/INTEGRATION-TESTING.md); each case names its tier, owner, dependencies, and evidence.

## Unit (owner: OSAC-6984 [DEV])

| # | Scenario | Preconditions | Expected result | Dependencies |
|---|---|---|---|---|
| U1 | Proxy rejects sessions without `cloud-provider-admin` | OSAC UI proxy running; session mock without the realm role | Resource fetch returns 403; panel never renders | none |
| U2 | Datasource queries go only to their gate Route | Rendered `PersesDatasource` CRs | Every query URL is the HTTPS gate Route (`thanos-query-admin-openshift` / `thanos-query-admin`), no bare service names, no http | installer chart render |
| U3 | Stale threshold computation | Synthetic `up` series with controlled timestamps; collection-interval installer value set to a test value | Cluster with newest sample > `stale_seconds` is stale; the variable's default renders from the configured collection interval; choices are 2x/10x/30x multiples of it | none |
| U4 | Missing expected series render `unknown` | Expected-cluster list and expected-job list configured; a covered cluster's and a service's series absent | The cluster and the job render `unknown`, never healthy, never silent | installer values |

## Integration (owner: OSAC-6984 [DEV])

| # | Scenario | Preconditions | Expected result | Dependencies |
|---|---|---|---|---|
| I1 | Installer applies/removes per values | Cluster with COO Perses and MCOA | `enabled=false` removes all 11 dashboards + datasources; `acmMimics=false` removes only the 8 VM dashboards; re-apply reconciles drift | helm render + live cluster |
| I2 | Gate token acceptance and rejection | Both gates deployed | Valid Keycloak token with `cloud-provider-admin` and azp/aud `osac-ui,osac-cli` → 200; without the role → 403; OpenShift token in `osac-cloud-infrastructure-admins` → 200; unauthenticated → 401 | OSAC-6980 gates |
| I3 | Keycloak datasource lifecycle | Installer values `observability.dashboards.datasource.keycloak.{enabled,tokenURL}` with/without values set | Values set → `osac-thanos-keycloak` datasource rendered, forwarding each viewer's own session token; values unset → datasource absent; no Keycloak client and no credentials Secret is ever provisioned | installer chart |

## E2E (owner: [QE] OSAC-9479)

| # | Scenario | Preconditions | Expected result | Dependencies |
|---|---|---|---|---|
| E1 | Provider Admin tenant table | Deployed stack; attributed VMs exist | Tenant table shows per-organization/project rows; a tenant row opens vm-inventory/vm-utilization filtered to that tenant | attributed `osac:*` series |
| E2 | Stale and unknown cluster states | One cluster reporting, one stopped, one never-reporting | Reporting → fresh; stopped → stale after threshold; never-reporting → `unknown` | expected-cluster list |
| E3 | Session refresh continuity | Active CPA session | Token refresh continues queries without error panels | Keycloak |
| E4 | Infrastructure Admin console path | CIA in `osac-cloud-infrastructure-admins` | The 8 VM dashboards render resource use in the ACM console; no organization/project labels | MCOA Perses |
| E5 | Phase-1 Provider Admin console milestone | CPA with an OpenShift identity in `osac-cloud-infrastructure-admins`, panel not yet deployed | The 3 OSAC-native dashboards render in the ACM console with platform visibility; no tenant attribution passes the OpenShift gate | MCOA Perses; phase-1 group membership |

## Negative authorization (owner: OSAC-6984 [DEV], tier: integration)

| # | Scenario | Expected result |
|---|---|---|
| N1 | Tenant Admin session opens the panel | Panel not visible; proxy rejects resource fetch |
| N2 | Direct gate Route query without a token | 401 |
| N3 | Direct gate Route query with a tenant-role token | 403; no partial data |
| N4 | Missing/ambiguous ownership series | No data in the attribution panels, never wrong-tenant data |
