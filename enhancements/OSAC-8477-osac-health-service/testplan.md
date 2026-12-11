# Test Plan: Install Check (`osac-install`)

Companion to [design.md](design.md) and [prd.md](prd.md). It follows the planning
evidence in the OSAC integration-testing policy (`docs/INTEGRATION-TESTING.md`
in `osac-project/osac`). Owner tags: **[DEV]** developer, **[QE]** quality
engineering. All cases are in `osac-installer` unless the row says otherwise; "PRD
story" is the PRD user-story group the case traces to. "Existing" means the path was verified in `osac-project/osac`.
**Proposed** means it does not exist yet and its command is a proposal. Tiers
use the policy's names: Unit, Component integration, Contract, E2E.

## Environment

- **Kind suite** (existing): `osac-installer/scripts/test-preflight-kind.py`,
  run from `osac-installer` with `uv run --script scripts/test-preflight-kind.py
  --context kind-<name>`, and in CI as `it-osac-installer-preflight-helm3`,
  `-helm322` and `-helm4` (`.github/ci-tests.yml`). A real Kubernetes API server
  on Kind and a real Helm. The OSAC prerequisites are stand-in objects (stub
  CRDs, Services with EndpointSlices, Secrets), not the real operators. No
  fulfillment-service, PostgreSQL, Kafka or AAP runs.
- **Offline render suite** (existing): `uv run --script
  scripts/test-preflight-render.py` from `osac-installer`. It runs `helm
  template` with no cluster and never sees live objects.
