# Test Plan: Install Check (`osac-install`)

Companion to [design.md](design.md) and [prd.md](prd.md). Follows the planning
evidence in the OSAC integration-testing policy (`docs/INTEGRATION-TESTING.md`
in `osac-project/osac`). Owner tags: **[DEV]** developer, **[QE]** quality
engineering. "Existing" means the path was verified in `osac-project/osac`;
everything marked **proposed** does not exist yet, and its command is a proposal.

## Environment

- **Kind suite** (existing): `osac-installer/scripts/test-preflight-kind.py`,
  run in CI as `it-osac-installer-preflight-helm3`, `-helm322` and `-helm4`
  (`.github/ci-tests.yml`). Real Kubernetes API server on Kind and a real Helm;
  the OSAC prerequisites are stand-in objects (stub CRDs, Services with
  EndpointSlices, Secrets), not the real operators. No fulfillment-service,
  PostgreSQL, Kafka or AAP runs.
- **Offline render suite** (existing): `osac-installer/scripts/test-preflight-render.py`,
  `uv run --script scripts/test-preflight-render.py` from `osac-installer`.
  Runs `helm template` with no cluster.
- **Go unit suite** (proposed, written on branch `NO-ISSUE-osac-install-check`, not merged): the
  module under `osac-installer/`, run from there with `GOWORK=off ginkgo run -r .` (CI leg
  `Unit tests (osac-install)`, proposed in `.github/ci-tests.yml`) or `make install-check-test`.
  The module is outside `go.work`, so the workspace is switched off. Ginkgo runs its standard
  `testing` tests; they are not Ginkgo specs.

## Coverage matrix

| ID | Behavior (design reference) | Tier and boundary | Suite and location | Real / simulated | Owner |
|---|---|---|---|---|---|
| TC-01 | Each of the 11 existing kinds returns pass, fail, unknown (forbidden read) and skipped correctly (Guard Rails 5) | Unit; the engine against a fake Kubernetes client | Proposed: `osac-installer/pkg/check/*_test.go` | Engine real; API simulated | [DEV] |
| TC-02 | Value merging equals Helm's (chart defaults, `-f`, `--set`) so `when`/`requiredFor` agree | Unit with the real Helm binary as oracle | Proposed: `osac-installer/pkg/check/values_test.go` | Helm real; no cluster | [DEV] |
| TC-03 | Same fixture gives the same status in the Helm and Go engines (Guard Rail 2) | Integration; real API server on Kind, both engines | Extend `test-preflight-kind.py` for the Helm side; proposed Go driver runs the built binary against the same Kind context | API and Helm real; prerequisites are stand-ins | [DEV] |
| TC-04 | Every catalog entry that runs in the CLI has a Go implementation, a fixture and a documented RBAC rule | Static check (not integration) | Extend `test-preflight-render.py` | None | [DEV] |
| TC-05 | Negative, pre-install: a missing required CRD fails, names the check id and its fix, exit `1` | Integration; Kind | New case in the Kind suite | As TC-03 | [DEV] |
| TC-06 | Negative, external service: closed TCP port fails naming host and port; no credential sent | Integration; Kind plus a local listener and a closed port | New case, Kind suite | Probe real; target simulated | [DEV] |
| TC-07 | Post-install: a Deployment scaled to zero gives `not-ready`; a rollout inside grace gives `warn` and `degraded` (Guard Rail 6) | Integration; Kind, stub workloads using a pause image | New case, Kind suite | Real Deployment controller; OSAC images simulated | [DEV] |
| TC-08 | `--probe-from cluster` creates, runs and deletes the Job; vantage labeled in the report | Integration; Kind with the image loaded | New case, Kind suite | Job and image real | [DEV] |
| TC-09 | A Secret with a sentinel value never appears in stdout, JSON or logs (Guard Rail 4) | Integration; Kind | New case, Kind suite | Real API | [DEV] |
| TC-10 | Output validates against `report.schema.json`, including `verdict` and `tier: external` | Contract; JSON schema validation | Proposed on the branch: `pkg/check/schema_test.go` (Go reports); existing `test-preflight-render.py` keeps validating the Helm reports | None | [DEV] |
| TC-11 | A pre-0.0.64 chart exits `2`; a 0.0.64 catalog without `phase`/`runs` still runs | Unit with fixture charts | Proposed: `osac-installer/pkg/check/compat_test.go` | None | [DEV] |
| TC-12 | Exit codes: `0` ready, `1` blocking, `2` cannot complete (bad flags, no cluster, interrupted) | Unit plus Kind | Proposed with TC-01; Kind case | As above | [DEV] |
| TC-13 | The CaaS, VMaaS and BMaaS lanes pass pre-install and post-install checks with no false positives | E2E; deployed cross-component lanes | `tests/e2e/` lanes; **execution not defined** | Real deployments | [QE] |
| TC-16 | The owned-Secrets list `osac-install` renders equals the Helm preflight context's, for several release names and Kafka on and off (Guard Rail 7); a chart without the template gives `ErrNoOwnedTemplate` | Unit; the real chart rendered offline with the Helm engine | Proposed on the branch: `pkg/check/chart_test.go` | Chart and Helm engine real; no cluster | [DEV] |
| TC-14 | Disconnected: both phases run with no internet and a mirrored registry | E2E in a disconnected environment | **No disconnected lane exists** | Real | [QE] |
| TC-15 | Completion: `--phase`, `-o`, `--probe-from` complete statically; `--skip` lists the chart's check ids; an unreachable cluster yields no error and no delay beyond 2 s | Unit; Cobra completion functions, no cluster | Proposed: `osac-installer/cmd/osac-install/*_test.go`, modeled on `fulfillment-service/internal/cmd/cli/root_cmd_test.go` | Cobra real; cluster simulated | [DEV] |

## Unresolved

- **TC-13:** no command wires `osac-install` into the e2e lanes, and no Jira ticket exists for it. Recorded as a gap; to be created when the implementation breakdown is made.
- **TC-14:** no disconnected CI lane and no owning ticket. The disconnected proof of concept was manual. Recorded as a gap, not claimed as covered.
- **TC-01:** five of the 11 kinds are covered on the branch (`crd-exists`, `version-range`, `namespace-active`, `nodes-schedulable`, `storageclass-usable`); the other six, including `secret-keys`, are not yet.
- **CI leg:** the `GOWORK=off` leg is written but has not run on GitHub; its first run is the evidence.
- **TC-03 Helm side:** whether `test-preflight-render.py` can read the shared fixtures or needs a second harness is Open question 1 of the design.
- The OSAC components themselves are not part of any unit or Kind case here. Only the e2e lanes (TC-13) exercise real OSAC workloads.

## Timing

TC-07 grace: trigger is scaling a Deployment, the observable result is the check
status, and the bound is the configured grace period (default to be set in
implementation). The test sets a short grace and disables other retries so the
result measures the rule, not polling.
