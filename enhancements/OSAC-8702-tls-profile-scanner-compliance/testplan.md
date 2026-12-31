# Testplan — OSAC-8702

## Overview

- **Feature:** OSAC-8702 — TLS profile and scanner compliance
- **Total test cases:** 32 (parameterized rows counted individually; see
  the note under the Test Case Index)
- **Requirements covered:** 8 of 8
- **Interface changes covered:** 4 of 4

Interface Change identifiers (surfaced in the design's API and Access
Changes table and Deployment/Implementation sections):

- **IC-1:** `osac-installer` Helm values — TLS-floor settings for the
  bundled services (API and Access Changes).
- **IC-2:** `docs/security/tls-policy.yaml` + `tls-compliance.md` — the
  published floor statement and exception list (Deployment/Implementation).
- **IC-3:** the TLS-scan CI job in `e2e-vmaas-full-install.yml` with
  per-target policy evaluation, drift checks, and retained evidence
  (Implementation).
- **IC-4:** the `pkg/tlsconfig` Go module — `MinTLSVersion`,
  `NewServerTLSConfig`, `NewClientTLSConfig`, `RegisterException`,
  `NewExceptionTLSConfig` — the shared floor every component consumes
  (Implementation). Mapped to TC-FR4-03 (client construction paths),
  TC-FR3-03 (pre-commit regression guard), and the exception-drift
  half of TC-FR1-03.

## Validation Index