- **Go suite** (written on branch `NO-ISSUE-osac-install-check`, PR #3050): the
  module under `osac-installer/`. `GOWORK=off go test ./...` from there passes
  locally. CI runs it as the `Unit tests (osac-install)` leg with `GOWORK=off
  ginkgo run -r .`; that leg has not run on GitHub yet. The module is outside
  `go.work`, so the workspace is switched off. The tests use the standard
  `testing` package, which Ginkgo runs; they are not Ginkgo specs.
- **MaaS:** the preflight catalog has no MaaS-specific prerequisite (`requiredFor`
  is `core`, `vmaas`, `caas`, `bmaas` or `metering`), so MaaS is covered by the
  Core checks and has no case of its own. A MaaS case is added with its first
  catalog entry.

## Coverage matrix

| ID | PRD story | Behavior (design reference) | Tier and boundary | Command, from `osac-installer` | Status | Real / simulated | Owner |
|---|---|---|---|---|---|---|---|
| TC-01 | Before | Each of the 11 existing kinds returns pass, fail, unknown (forbidden read) and skipped correctly (Guard Rail 5) | Unit; engine against a fake Kubernetes client | `GOWORK=off go test ./pkg/check/` | 5 of 11 kinds written; the other six are a required gap before release | Engine real; API simulated | [DEV] |
| TC-02 | Before | Value merging equals Helm's (chart defaults, `-f`, `--set`) so `when` and `requiredFor` agree | Unit with the real Helm binary as oracle | Proposed: `pkg/check/values_test.go` | Proposed | Helm real; no cluster | [DEV] |
| TC-03 | Before | The same fixture gives the same status in the Helm and Go engines (Guard Rail 2) | Component integration; real API server on Kind, both engines | Extend `test-preflight-kind.py` (Helm side); a Go driver runs the built binary against the same Kind context | Proposed | API and Helm real; prerequisites are stand-ins | [DEV] |
| TC-05 | Before | A missing required CRD fails, names the check id and its fix, exit `1` | Component integration; Kind | New case in the Kind suite | Proposed | As TC-03 | [DEV] |
| TC-06 | Before | External service (`endpoint-reachable`): a closed port fails naming host, port and cause; an untrusted, mismatched or expired certificate fails with its cause; a listener that accepts passes; no credential is sent | Component integration; Kind plus local listeners | New case in the Kind suite | Proposed | Probe real; targets simulated | [DEV] |
| TC-07 | After | A Deployment scaled to zero gives `not-ready`; a rollout inside grace gives `warn` and `degraded` (Guard Rail 6) | Component integration; Kind, pause-image workloads | New case in the Kind suite | Proposed | Real Deployment controller; OSAC images simulated | [DEV] |
| TC-08 | Both | `--probe-from cluster` creates, runs and deletes the Job; the report says `from: cluster`; after an interrupt or a kill the Job is gone after the deadline plus TTL; a run deletes stale Jobs but never the Job of a run still going, including a concurrent one | Component integration; Kind with the image loaded | New case in the Kind suite | Proposed | Job and image real | [DEV] |
| TC-09 | Both | A Secret with a sentinel value never appears in stdout, JSON or logs (Guard Rail 4) | Component integration; Kind | New case in the Kind suite | Proposed | Real API | [DEV] |
| TC-10 | Both | Output validates against `report.schema.json`, including `verdict` and `tier: external` | Contract; JSON schema validation | `GOWORK=off go test ./pkg/check/` (`schema_test.go`); `test-preflight-render.py` keeps validating the Helm reports | Written | None | [DEV] |
| TC-11 | Both | A pre-0.0.64 chart exits `2`; a 0.0.64 catalog without `phase` and `runs` still runs | Unit with fixture charts | Proposed: `pkg/check/compat_test.go` | Proposed | None | [DEV] |
| TC-12 | After | Exit codes: `0` for `ready` and `degraded`, `1` for `not-ready`, `2` when the run cannot complete; a partly `unknown` result gives `degraded` and exit `0` | Unit plus Kind | `GOWORK=off go test ./pkg/check/ ./cmd/osac-install/`; Kind case | Unit written; Kind proposed | As TC-01 | [DEV] |
| TC-13 | Both | The CaaS, VMaaS and BMaaS lanes pass pre-install and post-install checks with no false positives | E2E; deployed lanes | Proposed, `tests/e2e/`: each lane runs `osac-install check --phase pre-install` before its install and `--phase post-install` after, with the lane chart, namespace and values, and fails on exit `1`; ticket OSAC-8938 | Not started | Real deployments | [QE] |
| TC-14 | Both | Disconnected: both phases run with no internet and a mirrored registry | E2E in a disconnected environment | Manual until a lane exists: from a host inside a disconnected network with a mirrored registry, run both phases with a local `.tgz` chart and record the reports; ticket OSAC-8939 | Not started | Real | [QE] |
| TC-15 | Both | Completion: `--phase`, `-o`, `--color` and `--probe-from` complete statically; `--skip` lists the chart's check ids; an unreachable cluster gives no error and no delay beyond 2 s | Unit; Cobra completion functions | `GOWORK=off go test ./cmd/osac-install/`, modeled on `fulfillment-service/internal/cmd/cli/root_cmd_test.go` | Written, except the 2 s bound | Cobra real; cluster simulated | [DEV] |
| TC-16 | Before | The owned-Secrets list `osac-install` renders equals the Helm preflight context's, for several release names and Kafka on and off (Guard Rail 7); a chart without the template gives `ErrNoOwnedTemplate` | Unit; the real chart rendered offline | `GOWORK=off go test ./pkg/check/` (`chart_test.go`) | Written | Chart and Helm engine real; no cluster | [DEV] |
| TC-17 | Both | Output formats: `-o json` and `--json` work on every command and conflict with `-o text`; errors are JSON on stderr with `exitCode`; colors only on a terminal, never with `NO_COLOR` or `--color never`, forced by `--color always` | Unit | `GOWORK=off go test ./cmd/osac-install/` | Written | Cobra real | [DEV] |
| TC-18 | Both | Running the check twice leaves every resource unchanged, with and without `--probe-from cluster` | Component integration; Kind | New case in the Kind suite | Proposed | Real API and Job | [DEV] |

## Supplemental validation

Not a test tier. **TC-04:** every catalog entry that runs in the CLI has a Go
implementation, a fixture and a documented RBAC rule. Proposed as a static check
in `test-preflight-render.py`, from `osac-installer`.

## Cases

Each case starts from the Kind cluster of the Kind suite, or the fake client, as
its row says. Steps run in order and the last line is the assertion.

- **TC-05.** Precondition: no `kubevirt.io` CRD. Steps: run `osac-install check
  --chart <chart> -n osac --phase pre-install -o json`. Expected: exit `1`, a
  result with the KubeVirt check id and status `fail`, a non-empty `remediation`,
  and `verdict` `not-ready`.
- **TC-06.** Preconditions: a TCP listener on a free port, a TLS listener with a
  self-signed certificate, one with a certificate for another host name, one
  expired, and a closed port. Steps: point `externalDatabase.host` and `.port`
  at each and run `check`. Expected: the closed port fails with `refused`, the
  self-signed one with `untrusted-certificate`, the wrong host with
  `hostname-mismatch`, the expired one with `expired`, the plain listener passes
  as `tcp`; every message names `host:port`; the listener logs show no credential
  bytes.
- **TC-07.** Precondition: a pause-image Deployment of the release. Steps: scale
  to zero, run `check --phase post-install`; then scale to one with an image
  that stays unready and rerun inside the grace period. Expected: first
  `not-ready` and exit `1`, naming the Deployment; second `warn`, `degraded`,
  exit `0`.
- **TC-08.** Steps: run with `--probe-from cluster`; run again and send `SIGINT`
  mid-probe; run and `kill -9`, then wait deadline plus TTL; start two runs at
  once in the same namespace and let one finish first. Expected: the report says
  `from: cluster`; no Job of ours remains after the first run or the interrupt;
  after the kill the Job disappears by the TTL; the run that finishes first
  leaves the other's Job alone, and the second still completes with a report.
- **TC-18.** Steps: record every resource's name, UID and `resourceVersion` in the
  cluster, run `check` twice (once with `--probe-from cluster`), record again.
  Expected: the two records are identical, except events, and no Job remains.
- **TC-09.** Precondition: a Secret with the value `SENTINEL-8477`. Steps: run
  `check` in text and JSON with debug logging. Expected: the sentinel appears
  nowhere in stdout, stderr or the report; the Secret name and key do appear.
- **TC-12.** Steps: run against a cluster that gives each verdict, and with a
  forbidden read. Expected: `ready` and `degraded` exit `0`, `not-ready` exit
  `1`, a missing chart exit `2`; the forbidden read makes only the affected
  check `unknown` and the verdict `degraded`.
- **TC-03.** Steps: for each fixture, apply it and run both engines. Expected:
  equal `status` for every shared check id.

The remaining rows are unit cases whose input and assertion are in the row.

## Unresolved

- **TC-13:** no command wires `osac-install` into the e2e lanes. Tracked as
  [OSAC-8938](https://redhat.atlassian.net/browse/OSAC-8938).
- **TC-14:** no disconnected lane. The disconnected proof of concept was manual.
  Tracked as [OSAC-8939](https://redhat.atlassian.net/browse/OSAC-8939). Not
  claimed as covered.
- **TC-01:** the other six kinds, including `secret-keys`, are not ported yet.
  This is a gap that must close before the first release, not a deferral.
- **CI leg:** the `GOWORK=off` leg is written but has not run on GitHub; its first
  run is the evidence.
- The OSAC components are not part of any unit or Kind case. Only the e2e lanes
  (TC-13) exercise real OSAC workloads.

## Timing

TC-07 grace: the trigger is scaling a Deployment, the observable result is the
check status, and the bound is the configured grace period (the default is set in
implementation). The test sets a short grace and disables other retries, so the
result measures the rule, not polling.
