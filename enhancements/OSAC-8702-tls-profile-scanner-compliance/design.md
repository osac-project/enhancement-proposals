---
title: tls-profile-scanner-compliance
authors:
  - obochan-rh
creation-date: 2026-12-24
last-updated: 2026-12-27
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8702
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-5343-cross-cluster-authentication-and-tls-trust-for-tenant-cluster-workloads"
---

# TLS profile and scanner compliance

OSAC enforces one TLS floor — TLS 1.3 — on every OSAC-owned server
endpoint and outbound client. Three mechanisms deliver it: a shared Go
TLS package, installer chart settings for the bundled services, and an
enumerated exception policy. A CI scanner proves the floor holds,
failing on any below-floor target missing from the exception list. See
the [PRD](prd.md).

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

The diagram shows where TLS terminates on each ingress path and how
server probes and outbound-client tests feed one CI evidence artifact,
evaluated against `tls-policy.yaml` by target ID: below-floor without
an exception entry, unreachable, or inconclusive — each fails the run.

### Definitions

- **Floor:** minimum TLS 1.3 for every OSAC-owned endpoint and client
  unless excepted.
- **Exception entry:** a record in `tls-policy.yaml` naming an endpoint or
  client, its actual minimum, its reason, and its owner.
- **TLS policy file:** `docs/security/tls-policy.yaml` — the machine-readable
  floor + exception source, rendered into the published `tls-compliance.md`.

### Guard Rails

1. The floor is fixed at TLS 1.3. The OpenShift `tlsSecurityProfile`
   governs only the OpenShift-owned hops (router edge/reencrypt Routes,
   control plane, kubelet) and never lowers OSAC's floor. Today's
   Gateway API HTTPRoutes use `tls.mode: Passthrough`; the backend's
   floor applies there. Each hop is verified against its actual TLS
   terminator.
2. Every `tls.Config` in OSAC-owned code gets its `MinVersion` from the
   shared package — no literals, no defaults (Go defaults to TLS 1.2).
3. A below-floor endpoint or client without a matching exception entry
   fails CI; missing or inconclusive required evidence fails the gate.
4. Exception entries carry minimum, reason, and owner, each approved on
   its own evidence. A runtime exception is bound to one approved
   target ID; an unregistered target is a hard failure. It changes the
   minimum only for that target and is never a fallback after a failed
   connection. CI drift-checks the runtime setting, the policy file,
   and the published table; a mismatch fails the gate.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `osac-installer` Helm values (`keycloak.extraEnv`, `bundledPostgres`, OpenBao listener HCL, `kafka.config`) | added TLS-floor settings for bundled services | installer admin |
| `pkg/tlsconfig` Go module (IC-4) | new: `MinTLSVersion`, `NewServerTLSConfig`, `NewClientTLSConfig`, `RegisterException`, `NewExceptionTLSConfig` | internal code surface, owned by wg-infra |
| `tls-policy.yaml` + generated `tls-compliance.md` (IC-2) | new: reviewed exception list / published compliance statement consumed by the drift check | changed by PR review |
| TLS-scan CI job + `tools/tls-scan/required_evidence.json` (IC-3) | new: per-target scan, drift check, retained evidence gate (proposed; created with the implementation) | workflow identity: `create jobs.batch` + read-only wait/collect in the OSAC namespace |

No proto, REST, CRD, or CLI changes: extending fulfillment-service's
existing TLS 1.2 rejection changes no request or response shape.

## Observability

No new metrics or events — the evidence artifact is the compliance signal:
a workflow artifact on the full-install run, retained per the runner's
artifact policy, owned by the OSAC CI owner. Each result identifies the
deployed build, policy revision, and endpoint or client path; failed-run
results are kept (protocol mismatch and unreachable distinct kinds).

## Security

The design *is* a security control; the existing auth model applies
unchanged. CI uses two identities. The workflow identity creates the
scan Job — `create` on `jobs.batch` plus read-only wait/collect; nothing
more. The scanner's ServiceAccount needs no RBAC: it reaches only its
target list, reads no secrets, writes no cluster state. The scanner is
an unmodified third-party container (AGPL, separate process); exception
entries are public data and never contain credentials.