- [Acceptance scenarios](#test-case-index)
- [Qualification gates](#qualification-gates)

### PRD crosswalk

The PRD carries no numbered FR/NFR labels, so this table fixes what each
testplan requirement label means. Every TC ID below inherits this
mapping; the 8/8 coverage claim is checked against this crosswalk.

| Label | PRD source (story / acceptance criterion) |
|-------|-------------------------------------------|
| FR-1 | In Scope "What CI must show" + Cloud Infrastructure Admin story 1 — published floor statement, every exception with reason, actual minimum and owner |
| FR-2 | In Scope "What CI must show" + Cloud Infrastructure Admin story 2 — retained, version-specific pass/fail scan evidence; below-floor without a published exception fails the run |
| FR-3 | In Scope — the documented TLS 1.3 floor is fixed; a stricter cluster profile governs, exceptions express what the cluster profile cannot |
| FR-4 | In Scope — floor across all OSAC-owned endpoints and clients on fresh installs; bundled services held to the floor |
| FR-5 | Cloud Infrastructure Admin story 3 — customer-managed Keycloak/OpenBao/Postgres/Kafka TLS requirements stated in the deployment documentation |
| FR-6 | Cloud Infrastructure Admin story 4 — BMC enumerated exception, TLS 1.2 minimum, below-minimum fails provisioning with the firmware-upgrade message |
| FR-7 | Cloud Infrastructure Admin story 5 — NetBox meets the floor or carries its own documented exception, decided separately from BMC |
| NFR-1 | Cloud Provider Admin story 1 + Tenant User story — the floor is invisible to TLS 1.3-capable tooling; TLS 1.2-only integrations must upgrade before adoption |

## Evidence Matrix

Every required endpoint and client path maps to a deployment flavor, the
test that proves it, and the CI job that produces the evidence. Paths whose
deployed code is identical across flavors reuse the same evidence.

**Canonical evidence fields** (per row, and per stable ID in
`tools/tls-scan/required_evidence.json`): *tier* — server-endpoint rows
are E2E (scan job against a full install), client-path rows are
component integration (each component's suite, one canonical tier per
row); *owner* — [DEV] owns the producing job
and test code, [QE] owns the gate's pass/fail call; *suite/location* —
the named CI workflow plus the test IDs in the Test column; *command* —
the workflow's run command from the repository root (no ad-hoc local
commands), i.e. the linked CI job invoked by its normal trigger;
*prerequisites* — a fresh install of the flavor with the scanned build
and policy revision, plus the row's real dependencies below;
*dependencies* — all real: real TLS termination at the probed hostname
for server rows, adversarial TLS 1.2-only peers over the real client
construction path for client rows (nothing faked or mocked at the TLS
layer); *status* — `verified` once the job has retained a pass and a
fail result for the build and policy revision, otherwise `blocked` with
the owning ticket.

| Path (server endpoints) | Flavor | Test | CI job |
|---|---|---|---|
| Fulfillment gRPC/REST, UI proxy, console proxy, operator webhook/metrics, trust-admission, Keycloak, OpenBao, Kafka broker | VMaaS full install (Enclave deploys the same stack) | TC-FR2-01, TC-FR4-01, TC-FR4-02 | `e2e-vmaas-full-install.yml` TLS-scan job *(proposed — created with OSAC-9594)* |
| PostgreSQL (TLS-aware probe) | VMaaS full install | TC-FR4-01 | TLS-scan job (probe step) *(proposed — OSAC-9594)* |
| TLS-terminating storage endpoints: csi-backends VAST NFS HAProxy `:8443` (`ssl-min-ver TLSv1.3` pinned in the chart), `csi-grpc-tls` Service | flavors with csi-backends deployed | TC-FR4-04 | TLS-scan job (probe step) *(proposed — OSAC-9594)*. The node-side vendor unix-socket path is plaintext and out of the probe set; storage *certificate* validation stays with OSAC-8236 |
| All OSAC backend endpoints under a weakened cluster profile (`Custom`/`VersionTLS12`) | vmaas full install | TC-FR3-01 | TLS-scan job against the backend hop *(proposed — OSAC-9594/9595)*; real cluster config change, nothing faked |
| Cluster-order and provisioning surfaces used by CaaS/BMaaS/MaaS | CaaS/BMaaS/MaaS full installs | TC-NFR1-01, TC-FR6-* | Existing full-install e2e jobs |

| Path (outbound clients) | Flavor | Test | CI job |
|---|---|---|---|
| osac-operator → fulfillment (`fulfillment_oauth`, `verified_fulfillment`, `createGrpcConn`, gateway path), AAP, Assisted ignition | all flavors | TC-FR4-03 | **Tier: component integration.** Suite: osac-operator's suite; TLS/trust paths also run the operator's Kind integration per operator guidance. Command: `make test` (`osac-operator/`), *proposed* until OSAC-9583 lands. Deps: adversarial TLS 1.2-only peers over the real construction path. Owner: [DEV] OSAC-9583. Status: proposed |
| osac-csi-driver → fulfillment (gRPC) + OAuth/Keycloak token endpoint (node-side vendor path: plaintext unix sockets, no TLS to floor) | all flavors | TC-FR4-03 | **Tier: component integration.** Suite: `osac-csi-driver/cmd/osac-csi-driver` floor tests + proposed client-path suite. Command: `go test ./cmd/...` (`osac-csi-driver/`), *proposed*. Deps: adversarial peers via `pkg/tlsconfig/tlstest`. Owner: [DEV] OSAC-9583. Status: proposed |
| osac-metering + notifications → Kafka; notifications gRPC/HTTP/webhook | all flavors | TC-FR4-03 | **Tier: component integration.** Suite: metering's component suite against the real bundled Kafka and PostgreSQL per its guide. Command: `make test` (`osac-metering/`), per osac-metering/AGENTS.md; notifications suite *proposed* with OSAC-9584. Deps: real Kafka/PostgreSQL for the Kafka paths; adversarial peer for the version boundary. Owner: [DEV] OSAC-9584. Status: proposed |
| fulfillment m360 / MCP server / kafka_tool | all flavors | TC-FR4-03 | **Tier: component integration.** Suite: fulfillment-service unit/integration suite. Command: `go test ./internal/...` (`fulfillment-service/`), *proposed*. Deps: adversarial peers; kafka_tool also against the real bundled Kafka. Owner: [DEV] OSAC-9584. Status: proposed |
| bare-metal `nico` / `secretapi` / `installation_setting` | all flavors | TC-FR4-03 | **Tier: component integration (contract boundary at the TLS layer).** Suite: bare-metal-fulfillment-operator suite. Command: `go test ./...` (`bare-metal-fulfillment-operator/`), *proposed*. Deps: BMC/NetBox test doubles with real TLS terminators. Owner: [DEV] OSAC-9585. Status: proposed |
| BMC client, NetBox client | BMaaS full install / component suites | TC-FR6-01 (E2E), TC-FR6-02 (contract: client test double with a real TLS terminator), TC-FR6-03 (E2E: below-floor BMC double deployed in the bmaas flavor, real projection chain), TC-FR7-* (component integration: NetBox double with a real TLS terminator) | `e2e-bmaas-full-install.yml` for TC-FR6-01/03 (proposed extension with the BMC-failure fixture); TC-FR6-02 and TC-FR7-* in the BMF component suite (`go test ./...`). Owner: [DEV] OSAC-9586 (BMC) / OSAC-9585 (NetBox); [QE] gate on the bmaas run. Status: proposed |
| Frontend: Route edge/reencrypt hops (UI edge, Keycloak reencrypt when configured) | per flavor | TC-FR3-02 | **Blocked** — OSAC CI owns the gate (design, Validation Strategy); the per-path producing job is confirmed under [OSAC-9595](https://redhat.atlassian.net/browse/OSAC-9595). Tier: E2E. Owner: [QE] gate / [DEV] OSAC CI job. Prereq: fresh install in the flavor. Real TLS termination at the probed hostname. |
| Frontend: Gateway API entry (actual terminator: bundled Envoy or the CIO Gateway) | per flavor | TC-FR3-02 | **Blocked** — same owner and confirmation path under OSAC-9595. Tier: E2E. Owner: [QE] gate / [DEV] OSAC CI job. Real terminator probed at the entry hostname, never the router's profile assumed. |
| ai-grid BFF clients (vendored third-party, `ai-grid-cloud/ai-grid-provider-console`) | — | — | **Out of scope (decided)** — vendored third-party code outside the OSAC-owned floor; its TLS termination belongs to the vendoring AI Grid deployment and is documented as a deployment-guide prerequisite. No OSAC exception entry, no OSAC-owned test; the cell stays visible so the boundary is explicit |

The gate (QG-02) fails when a required matrix cell has no retained result
for the deployed build and policy revision, or the result is inconclusive.
Every required server endpoint and actual client construction path has a
**stable ID** (matching `tools/tls-scan/required_evidence.json`), an
**expected outcome** (TLS 1.3 accepted, below-floor rejected), and a
**producing CI job** named in the matrix. Evidence is reused across
flavors only where the deployed TLS settings and termination path are
equivalent — not merely the compiled binary.

Server-endpoint evidence comes from the scan job's JSON artifact;
client-path evidence comes from the component jobs' Go test JSON reports,
uploaded as workflow artifacts and tagged with the same build and
policy-revision identifiers. A browser/CLI smoke test or a provisioning
success is **not** evidence that a server endpoint rejects below-floor
TLS — the TLS probe is the required result for every server cell.

## Test Case Index

Parameterized cases list their row count; each row counts as one test case
toward the total and the priority/automation counts.

| ID | Scenario | IC | Priority | Tier | Owner |
|----|----------|----|----------|------|-------|
| TC-FR1-01 | Policy file schema: floor + complete exception entries | IC-2 | high | unit | [DEV] shared-tlsconfig story (OSAC-9582) |
| TC-FR1-02 | Published compliance table renders from policy file | IC-2 | medium | unit | [DEV] rendered-table story (OSAC-9590) |
| TC-FR1-03 | Exception drift between runtime registration, policy file, and published table fails the gate | IC-3 | high | contract (fixture evidence, no deployment) | [DEV] policy/drift story (OSAC-9587) |
| TC-FR2-01 | Scan passes on compliant full install; JSON evidence retained | IC-3 | critical | E2E | [QE] gate; producing [DEV] scan job (OSAC-9594) |
| TC-FR2-02 | Unlisted below-floor endpoint fails CI, named in evidence | IC-3 | critical | E2E | [QE] gate; producing [DEV] scan job (OSAC-9594) |
| TC-FR2-03 | Excepted target passes evaluation; evidence records the exception | IC-3 | high | contract (fixture evidence, no deployment) | [DEV] evaluator (OSAC-9594) |
| TC-FR2-04 | Unreachable target fails the gate with retained diagnostics | IC-3 | high | E2E (deployed scan) | [QE] gate; producing [DEV] scan job (OSAC-9594) |
| TC-FR2-05 | Deployed excepted target passes the scan and records its minimum (E2E) | IC-3 | high | E2E (deployed scan, bmaas flavor) | [QE] gate; producing [DEV] scan job (OSAC-9594/9586) |
| TC-FR3-01 | Weaker cluster profile (`Custom`/`VersionTLS12`) does not lower OSAC's floor | IC-3 | high | E2E | [QE] gate (OSAC-9595) |
| TC-FR3-02 | Stricter cluster profile (`Custom`/`VersionTLS13`) governs the hop OpenShift owns | IC-3 | high | E2E | [QE] gate; [DEV] producer under OSAC-9595 |
| TC-FR3-03 | The osac-tls-floor hook fails an explicit TLS 1.2 regression | IC-4 | medium | unit (pre-commit) | [DEV] shared-tlsconfig story (OSAC-9582) |
| TC-FR4-01 | Bundled services reject TLS 1.2 on fresh install (×4 parameterized) | IC-1 | critical | E2E | [QE] gate; [DEV] chart-floor story (OSAC-9588) |
| TC-FR4-02 | All OSAC server endpoints reject TLS 1.2 in the scan | IC-3 | high | E2E | [QE] gate; producing [DEV] scan job (OSAC-9594) |
| TC-FR4-04 | TLS-terminating storage endpoints reject TLS 1.2 (VAST NFS HAProxy `:8443`, `csi-grpc-tls` Service) | IC-3 | high | E2E (scan probe) | [QE] gate; producing [DEV] scan job (OSAC-9594); [DEV] csi-backends chart owner (OSAC-9588) |
| TC-FR4-03 | Outbound clients refuse TLS 1.2-only peers via the real construction path (×7 parameterized) | IC-4 | high | component integration (adversarial peers run in each component's suite) | [DEV] per-client migration stories (OSAC-9583/9584/9585) |
| TC-FR5-01 | Deployment docs state the customer-managed instance requirement (review) | — | medium | docs review | [DEV] docs story (OSAC-9593) |
| TC-FR5-02 | Connectivity to supported external services succeeds at TLS 1.3 | — | high | E2E | [QE] gate; [DEV] connectivity fixtures |
| TC-FR6-01 | BMC at TLS 1.2 provisions; exception entry complete | — | high | E2E (bmaas full install) | [QE] gate; [DEV] BMC exception story (OSAC-9586) |
| TC-FR6-02 | BMC below TLS 1.2 fails with actionable firmware message | — | critical | contract (client test double with a real TLS terminator) | [DEV] BMC exception story (OSAC-9586) |
| TC-FR6-03 | Below-floor BMC failure projects to BareMetalInstance and ClusterOrder conditions (E2E) | — | critical | E2E (bmaas full install) | [QE] gate; [DEV] fixture (OSAC-9586) |
| TC-FR7-01 | NetBox client connects at TLS 1.3 | — | high | component integration | [DEV] BMF migration story (OSAC-9585) |
| TC-FR7-02 | NetBox client refuses TLS 1.2-only peers | — | medium | component integration (BMF NetBox Kind suite) | [DEV] BMF migration story (OSAC-9585) |
| TC-NFR1-01 | Tenant login and CLI access unaffected by the floor | — | critical | E2E | [QE] gate (non-regression, OSAC-9589) |

## Test Cases

### FR-1: Published floor statement with owned exceptions

##### Shared Preconditions

- `docs/security/tls-policy.yaml` exists in the monorepo.

#### TC-FR1-01: Policy file schema: floor + complete exception entries

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

**Suite/location:** the evaluator suite, `check_tls_policy.py` schema validation. **Command:** `go test ./pkg/...` from the repository root as invoked by the CI job *proposed with OSAC-9587*. **Prerequisites:** the policy file and schema in the repo (no cluster). **Status:** proposed.
**Steps:** 1. Run the policy-file schema validation on `tls-policy.yaml`
**Expected:** Validation passes only when `floor: TLSv1.3` is set and every exception entry has non-empty `minimum`, `reason`, and `owner` fields

#### TC-FR1-02: Published compliance table renders from policy file

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | manual |

**Suite/location:** the rendered-table assertion in the TLS-scan job. **Command:** the job's render-assertion step *proposed with OSAC-9590*. **Prerequisites:** the generator and policy file in the repo (no cluster). **Status:** proposed. **Scored case:** the automated render assertion; the earlier manual table comparison is a review aid, not the scored case.
**Steps:** 1. Compare the table in `docs/security/tls-compliance.md` against the entries in `tls-policy.yaml`
**Expected:** Every policy entry appears in the published table with the same minimum, reason, and owner; no table row lacks a policy entry

#### TC-FR1-03: Exception drift fails the gate (contract tier — fixture evidence, no deployment)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Tier: contract.** The drift check runs over **fixture evidence
sets** in the evaluator suite — no deployed OSAC is involved. The
deployed-side drift behavior (a real runtime exception drifting from
the policy on a full install) is covered by TC-FR2-05's E2E run.

**Suite/location:** the evaluator suite (`tools/tls-scan/`, contract tier — fixture evidence, no cluster). **Command:** the evaluator job's fixture run *(proposed with OSAC-9587/9594)*. **Prerequisites:** fixture evidence sets and the policy schema in the repo. **Status:** proposed.
**Steps:** 1. Run `check_tls_policy.py` over a fixture evidence set where a registered runtime exception has no matching `tls-policy.yaml` entry → 2. Repeat with a policy entry absent from the published table → 3. Repeat with the three-way alignment broken in each direction
**Expected:** Each drift scenario fails the check; the output names the target and the mismatched surfaces (runtime registration, policy file, or published table)

### FR-2: CI scanner evidence against a deployed installation

##### Shared Preconditions

- A full-install workflow run (VMaaS flavor) has deployed OSAC with all bundled services.
- The TLS-scan job runs the pinned SSLyze version and a PostgreSQL-aware probe; CI evaluates per-target JSON results against the checked-in `tls-policy.yaml` by target ID.

#### TC-FR2-01: Scan passes on compliant full install; JSON evidence retained

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

**Steps:** 1. Full-install run completes → 2. TLS-scan job executes against all in-scope targets → 3. Download the workflow artifact
**Expected:** CI evaluation passes; the JSON artifact contains one result per target with TLS 1.3 accepted and no below-floor protocol accepted, tagged with the deployed build and the `tls-policy.yaml` revision

#### TC-FR2-02: Unlisted below-floor endpoint fails CI, named in evidence

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

##### Steps

1. Deploy a TLS 1.2-accepting test target in an isolated namespace, reachable only from the scanner Job (not exposed via any Route), and add it alone to the scan target list — its target ID has no entry in `tls-policy.yaml`
2. Rerun the scan job

##### Expected Results

- The workflow fails; the retained JSON artifact names the target ID and reports `TLSv1.2` accepted

#### TC-FR2-03: Excepted target passes evaluation; evidence records the exception (contract tier — fixtures)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Tier: contract.** Both scopes run over fixture evidence — no
deployed endpoint is probed here; the deployed excepted-target scan is
TC-FR2-05. **Suite/location:** `tools/tls-scan/` evaluator and gate
scripts. **Command:** the evaluator job's fixture run *(proposed with
OSAC-9594)*. **Prerequisites:** fixture results, a fixture policy,
fixture evidence sets (repo-only). **Status:** proposed. This test
runs in **two scopes**:

**Scope A — evaluator in isolation:** proves the evaluator's grading
logic alone (evaluate.py against fixture results + a fixture policy).
The drift check (TC-FR1-03) is NOT exercised — a policy entry without
a runtime registration is acceptable here because the evaluator only
reads the policy and the results.

**Scope B — full gate:** proves the complete CI pipeline (probe +
evaluate + drift check + evidence gate). Uses a fixture where all
required records are aligned (runtime registration, policy entry,
published table), and verifies that a target below its **own approved
minimum** still fails — the exception lowers the floor only to the
entry's minimum, never below it.

##### Steps (Scope A)

1. Prepare fixture results with one target accepting only TLS 1.2 and a
   matching exception entry in a fixture policy (minimum `TLSv1.2`)
2. Run `evaluate.py` against the fixtures

##### Steps (Scope B)

1. Prepare a fixture evidence set where runtime registration, policy
   entry, and published table all agree on one target's exception
   (minimum `TLSv1.2`), and the target accepts TLS 1.2 but not TLS 1.1
2. Prepare the below-minimum probe: a TLS 1.1-only handshake result
   against the same excepted target, retained in the fixture evidence
3. Run the full gate (`evaluate.py` + `check_tls_policy.py` +
   `evidence_gate.py`) over both the compliant and the below-minimum
   evidence

##### Expected Results

- Scope A: the evaluator passes the excepted target and records the
  entry's minimum; a target below its own approved minimum still fails
- Scope B: the full gate passes on the compliant evidence (drift check
  confirms three-way agreement; the evidence gate records the exception
  with its minimum) and **fails** on the below-minimum probe — the
  exception lowers the floor only to the entry's minimum, never below
  it, and the failure is recorded with the target named

#### TC-FR2-04: Unreachable target fails the gate with retained diagnostics

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Steps:** 1. Make one target unreachable (e.g., delete its Service) → 2. Rerun the scan job
**Expected:** The workflow fails; the artifact records the target as unreachable with connection diagnostics — an unreachable target is never treated as compliant

#### TC-FR2-05: Deployed excepted target passes the scan and records its minimum (E2E)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Tier: E2E — a deployed scan probes a real excepted target.** Runs in
the bmaas full-install flavor together with TC-FR6-03's environment:
the below-TLS-1.2 BMC double is replaced by a TLS 1.2-capable BMC
double **registered as an approved exception** in the deployed
`tls-policy.yaml` (minimum TLSv1.2, reason, owner). The deployed
runtime exception registration exists via the BMF client.

**Suite:** `e2e-bmaas-full-install.yml` (proposed extension, lands with
OSAC-9594/9586). **Command:** the workflow's standard run from the
repository root. **Prerequisites:** fresh bmaas full install; the
TLS 1.2 BMC double deployed and registered as the target's BMC; the
exception entry present in the deployed policy. **Dependencies:**
real deployed OSAC and scan job; faked only at the BMC endpoint.

**Steps:** 1. Run the scan job against the deployed stack → 2. Read
the retained evidence artifact for the BMC target
**Expected:** The scan records the BMC target as compliant **at its
entry's minimum** (TLS 1.2 accepted, TLS 1.1 rejected) with the
exception entry referenced; the drift check passes because runtime
registration, policy, and published table agree. A target below its
entry's minimum would fail — the fixture variant of that assertion is
TC-FR2-03 Scope B

### FR-3: Fixed floor vs. cluster TLS security profile

##### Shared Preconditions

- Full-install cluster with the TLS-scan job configured.

#### TC-FR3-01: Weaker cluster profile (`Custom`/`VersionTLS12`) does not lower OSAC's floor

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Suite/location:** the TLS-scan job in the vmaas full-install workflow, against a cluster whose ingress profile is weakened. **Command:** the workflow's standard run from the repository root *(proposed with OSAC-9594)*. **Prerequisites:** fresh install; the cluster's `Ingress` object set to `custom`/`VersionTLS12` (real cluster config; nothing faked). **Status:** proposed.
##### Steps

1. Set the ingress `tlsSecurityProfile` to `custom` with `minTLSVersion: VersionTLS12`
2. Run the TLS-scan job against the backend hop (in-cluster)

##### Expected Results

- All OSAC backend endpoints still require TLS 1.3 — the scan passes; the cluster profile change does not alter OSAC-owned endpoint behavior

#### TC-FR3-02: Per-hop frontend verification with named terminators

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

Each frontend hop has its own TLS terminator and its own control; a
passing check on one hop is never accepted as proof of another.

##### Per-hop contract

| Hop | Terminator | Control | Expected minimum | CI owner/job |
|---|---|---|---|---|
| Tenant-facing hostname via OpenShift Route (edge) | OpenShift router | ingress `tlsSecurityProfile` | Set by the profile — OSAC does not lower it | Blocked — OSAC-9595 |
| Tenant-facing hostname via Route (reencrypt) | OpenShift router (public hop) + backend pod (backend hop) | Router: `tlsSecurityProfile`; backend: OSAC chart settings | Public: profile; backend: TLS 1.3 floor | Blocked — OSAC-9595 |
| Tenant-facing hostname via Gateway API (passthrough) | Backend pod (the Gateway forwards TLS, terminates nothing) | OSAC chart settings only | TLS 1.3 floor (the backend is the terminator) | Blocked — OSAC-9595 |
| Kubernetes API server / control plane | API server | `apiserver` `tlsSecurityProfile` | Set by the profile | Blocked — OSAC-9595 |

##### Steps

1. Configure the ingress `tlsSecurityProfile` to `custom` with `minTLSVersion: VersionTLS13` on a supported install
2. Configure the API-server `tlsSecurityProfile` separately (`apiserver` cluster config) — the control-plane hop is governed by that profile, not the ingress profile, and each hop's control is asserted against its own configuration
3. Probe each hop's **named terminator** (from the table above) with a TLS 1.2-only handshake attempt and a TLS 1.3 attempt
4. For the reencrypt Route, probe the **public hop** (router) and the **backend hop** (backend pod) separately

##### Expected Results

- Each hop's terminator rejects TLS 1.2 and accepts TLS 1.3, matching its expected minimum from the table
- The backend hop is verified independently by the scan — a passing public listener check is not accepted as proof of backend TLS
- A passthrough Gateway is verified at the **backend** (which terminates TLS), never at the Gateway listener (which terminates nothing)

#### TC-FR3-03: The osac-tls-floor hook fails an explicit TLS 1.2 regression

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | medium | automated |

**Steps:** 1. Add a test commit setting an explicit `MinVersion: tls.VersionTLS12` in any component → 2. Run the `osac-tls-floor` pre-commit hook over the file
**Expected:** The hook flags the line and the commit fails; a same-line `nolint:osac-tls-floor` escape lets a registered exception site through

### FR-4: Endpoints and clients at the floor; bundled services on fresh installs

#### TC-FR4-01: Bundled services reject TLS 1.2 on fresh install (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

##### Steps

1. Deploy a fresh full install
2. Attempt a TLS 1.2-only handshake against the `{service}` endpoint (via the PostgreSQL-aware probe for PostgreSQL)
3. Attempt a TLS 1.3 handshake against the same endpoint

##### Expected Results

| Service | TLS 1.2 handshake | TLS 1.3 handshake |
|---------|-------------------|-------------------|
| Keycloak (8443) | Rejected | Succeeds |
| OpenBao (8200) | Rejected | Succeeds |
| PostgreSQL (5432) | Rejected | Succeeds |
| Kafka broker (9093) | Rejected | Succeeds |

#### TC-FR4-02: All OSAC server endpoints reject TLS 1.2 in the scan

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Steps:** 1. Review the scan evidence from TC-FR2-01 for the OSAC-owned server surfaces (fulfillment gRPC/REST, UI proxy, console proxy, operator webhook, operator metrics, trust-admission)
**Expected:** Every listed endpoint reports TLS 1.2 rejected; TLS 1.3 accepted

#### TC-FR4-03: Outbound clients refuse TLS 1.2-only peers via the real construction path (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

##### Steps

1. Stand up an adversarial TLS 1.2-only test peer for the `{client}` path
2. Exercise the client against the peer through its real construction path (production config loading, not a test-shortcut client)
3. Exercise the same client against a TLS 1.3 peer

##### Expected Results

| Client family | TLS 1.2-only peer | TLS 1.3 peer |
|---------------|-------------------|--------------|
| osac-operator → fulfillment (`fulfillment_oauth`, `verified_fulfillment`, gateway path) | Handshake refused, request fails | Request succeeds |
| osac-operator → AAP | Handshake refused, job submission fails | Job submission succeeds |
| osac-csi-driver → fulfillment (gRPC) + OAuth/Keycloak token endpoint (the node-side vendor path is plaintext unix sockets, no TLS to floor) | Handshake refused, controller/storage op fails | Storage op succeeds |
| metering + notifications → Kafka | Handshake refused, consumer fails | Consumer succeeds |
| notifications gRPC/HTTP | Handshake refused, notification delivery fails | Delivery succeeds |
| fulfillment (m360, MCP server, kafka_tool) | Handshake refused, call fails | Call succeeds |
| bare-metal (`nico`, `secretapi`, `installation_setting`) | Handshake refused, operation fails | Operation succeeds |

Per-component execution rows (each lands with its migration story; all
suites/commands are *proposed* until the story merges):

| Component row | Suite / location | Command (workdir) | Boundary and dependencies | Owner |
|---|---|---|---|---|
| osac-operator → fulfillment, AAP, Assisted ignition | `osac-operator/internal/...` unit tests + the operator's Kind integration suite (proposed extension: `make test` + Kind TLS/trust target) | `make test` (`~/osac-operator`) | adversarial TLS peers over the real client construction; Kind for the webhook/metrics server floors | [DEV] OSAC-9583 |
| osac-csi-driver → fulfillment (gRPC) + OAuth/Keycloak token endpoint | `osac-csi-driver/cmd/osac-csi-driver` floor tests + proposed client-path suite | `go test ./cmd/...` (`~/osac-csi-driver`) | adversarial peers via `pkg/tlsconfig/tlstest`; the node-side vendor path is plaintext unix sockets (no TLS to floor) and is asserted as a boundary, not a TLS case | [DEV] OSAC-9583 |
| metering + notifications → Kafka | osac-metering suite against the real bundled Kafka (per metering guidance) | `go test ./...` (`~/osac-metering`) | real Kafka in the component integration suite; adversarial peer for the TLS-version boundary | [DEV] OSAC-9584 |
| fulfillment m360/MCP/kafka_tool | fulfillment-service unit suite | `go test ./internal/...` (`~/fulfillment-service`) | adversarial peers; kafka_tool additionally against the real bundled Kafka | [DEV] OSAC-9584 |
| bare-metal (`nico`, `secretapi`, `installation_setting`) | bare-metal-fulfillment-operator contract tests | `go test ./...` (`~/bare-metal-fulfillment-operator`) | contract tier: test double with a real TLS terminator; no real BMC in CI | [DEV] OSAC-9585 |

#### TC-FR4-04: TLS-terminating storage endpoints reject TLS 1.2

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

In scope is the storage **protocol floor** only; storage certificate
validation stays with OSAC-8236.

**Steps:** 1. From the scan job's probe step, attempt a TLS 1.2-only and a TLS 1.3 handshake against the csi-backends VAST NFS HAProxy listener (`:8443`) and the `csi-grpc-tls` Service on a flavor that deploys csi-backends → 2. Evaluate the results against `tls-policy.yaml`
**Expected:** Both TLS-terminating storage endpoints reject TLS 1.2 and accept TLS 1.3 (the HAProxy is pinned `ssl-min-ver TLSv1.3` in the chart today; the scan proves it stays that way); the evidence carries the endpoint IDs. The node-side vendor unix-socket path is not probed (plaintext by design, no TLS to floor).

### FR-5: Customer-managed instance requirements documented and usable

#### TC-FR5-01: Deployment docs state the customer-managed instance requirement (review)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | medium | manual |

**Steps:** 1. Review the deployment-guide section covering customer-managed Keycloak/OpenBao/PostgreSQL/Kafka
**Expected:** The section states the TLS 1.3 requirement per service, the consequence of not meeting it (handshake failure), and where to check an instance's offered versions

#### TC-FR5-02: Connectivity to supported external services succeeds at TLS 1.3

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Suite:** the external-services lab profile (the edge-16 fixture
pack: containerized Keycloak 8443, OpenBao 8200, PostgreSQL 5432,
Kafka 9092 on the bridge host; values from the external-services
support guide, §2.2 option-1 CA alignment). **Command:** the vmaas
full-install workflow with the external values file (proposed
extension carrying the fixture; lands with OSAC-9589's non-regression
journey). **Dependencies:** all real — real external instances,
real OSAC clients; only the instances' placement (test host) is
lab-local.

**Steps:** 1. Install with `keycloak.enabled=false` and the
external-instance values (Keycloak, OpenBao, PostgreSQL, Kafka) →
2. Exercise: UI login (browser OIDC code flow against external
Keycloak), tenant secret read (controller → external OpenBao), a
fulfillment API request backed by external PostgreSQL, and an event
produce/consume through external Kafka
**Expected:** Each integration succeeds with the OSAC client at the
TLS 1.3 floor; no TLS-version errors in component logs; the scan
records the external-facing client evidence

### FR-6: BMC exception with actionable failure

#### TC-FR6-01: BMC at TLS 1.2 provisions; exception entry complete; negotiated version pinned

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Steps:** 1. Provision against a **TLS 1.2-only** BMC peer (a peer that also offers TLS 1.3 doesn't prove the exception works) → 2. Assert the negotiated TLS version is 1.2 → 3. Check the exception entry in `tls-policy.yaml`
**Expected:** Provisioning completes with the negotiated version pinned to TLS 1.2; the BMC entry lists `minimum: TLSv1.2`, a reason, and an owner

#### TC-FR6-02: BMC below TLS 1.2 fails with actionable firmware message on both surfaces

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | critical | automated |

**Steps:** 1. Provision against a BMC offering only TLS 1.0/1.1

**Harness boundary (canonical tier: contract):** the client-level test
drives the bare-metal client against a BMC test double with a real TLS
terminator. It asserts only the client's error surface — the TLS
handshake failure wrapped into the provision error that feeds the
`Allocated` condition. The cross-component projection is TC-FR6-03's
boundary, not this one's.

**Expected (contract tier):** the client fails with an error carrying
the BMC address, the TLS 1.2 minimum, and the firmware-upgrade
guidance — exactly the surface the `Allocated` condition (reason
`Retrying`) renders. The BareMetalHost status is never asserted (the
BMH does not exist when assignment fails).

#### TC-FR6-03: Below-floor BMC failure projects to both conditions (E2E)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | critical | automated |

**Suite:** `e2e-bmaas-full-install.yml` (proposed extension carrying
the BMC-failure fixture; lands with OSAC-9586).
**Command:** the bmaas full-install workflow's standard run (repo
root, normal trigger).
**Prerequisites:** fresh bmaas full install; a deployed **test BMC
double offering only TLS 1.0/1.1** (a small TLS server fixture in the
test namespace with a pinned below-floor `ssl-min-ver`), registered as
the target host's BMC address; **real** projection chain (BMF
operator, BareMetalInstance controller, ClusterOrder controller) —
faked only at the BMC endpoint itself.

**Steps:** 1. Create a ClusterOrder whose target host resolves to the
below-floor BMC double → 2. Wait for the provision attempt to fail →
3. Read the BareMetalInstance `Allocated` condition and the wrapping
ClusterOrder condition
**Expected:** the `Allocated` condition (reason `Retrying`) carries the
BMC address, the TLS 1.2 minimum, and the firmware-upgrade guidance;
the **ClusterOrder condition projects the same message**; the
BareMetalHost status is absent. This is the only case asserting the
cross-component projection.

### FR-7: NetBox at the floor

#### TC-FR7-01: NetBox client connects at TLS 1.3

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Suite:** the BMF NetBox Kind component suite, invoked via the
installer (per the BMF guide); the NetBox double (a TLS 1.3-capable
API double with a real TLS terminator) runs in the Kind cluster.
**Command:** `make -C osac-installer test SUITE=bmf-netbox PLATFORM=kind PROFILE=bmaas-netbox-ci NS=osac` from the repository root *(proposed — the suite exists; the TLS double is added with OSAC-9585)*. **Prerequisites:** the Kind cluster the installer provisions (`install-infra` with the `bmaas-netbox-ci` profile). **Dependencies:** real client construction path; the NetBox endpoint is a controlled double with a real TLS terminator.

**Steps:** 1. Start the NetBox double serving TLS 1.3 → 2. Configure
the NetBox client (endpoint, token, CA) → 3. Run an inventory sync
**Expected:** Inventory operations succeed with the client at the
floor; no NetBox exception entry exists in `tls-policy.yaml`

#### TC-FR7-02: NetBox client refuses TLS 1.2-only peers

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | medium | automated |

**Suite:** the same BMF NetBox Kind suite, the double reconfigured
with `ssl-min-ver TLSv1.2`. **Command:** `make -C osac-installer test SUITE=bmf-netbox PLATFORM=kind PROFILE=bmaas-netbox-ci NS=osac` from the repository root *(proposed — lands with OSAC-9585)*.
**Steps:** 1. Restart the NetBox double offering only TLS 1.2 → 2. Run
the inventory sync
**Expected:** The client refuses the handshake; the inventory sync
fails with a TLS-version error, not a generic timeout. A deployment
that requires TLS 1.2 NetBox goes through exception review with its
own evidence

### NFR-1: Floor invisible to TLS 1.3-capable tenants

#### TC-NFR1-01: Tenant login and CLI access unaffected by the floor

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | critical | automated |

**Suite/location:** the vmaas full-install workflow's existing sanity steps (JWT auth chain, API contract, SSAR) *proposed extension with OSAC-9589*. **Command:** the workflow's standard run from the repository root. **Prerequisites:** fresh vmaas full install with the floor enforced; a tenant with TLS 1.3-capable browser and CLI. **Status:** proposed (rides the existing sanity suite).
**Steps:** 1. On a floor-enforced full install, complete browser sign-in via Keycloak (assert the redirected session reaches the UI with the tenant listed) → 2. Run `osac tenant list` with the tenant user's token and assert HTTP 200 with the tenant's name in the response body; retained evidence is the CLI's response record, not a smoke pass
**Expected:** Browser sign-in completes; CLI login and API calls succeed with no TLS errors

## Qualification Gates

| ID | Requirements | Interfaces | Required evidence and acceptance criterion | Owner |
|----|--------------|------------|--------------------------------------------|-------|
| QG-01 | FR-4 | — | Retained evidence, for every configuration in the approved OSAC 0.7 AAP support matrix (bundled and external), of the OSAC client negotiating TLS 1.3 at its configured endpoint, launching an AAP job, and polling it to success; a passing single version does not cover untested versions, and missing evidence is neither a pass nor grounds for an exception | osac-operator team |
| QG-02 | FR-2, FR-4 | IC-3 | Every cell in `required_evidence.json` (stable ID, expected outcome, producing job) has a retained pass *and* fail result for the deployed build and `tls-policy.yaml` revision. A browser/CLI smoke test or provisioning success is not TLS evidence. Evidence is reused across flavors only where the deployed TLS settings and termination path are equivalent. Frontend Route and Gateway rows are **blocked** pending the OSAC-9595 producer confirmation (the gate's owner is decided: OSAC CI); the gate cannot pass while a required row has no confirmed producer. NetBox is at the floor by design decision — no exception without a release-supported deployment evidencing a TLS 1.2-only terminator; ai-grid is outside the OSAC-owned floor, not covered evidence | OSAC CI owner |

## Gaps

### Requirement Coverage Gaps

All PRD requirements have test cases. FR-5's documentation deliverable is
covered by an explicit review check (TC-FR5-01), which is separate from —
and does not substitute for — the connectivity coverage in TC-FR5-02.

### Interface Change Coverage Gaps

All interface changes are exercised by test cases.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 32 |
| Critical | 9 |
| High | 19 |
| Medium | 4 |
| Low | 0 |
| Automated | 31 |
| Manual | 1 |
| Requirements with test cases | 8 / 8 |
| Interface changes with test cases | 4 / 4 |
