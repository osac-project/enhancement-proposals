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
metrics servers, the operator's clients to fulfillment, the CSI driver's
clients, the Kafka clients, and the bare-metal clients to BMC and Netbox
all allow TLS 1.2 or fall back to library defaults. The bundled
infrastructure services the installer deploys — Keycloak, OpenBao,
Postgres, Kafka — run on their platform defaults (TLS 1.2), and nothing
in CI checks any of it: a regression that silently lowers a TLS floor
would ship unnoticed. For deployments that point OSAC at customer-managed
Keycloak, OpenBao, Postgres, or Kafka instances, the TLS versions our
clients require exist only as undocumented behavior in code.

If this is not addressed, OSAC carries a split security posture that is
invisible to the people accountable for it, and the platform cannot
answer a basic compliance question: "what TLS do your endpoints and
clients require, and where are the exceptions?"

## In Scope

- A single stated TLS floor for every OSAC-owned endpoint and client
  across the monorepo components, replacing the current split posture.
- A documented exception policy: any endpoint or client that must stay
  below the floor (hardware-facing clients are the expected cases) is
  enumerated with its reason, its actual minimum, and its owner —
  nothing silently below the floor.
- The bundled infrastructure services (Keycloak, OpenBao, Postgres,
  Kafka) deployed by the installer at the stated floor instead of
  platform defaults.
- Explicit, documented compatibility requirements for deployments that
  point OSAC at customer-managed instances of those services, replacing
  the implicit requirements that exist in code today.
- A TLS scanner step in CI that runs against a test installation,
  fails the build when an OSAC endpoint or client falls below the floor
  and is not on the documented exception list, and retains its results
  as evidence (a scan report archived as a CI artifact attached to the
  pipeline run). The scanner consumes the same published exception
  list the policy documents, so the scan and the docs cannot drift
  apart.
- A recorded decision on whether OSAC honors the OpenShift cluster TLS
  security profile or enforces its own fixed floor, with the reasoning
  and its consequences written down.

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
  exactly what that costs in security terms.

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

## Decisions

- **BMC provisioning outcome below the floor.** Provisioning continues
  through the documented exception, not a hard failure: the bare-metal
  BMC client is enumerated with TLS 1.2 as its actual minimum, and a BMC
  that can negotiate that keeps provisioning (the story's requirement —
  older hardware stays provisionable). A BMC below TLS 1.2 fails
  provisioning with an actionable message that names the firmware
  upgrade path. Reasoning: breaking provisioning on fielded hardware
  would make the floor a deployment blocker, while a bounded exception
  keeps the security cost explicit and reviewed.
- **Fixed floor vs OpenShift cluster profile.** OSAC enforces its own
  fixed floor (TLS 1.3) rather than honoring the cluster TLS security
  profile. Reasoning: OCP's own Intermediate profile permits TLS 1.2,
  which is below the line fulfillment-service already enforces, so
  inheriting the cluster profile could silently lower our floor; a
  fixed floor is also what makes the CI scanner's pass/fail rule
  stable across clusters. Consequence: deployments on clusters
  pinned to a stricter profile are unaffected, and deployments that
  cannot offer TLS 1.3 everywhere must use the exception policy
  rather than the cluster profile to express it.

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

## Acceptance Criteria

- A person with no source-code access can state OSAC's TLS floor and
  every exception to it from the published documentation alone.
- The fixed-floor-vs-cluster-profile decision is recorded in the
  deployment documentation with its reasoning and consequences, not
  left implicit in code.
- A CI run against a test installation scans the platform's TLS
  endpoints and clients; the scan report is archived as a CI artifact
  attached to the pipeline run (retained per the pipeline's artifact
  retention policy), a below-floor endpoint or client *absent from
  the exception list* fails the build, and a listed exception passes
  with its entry recorded in the scan report.
- OSAC's *clients* are held to the floor too, and not only by
  assertion: an endpoint scan does not prove client behavior, so each
  OSAC client (operators' webhook and metrics clients, fulfillment
  clients, the CSI driver's and Kafka clients, the bare-metal BMC and
  Netbox clients) is shown — via its own tests or recorded scan
  evidence — to reject a below-floor peer, or is an enumerated
  exception. A client with no evidence and no exception entry fails
  the review, exactly as an endpoint would.
- For every TLS hop in the platform, the component that *enforces* the
  floor is named with evidence: the Gateway listeners' TLS
  configuration on the ingress path, the Gateway-to-backend TLS
  policy for the connection behind the Gateway, and each service's own
  listener config where OSAC terminates TLS directly. Each hop either
  has scan evidence at the floor or an explicit exception entry — no
  hop is covered by silence.
- The bundled Keycloak, OpenBao, Postgres, and Kafka in a fresh install
  reject TLS below the floor; tenant login and the platform's own
  client traffic continue to work.
- Deployment documentation states the minimum TLS a customer-managed
  Keycloak, OpenBao, Postgres, or Kafka instance must offer.
- Provisioning against a BMC appliance that cannot negotiate the floor
  but meets the exception's TLS 1.2 minimum continues to work through
  the documented exception; a BMC below that minimum fails provisioning
  with an actionable message naming the firmware upgrade path.