## Scale

N/A: bounded, one-shot scan over a fixed target list per CI run.

## Upgrade and Compatibility

N/A: OSAC does not support in-place upgrades; the floor covers fresh
installs only (upgrade enforcement deferred until upgrade support lands).

## Actor flows

The PRD's personas drive the requirement set; the flows the
implementation touches: **installer admin** — bundled chart floors and
the documented customer-managed instance prerequisites (Deployment
below); **Cloud Infrastructure Admin** — exception review as a
`tls-policy.yaml` PR carrying reason, minimum, owner, and evidence;
**tenant users** — no flow changes (TLS 1.3-capable tooling is
unaffected; NFR-1 asserts this).

## Deployment

- `osac-infra` chart, fresh installs serve TLS 1.3 only — Keycloak
  `KC_HTTPS_PROTOCOLS`, PostgreSQL `ssl_min_protocol_version`, OpenBao
  `tls_min_version`, Strimzi `ssl.protocol`/`ssl.enabled.protocols`;
  exact values asserted by the offline render check
  (`scripts/test-tls-floor-render.py`), per TC-FR4-01.
- Customer-managed Keycloak/OpenBao/Postgres/Kafka: the floor is a
  documented deployment-guide prerequisite — instances must offer TLS 1.3
  (customer-hardware exceptions are out of scope).

## Implementation

- **Delivery order:** `pkg/tlsconfig` (9582) → component migrations
  (9583–9585) → chart floors + render check (9588) → policy file,
  drift check, published table (9587/9590) → scan job + evidence gate
  (9594) → frontend hops (9595). (Jira OSAC- prefix implied.)
- **New:** `proto`-style sibling Go module `pkg/tlsconfig`
  (`github.com/osac-project/osac/pkg`) in the monorepo `go.work`,
  consumed via workspace sibling replace entries. It holds the moved
  `MinTLSVersion`/`NewServerTLSConfig`/`NewClientTLSConfig` plus
  `RegisterException` and `NewExceptionTLSConfig(targetID)`: the minimum
  comes from the registered entry and an unregistered target panics, so
  drift surfaces in tests. Binding: the owning component calls
  `RegisterException(targetID, minimum, reason, owner)` from package
  init (the BMC client first) and dials via
  `NewExceptionTLSConfig(targetID)`; the drift check compares runtime
  registrations, `tls-policy.yaml`, and the published table — a
  one-sided entry fails the gate. `tls-policy.yaml`; `tls-compliance.md`; the
  CI TLS-scan job (OSAC CI owner) with per-target evaluation and drift
  checks.
- **Changed:** every component replaces hand-rolled `tls.Config` with the
  shared package — the site list is the testplan's TC-FR4-03 matrix
  (fulfillment stragglers, operator clients and servers, CSI,
  metering/notifications, bare-metal
  `nico`/`secretapi`/`installation_setting`).
- **Storage endpoints (protocol floor only; cert validation stays with
  OSAC-8236):** the TLS-terminating surfaces are the csi-backends VAST
  NFS HAProxy (`:8443`, `ssl-min-ver TLSv1.3` pinned in the chart) and
  the `csi-grpc-tls` Service. The scan probes both. The node-side
  vendor path is plaintext gRPC over unix sockets (no TLS to floor).
  The operator's `vast/nfs` routes ride the floored client configs. The ai-grid BFF is vendored
  third-party code, is not edited, and sits **outside the OSAC-owned
  floor**: its TLS termination belongs to its vendoring AI Grid
  deployment and is documented as a deployment-guide prerequisite, not
  carried as an OSAC exception entry. The BMC client
  keeps a TLS 1.2 exception (failure surface in the table below); the
  NetBox client moves to the floor — TLS 1.3, no exception: an
  exception requires a release-supported deployment whose configured
  NetBox HTTPS endpoint cannot offer TLS 1.3, evidenced from the
  endpoint's actual TLS terminator (an application-version requirement
  is not a TLS 1.2 commitment). The
  `osac-tls-floor` pre-commit hook is the explicit-literal regression
  guard — gosec G402's floor is hard-coded to TLS 1.2 and cannot be
  raised — with a same-line nolint escape for registered exception
  sites. TLS 1.2-minimum fixtures stay (they still negotiate 1.3);
  adversarial peers assert a TLS 1.3 success and a version rejection
  via the real client path.
