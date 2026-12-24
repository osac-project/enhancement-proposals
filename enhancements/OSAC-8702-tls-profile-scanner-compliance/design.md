---
title: tls-profile-scanner-compliance
authors:
  - obochan-rh
creation-date: 2026-12-24
last-updated: 2026-12-24
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8702
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-5343-cross-cluster-authentication-and-tls-trust-for-tenant-cluster-workloads"
---

# TLS profile and scanner compliance

OSAC enforces one TLS floor — TLS 1.3 — on every OSAC-owned server endpoint
and outbound client via a shared Go package, installer chart settings for
the bundled services, an enumerated exception policy, and a CI scanner
that fails the run on any below-floor target missing from the exception
list. See the [PRD](prd.md).

## High-Level Design

```mermaid
flowchart LR
  subgraph frontend [Frontend hops — profile-governed or passthrough]
    R[OpenShift Router<br/>edge / reencrypt] --> B
    G[CIO Gateway / Gateway API<br/>tls.mode: Passthrough] --> B
  end
  subgraph backends [Backend hop — OSAC floor]
    B[OSAC services + bundled infra]
  end
  S[SSLyze scan Job<br/>in-cluster server probes] --> E
  C[outbound-client tests<br/>adversarial TLS 1.2 peers] --> E
  E[CI evidence artifact<br/>build + policy revision tagged]
  P[tls-policy.yaml<br/>floor + exceptions] -.evaluates.-> E
```

