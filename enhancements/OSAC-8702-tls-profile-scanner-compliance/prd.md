# OSAC-8702: TLS profile and scanner compliance

| Field       | Value |
|-------------|-------|
| Author(s)   | Ofer Bochan |
| Jira        | [OSAC-8702](https://redhat.atlassian.net/browse/OSAC-8702) |
| Date        | 2026-12-17 |

## Problem Statement

Today a cloud provider can deploy OSAC and not know what TLS its moving
parts actually require. The fulfillment-service API surface and the
osac-ui proxy enforce a TLS 1.3 minimum (delivered by OSAC-4383), but
every other component sits below that line: the operators' webhook and
metrics servers, the operator's clients to fulfillment, the CSI
driver's clients, the Kafka clients, and the bare-metal clients to BMC
and Netbox all allow TLS 1.2 or fall back to library defaults. The
bundled infrastructure services the installer deploys — Keycloak,
OpenBao, Postgres, Kafka — run on their platform defaults (TLS 1.2),
and nothing in CI checks any of it: a regression that silently lowers
a TLS floor would ship unnoticed. For deployments that point OSAC at
customer-managed Keycloak, OpenBao, Postgres, or Kafka instances, the
TLS versions our clients require exist only as undocumented behavior
in code.

This affects every OSAC service — VMaaS, CaaS, BMaaS and MaaS all ride
the same API surface, the same bundled infrastructure and the same
internal clients, and the Enclave deployment experience inherits the
installer's settings. The user workflows in scope: tenant login,
consuming any service through the API or supported CLI, provisioning
bare metal against fielded hardware, and deploying OSAC against
customer-managed infrastructure services.

If this is not addressed, OSAC carries a split security posture that is
invisible to the people accountable for it, and the platform cannot
answer a basic compliance question: "what TLS do your endpoints and
clients require, and where are the exceptions?"

## In Scope

- A single stated TLS floor for every OSAC-owned endpoint and client
  across the monorepo components, readable from the published
  documentation by a person with no source-code access: the floor, and
  every exception with its reason, its actual minimum and its owner.
  Nothing sits below the floor silently.
- OSAC enforces its own fixed floor rather than honoring the OpenShift
  cluster TLS security profile. OCP's Intermediate profile permits
  TLS 1.2, below the line fulfillment-service already enforces, so
  inheriting the cluster profile could silently lower the floor;
  deployments pinned to a stricter profile are unaffected, and
  deployments that cannot offer TLS 1.3 everywhere express it through
  the exception policy. The decision and its consequences are recorded
  in the deployment documentation, not left implicit in code.
- The bundled Keycloak, OpenBao, Postgres and Kafka deployed by the
  installer reject TLS below the floor in a fresh install, while
  tenant login and the platform's own client traffic keep working.
- Deployment documentation states the minimum TLS a customer-managed
  Keycloak, OpenBao, Postgres or Kafka instance must offer, so
  compatibility can be checked before the handshake fails in
  production.
- A CI scan of a test installation that fails the build when an OSAC
  endpoint or client falls below the floor and is not on the published
  exception list, and whose pass/fail result is visible on the
  pipeline run.
- Provisioning against a BMC appliance that cannot negotiate the floor
  but meets the exception's TLS 1.2 minimum keeps working through the
  documented exception; a BMC below that minimum fails provisioning
  with an actionable message naming the firmware upgrade path.

These travel as one increment because each part makes the others
meaningful: the scan is what makes the floor enforceable in CI rather
than a document nobody checks, and the bundled and customer-managed
settings are the same floor applied to the two deployment modes. The
enforcement mechanics — which component enforces each TLS hop, the
scanner's design, and the per-client evidence matrix — belong to the
design EP and its test plan, not here.

## Out of Scope

- Storage TLS certificate validation and its dev opt-out
  ([OSAC-8236](https://redhat.atlassian.net/browse/OSAC-8236), in
  progress) — only the protocol-version floor of storage endpoints
  belongs here.
- Rate limiting, request-size caps, and hardening headers — deferred
  with the security-gap batch tracked under the rate-limit work.
- CORS support on the gateway path (an OpenShift 4.22 Gateway API
  limitation; documented separately in the driver docs, OSAC-7868).
- Any change to the TLS requirements of services OSAC does not deploy
  or own (a customer's Keycloak, their BMC firmware, their Netbox):
  we document what OSAC requires of them; we do not manage them.

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want a published statement of the
  minimum TLS version every OSAC endpoint and client enforces, with the
  enumerated exceptions, so that I can answer compliance questions
  about the platform without reading source code.
- As a Cloud Infrastructure Admin, I want the CI pipeline to scan the
  deployed platform for TLS compliance and keep the scan results, so
  that I have evidence the floor holds on the version I am deploying,
  and I am told when it does not.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want every communication path the
  platform serves, internal and external alike, to keep working and
  stay secure when the floor is raised, so that the hardening is
  invisible to tenants whose tools negotiate TLS 1.3 (every current
  browser and the supported osac CLI do); integrations limited to
  TLS 1.2 must be upgraded before the adoption, as the Tenant Admin
  story states.
- As a Cloud Provider Admin, I want my tenants' own communication with
  the platform, from their tools to the services they consume, held to
  the same stated floor, so that I can answer their security questions
  with one number.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin deploying OSAC against
  customer-managed Keycloak, OpenBao, Postgres, or Kafka, I want the
  TLS requirement those instances must meet stated in the deployment
  documentation, so that I can check compatibility before the
  handshake fails in production.
- As a Cloud Infrastructure Admin provisioning bare metal, I want the
  BMC and Netbox clients' TLS behavior to be an enumerated exception
  (or a configurable minimum) rather than an accidental default, so
  that provisioning against older hardware keeps working and I know
  exactly what that cost is in security terms.

### Tenant Admin

- As a Tenant Admin, I want the platform's TLS floor published, so
  that I can tell which of my integrations and tools keep working and
  which need upgrading before I adopt a new OSAC release.

### Tenant User

- As a Tenant User with modern tooling (current osac CLI, current
  browsers, current HTTP libraries), I want the platform-wide floor to
  be TLS 1.3 so that my existing integrations keep working unchanged
  — fulfillment-service already rejects TLS 1.2 today; this extends
  one consistent posture rather than introducing a new restriction on
  me.

## Assumptions

- Every current browser and the supported osac CLI negotiate TLS 1.3 —
  the Keycloak floor change is invisible to users.
- The supported AAP versions offer TLS 1.3 on their API endpoint; if
  verification finds an in-support AAP that does not, the AAP client
  becomes an enumerated exception rather than a blocker.
- Real-world BMC firmware and Netbox appliances in the field include
  TLS 1.2-only implementations; the exception policy exists for them.

## Dependencies

- **OSAC-4383 (transport & API security hardening, closed):** delivered
  the shared TLS 1.3 package and the fulfillment-service floor this
  feature generalizes. No ordering constraint.
- **OSAC-8236 (storage TLS certificate validation, in progress):**
  owns certificate *validation* for storage; this feature must not
  duplicate or preempt it — coordinate the storage endpoint floor.
- **OSAC-7920 (external Keycloak install, in review):** makes
  customer-managed Keycloak a first-class deployment mode; the
  documented external-instance TLS requirement must land with or after
  it.