- **Evidence matrix:** the testplan maps each endpoint/client path to
  its flavor, proving test, and CI job; results tagged with build and
  policy revision; missing evidence fails the gate.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| BMC offers only TLS < 1.2 | Provisioning fails with a named error | Upgrade BMC firmware | The BareMetalInstance Allocated condition (reason Retrying) carries the BMC, the TLS 1.2 minimum, and the firmware-upgrade path; the feedback loop projects it to the ClusterOrder condition |
| Keycloak ignores `KC_HTTPS_PROTOCOLS` (unsupported by JRE) | Scan detects TLS 1.2 acceptance | Fix image/JRE | CI failure with endpoint named in evidence |
| Scanner cannot reach a target | Scan step fails (unscanned ≠ compliant) | Fix target reachability | CI failure naming the target; evidence records it as `unreachable`, distinct from a protocol mismatch |
| Runtime exception drifts from the policy file or published table | Drift check fails the gate | Align or drop the exception | CI failure naming the target and the mismatched surfaces |

### Gotchas

- The AAP client moves to the floor on the PRD's assumption that
  supported AAP negotiates TLS 1.3; failures enter exception review
  (qualification tracked at OSAC-9592). Strimzi forbids `ssl.*` in broker config *except* the
  TLS-version keys — documented, not obvious.

## Validation Strategy

Unit: shared package and adversarial TLS 1.2-only peers per client.
Integration: webhook/metrics floors, chart configs via `helm template`.
E2E/CI: the scan job against a full install — details in
[testplan.md](testplan.md).

**Frontend evidence ownership (decided):** OSAC CI owns the frontend
TLS evidence gate for every in-scope entry point (OpenShift enforcement
alone leaves them unverified). Edge/reencrypt Routes are probed at the
Route hostname (router→backend TLS recorded separately);
passthrough/Gateway API entries verify the component that actually
terminates TLS at the real entry hostname — never assuming the
router's profile. Producer confirmation is tracked at OSAC-9595; until
it lands, frontend coverage is missing, not out of scope.

## Alternatives

- **Do nothing.** Rejected: a silent TLS-floor regression would ship
  unnoticed, and compliance questions go unanswered.
- **testssl.sh as the scanner.** Rejected: exit codes signal run
  completion, not compliance — OSAC would own the gating logic.
- **Per-component TLS configs, no shared package.** Rejected: ~40 sites
  to keep in sync, no single choke point. Rejected with it: relying on
  the OpenShift cluster TLS profile (governs only ingress, control
  plane and kubelet — never OSAC workloads) and exceptions as Helm
  values (the list is a published compliance statement consumed by CI,
  best kept in a reviewable repo file).

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Frontend Route/Gateway CI-producer confirmation per entry point in the flavor matrix | [OSAC-9595](https://redhat.atlassian.net/browse/OSAC-9595) | OSAC CI owns the shared frontend evidence gate (decided above); the per-Route/Gateway producing job is confirmed there. Until it lands, frontend coverage is missing, not out of scope, and QG-02 cannot pass. |
| AAP 0.7 support matrix (bundled vs. external, patch boundaries) and QG-01 qualification evidence | [OSAC-9592](https://redhat.atlassian.net/browse/OSAC-9592) | The approved matrix is maintained by osac-aap; the bundled pin and OSAC-5663 do not establish it. QG-01 stays open until every required configuration has retained evidence of the OSAC client negotiating TLS 1.3 at its configured endpoint, launching a job, and polling it to success; a confirmed incompatibility triggers separate exception review. |

PRD exclusions, **no work deferred here**: upgrade enforcement (no
in-place upgrades exist), customer-managed exceptions (OSAC documents
requirements, does not manage instances), ai-grid BFF (outside the
OSAC-owned floor per the scope decision).

## Open questions

None.