The diagram shows where TLS terminates on each ingress path (router for
edge/reencrypt — cluster-profile governed; backends for Gateway API
passthrough — OSAC's floor) and how server probes and outbound-client
tests feed one CI evidence artifact, evaluated against `tls-policy.yaml`
by target ID: a below-floor target without an exception entry, an
unreachable target, or an inconclusive result fails the run. [Research:
Existing Solutions and Tools]

### Definitions

- **Floor:** minimum TLS 1.3 for every OSAC-owned endpoint and client
  unless excepted. [PRD: In Scope]
- **Exception entry:** a record in `tls-policy.yaml` naming an endpoint or
  client, its actual minimum, its reason, and its owner.
- **TLS policy file:** `docs/security/tls-policy.yaml` — the machine-readable
  floor + exception source, rendered into the published `tls-compliance.md`.

### Guard Rails

1. The floor is fixed at TLS 1.3; the OpenShift `tlsSecurityProfile` never
   governs OSAC workloads and cannot lower it — it governs only the
   OpenShift-owned frontend hops (router edge/reencrypt Routes, control
   plane, kubelet). Gateway API frontends are moving off the interim Envoy
   implementation; today's HTTPRoutes use `tls.mode: Passthrough`, so the
   backend's floor is the effective minimum there. Each hop is verified
   against its actual TLS terminator. [Research: Standards and
   Specifications] [Codebase: osac-installer/charts/osac-infra/templates/envoy-gateway-resources.yaml]
2. Every `tls.Config` in OSAC-owned code gets its `MinVersion` from the
   shared package — no literals, no defaults (Go's default minimum is
   TLS 1.2). [Research: Standards and Specifications]
3. A below-floor endpoint or client without a matching exception entry
   fails CI; missing or inconclusive required evidence fails the gate.
4. Exception entries carry minimum, reason, and owner, each approved on
   its own evidence. A runtime exception is bound to one approved target
   ID (`NewExceptionTLSConfig(targetID, min)`), changes the minimum only
   for that target, and is never a fallback after a failed connection.
   CI drift-checks the runtime setting, policy file, and published table
   against each other; a mismatch fails the gate.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `osac-installer` Helm values (`keycloak.extraEnv`, `bundledPostgres`, OpenBao listener HCL, `kafka.config`) | added TLS-floor settings for bundled services | installer admin |

No proto, REST, CRD, or CLI surface changes: fulfillment-service already
rejects TLS 1.2; extending that posture changes no request or response
shape.

## Observability

No new metrics or events — the evidence artifact is the compliance signal:
a workflow artifact on the full-install run, retained per the runner's
artifact policy, owned by the OSAC CI owner. Each result identifies the
deployed build, policy revision, and endpoint or client path. Failed-run
results are kept; protocol mismatch and unreachable are distinct kinds.

## Security

The design *is* a security control; the existing auth model applies
unchanged. CI uses two identities: the workflow identity creates the scan
Job (`create pods` in the OSAC namespace — just the scanner's delivery
mechanism); the scanner's ServiceAccount needs no RBAC — it reaches only
its target list, reads no secrets, writes no cluster state. The scanner
is an unmodified third-party container (AGPL, separate process).
Exception entries are public data and must never contain credentials.

## Scale

N/A: bounded, one-shot scan over a fixed target list per CI run.

## Upgrade and Compatibility

N/A: OSAC does not support in-place upgrades; the floor applies to fresh
installs. In-place upgrade enforcement is deferred until upgrade support
lands. [PRD: Out of Scope]

## Deployment

- `osac-infra` chart: TLS-floor settings for Keycloak, Postgres, OpenBao,
  and Kafka (exact keys in [Research: Integration Constraints]); TLS scan
  step in `e2e-vmaas-full-install.yml`.
- Customer-managed Keycloak/OpenBao/Postgres/Kafka: the floor is a
  documented deployment-guide prerequisite — instances must offer TLS 1.3
  (customer-hardware exceptions are out of scope). [PRD: Cloud Infrastructure
  Admin story]

## Implementation

- **New:** `proto`-style sibling Go module `pkg/tlsconfig`
  (`github.com/osac-project/osac/pkg`) with the moved
  `MinTLSVersion`/`NewServerTLSConfig`/`NewClientTLSConfig` plus
  `NewExceptionTLSConfig(targetID, min)` bound to an approved entry;
  `tls-policy.yaml`; `tls-compliance.md`; the CI TLS-scan job with
  per-target policy evaluation and drift checks.
- **Changed:** every component replaces hand-rolled `tls.Config` with the
  shared package — the site list is the testplan's TC-FR4-03 matrix
  (fulfillment stragglers, operator clients and servers, CSI,
  metering/notifications, osac-ui ai-grid BFF, bare-metal
  `nico`/`secretapi`/`installation_setting`). The BMC client keeps a TLS
  1.2 exception (failure surface in the table below); the NetBox client
  moves to the floor (see Open questions). gosec G402 (floor TLS 1.3,
  per-component golangci config) is a regression backstop, not compliance
  proof. TLS 1.2-pinned fixtures (`cspfixture`, caas networking fixture,
  IT login helpers) become adversarial TLS 1.2-only peers asserting a
  successful TLS 1.3 connection and a version rejection through the real
  client path.
- **Evidence matrix:** the testplan maps every endpoint and client path to
  its deployment flavor (VMaaS, CaaS, BMaaS, MaaS, Enclave), its proving
  test, and its evidence-producing CI job; results are tagged with the
  deployed build and policy revision, and missing or inconclusive
  evidence fails the gate.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| BMC offers only TLS < 1.2 | Provisioning fails with a named error | Upgrade BMC firmware | BareMetalHost status and wrapping ClusterOrder condition name the BMC, the TLS 1.2 minimum, and the firmware upgrade path |
| Keycloak ignores `KC_HTTPS_PROTOCOLS` (unsupported by JRE) | Scan detects TLS 1.2 acceptance | Fix image/JRE | CI failure with endpoint named in evidence |
| Scanner cannot reach a target | Scan step fails (unscanned ≠ compliant) | Fix target reachability | CI failure naming the target; evidence records it as `unreachable`, distinct from a protocol mismatch |
| Runtime exception drifts from `tls-policy.yaml` or the published table | Drift check fails the gate | Align the three or drop the exception | CI failure naming the target and the mismatched surfaces |

### Gotchas

- gosec G402 does not flag an *absent* `MinVersion` — the shared-package
  convention is the control; G402 catches only explicit regressions.
- The AAP client moves to the floor assuming supported AAP negotiates
  TLS 1.3 [PRD: Assumptions]; failures enter exception review (see Open
  questions). Strimzi forbids `ssl.*` in broker config *except* the
  TLS-version keys — documented, not obvious.

## Validation Strategy

By tier (details in [testplan.md](testplan.md)): unit — shared package and
adversarial TLS 1.2-only peers per client; integration — webhook/metrics
floors and chart configs rendered by `helm template`; e2e/CI — the scan
job against a full install with retained evidence.

## Alternatives

- **testssl.sh as the scanner.** Rejected: exit codes signal run
  completion, not compliance — OSAC would own the gating logic.
- **Per-component TLS configs, no shared package.** Rejected: ~40 sites to
  sync and no single choke point.
- **Relying on the OpenShift cluster TLS profile.** Rejected: the profile
  governs only ingress, control plane, and kubelet — never OSAC workloads.
- **Exceptions as Helm values.** Rejected: the exception list is a
  published compliance statement consumed by CI; a repo file keeps
  evidence and policy in one reviewable place.

## Tech debt management

None.

## Open questions

1. **Ingress profile ownership.** Proposed: OSAC CI retains frontend TLS
   evidence per in-scope entry point on supported fresh installs (PRD
   sign-in and API/CLI access ride these paths; OpenShift enforcement
   alone leaves them unverified). Edge/reencrypt Routes: probe the Route
   hostname, record the router's effective profile; reencrypt
   router→backend TLS recorded separately (inventory: UI edge, Keycloak
   reencrypt). Passthrough/Gateway API: verify at the real entry
   hostname the component that actually terminates TLS (bundled Envoy
   or the CIO Gateway) — never assume the router's
   profile. Close when osac-operator confirms a CI owner and job per
   Route/Gateway path in the flavor matrix (proposed: one OSAC CI owner
   for the shared gate; Route and Gateway maintainers confirm their
   settings); until then frontend coverage is missing, not out of scope.
   *Owner: osac-operator team.* *Impact: scan scope, CI matrix, FR-2.*
2. **NetBox exception.** Default: TLS 1.3, no exception; the BMC
   exception does not cover NetBox. An exception requires a
   release-supported deployment whose configured NetBox HTTPS endpoint
   cannot offer TLS 1.3, evidenced from the endpoint's actual TLS
   terminator — the application-version requirement is not a TLS 1.2
   commitment. Close with an explicit no-exception decision or a separate
   evidence-backed exception review. *Owner: bare-metal team.* *Impact:
   NetBox client minimum and exception list (FR-7).*
3. **AAP support scope.** Requires a maintained, approved OSAC 0.7
   support matrix distinguishing bundled and external AAP and stating
   patch boundaries — the bundled pin and OSAC-5663 do not establish it;
   closes when maintainers link the approved scope. QG-01 stays open
   until every required configuration has retained evidence of the OSAC
   client negotiating TLS 1.3 at its configured endpoint, launching a
   job, and polling it to success. A confirmed incompatibility triggers
   separate exception review; missing evidence is neither a pass nor
   grounds for an exception. *Owner: osac-aap team.* *Impact: QG-01,
   possible AAP exception entry.*
