# Test Plan: Install Check (`osac-install`)

Companion to [design.md](design.md) and [prd.md](prd.md). It follows the planning
evidence in the OSAC integration-testing policy (`docs/INTEGRATION-TESTING.md`
in `osac-project/osac`). Owner tags: **[DEV]** developer, **[QE]** quality
engineering. All cases are in `osac-installer` unless the row says otherwise; "PRD
story" is the PRD user-story group the case traces to. "Existing" means the path was verified in `osac-project/osac`.
**Proposed** means it does not exist yet and its command is a proposal. Tiers
use the policy's names: Unit, Component integration, Contract, E2E.

## Overview

19 cases: 4 written (TC-10, TC-12, TC-16, TC-17), 2 partly written (TC-01,
TC-15), 11 proposed (TC-02 to TC-09, TC-11, TC-18 and TC-19) and 2 not started
(TC-13, TC-14). 17 are owned by [DEV] and 2 by [QE]. Priority
*Critical* must pass before the first release, *High* before the feature is
announced, *Medium* is hygiene.

PRD stories, as numbered here (the PRD does not number them): **S1** prerequisites
of the enabled services only; **S2** external services reachable and trusted;
**S3** where the service was tested from; **S4** same names and fixes as the
install preflight; **S5** one verdict after installation; **S6** disconnected;
**S7** readable and machine-readable output; **S8** leaves the environment
unchanged and shows no secret values. All 8 stories have at least one case. S2,
S3, S6 and S8 rest only on proposed or not-started cases (TC-06, TC-08, TC-09,
TC-14, TC-18).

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

| ID | PRD story | Behavior (design reference) | Tier and boundary | Command, from `osac-installer` | Status | Real / simulated | Owner | Priority | Automation |
|---|---|---|---|---|---|---|---|---|---|
| TC-01 | S1, S4 | Each of the 11 existing kinds returns pass, fail, unknown (forbidden read) and skipped correctly (Guard Rail 5) | Unit; engine against a fake Kubernetes client | `GOWORK=off go test ./pkg/check/` | 5 of 11 kinds written; the other six are tracked as OSAC-9072 and must land before release | Engine real; API simulated | [DEV] | Critical | Automated |
| TC-02 | S1 | Value merging equals Helm's (chart defaults, `-f`, `--set`) so `when` and `requiredFor` agree | Unit with the real Helm binary as oracle | Proposed: `pkg/check/values_test.go`; from `osac-installer` run `GOWORK=off go test ./pkg/check/ -run TestValuesMatchHelm`; prerequisite: `helm` on `PATH` | Proposed | Helm real; no cluster | [DEV] | High | Automated |
| TC-03 | S4 | The same fixture gives the same status in the Helm and Go engines (Guard Rail 2) | Component integration; real API server on Kind, both engines | Proposed: `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install`; after each fixture the script runs `bin/osac-install check --chart charts/osac -n osac -o json` and compares statuses with the Helm report | Proposed | API and Helm real; prerequisites are stand-ins | [DEV] | Critical | Automated |
| TC-04 | S4 | Every catalog entry that runs in the CLI has a Go implementation, a fixture and a documented RBAC rule | Unit; static check of the chart | Proposed: a check in `scripts/test-preflight-render.py`, run with `uv run --script scripts/test-preflight-render.py` | Proposed | None | [DEV] | Medium | Automated |
| TC-05 | S1, S4 | A missing required CRD fails, names the check id and its fix, exit `1` | Component integration; Kind | Proposed: add `case_missing_crd_fails_with_a_fix` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_missing_crd_fails_with_a_fix` | Proposed | As TC-03 | [DEV] | Critical | Automated |
| TC-06 | S2 | External service (`endpoint-reachable`): a closed port fails naming host, port and cause; an untrusted, mismatched or expired certificate fails with its cause; a listener that accepts passes; over `http` and `https` an accepted status passes, a status outside `expect` fails as `unexpected-status` and a custom `expect` is honored; no credential is sent | Component integration; Kind plus local listeners | Proposed: add `case_unreachable_endpoint_names_host_port_and_cause` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_unreachable_endpoint_names_host_port_and_cause` | Proposed | Probe real; targets simulated | [DEV] | High | Automated |
| TC-07 | S5 | A Deployment scaled to zero gives `not-ready`; a rollout inside grace gives `warn` and `degraded` (Guard Rail 6) | Component integration; Kind, pause-image workloads | Proposed: add `case_workload_rollout_gives_warn_then_not_ready` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_workload_rollout_gives_warn_then_not_ready` | Proposed | Real Deployment controller; OSAC images simulated | [DEV] | Critical | Automated |
| TC-08 | S3, S8 | `--probe-from cluster` creates, runs and deletes the Job; the report says `from: cluster`; after an interrupt or a kill the Job is gone after the deadline plus TTL; a run deletes stale Jobs but never the Job of a run still going, including a concurrent one | Component integration; Kind with the image loaded | Proposed: `docker build -t osac-install:test` from `osac-installer`, `kind load docker-image osac-install:test --name <name>`, then add `case_probe_job_cleans_up` to `scripts/test-preflight-kind.py` and run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only probe_job` | Proposed | Job and image real | [DEV] | High | Automated |
| TC-09 | S8 | A Secret with a sentinel value never appears in stdout, JSON or logs (Guard Rail 4) | Component integration; Kind | Proposed: add `case_secret_value_is_never_printed` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_secret_value_is_never_printed` | Proposed | Real API | [DEV] | Critical | Automated |
| TC-10 | S7 | Output validates against `report.schema.json`, including `verdict` and `tier: external` | Contract; JSON schema validation | `GOWORK=off go test ./pkg/check/` (`schema_test.go`); `test-preflight-render.py` keeps validating the Helm reports | Written | None | [DEV] | High | Automated |
| TC-11 | S4 | A pre-0.0.64 chart exits `2`; a 0.0.64 catalog without `phase` and `runs` still runs | Unit with fixture charts | Proposed: `pkg/check/compat_test.go`; from `osac-installer` run `GOWORK=off go test ./pkg/check/ -run TestChartCompat`; fixture charts under `pkg/check/testdata/` | Proposed | None | [DEV] | High | Automated |
| TC-12 | S5 | Exit codes: `0` for `ready` and `degraded`, `1` for `not-ready`, `2` when the run cannot complete; a partly `unknown` result gives `degraded` and exit `0` | Unit; engine and CLI against a fake client | `GOWORK=off go test ./pkg/check/ ./cmd/osac-install/` | Written | Engine real; API simulated | [DEV] | Critical | Automated |
| TC-19 | S5 | The same exit codes and verdicts against a real API server, including a forbidden read | Component integration; Kind | Proposed: add `case_exit_codes_and_verdicts` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_exit_codes_and_verdicts` | Proposed | Real API; prerequisites are stand-ins | [DEV] | Critical | Automated |
| TC-13 | S1, S5 | The CaaS, VMaaS and BMaaS lanes pass pre-install and post-install checks with no false positives | E2E; deployed lanes | Proposed, in `tests/e2e/` of the `osac` monorepo checkout, run from its root (OSAC-8938). Prerequisites: the lane's cluster, the release binary and the lane's chart and values file. Each lane runs `osac-install check --chart $CHART -n $NS -f $VALUES --phase pre-install` before its install and the same with `--phase post-install` after, and fails on exit `1` | Not started | Real deployments | [QE] | High | Automated in the lanes |
| TC-14 | S6 | Disconnected: both phases run with no internet and a mirrored registry | E2E in a disconnected environment | Manual until a lane exists (OSAC-8939). Prerequisites: a host inside a disconnected network, a mirrored registry, and a directory holding `osac-install` and the chart `.tgz`. From that directory run `./osac-install check --chart ./osac-<version>.tgz -n osac --phase pre-install -o json`, then the same with `--phase post-install`, and keep both reports | Not started | Real | [QE] | High | Manual until a lane exists |
| TC-15 | S7 | Completion: `--phase`, `-o`, `--color` and `--probe-from` complete statically; `--skip` lists the chart's check ids; an unreachable cluster gives no error and no delay beyond 2 s | Unit; Cobra completion functions | `GOWORK=off go test ./cmd/osac-install/`, modeled on `fulfillment-service/internal/cmd/cli/root_cmd_test.go` | Written, except the 2 s bound | Cobra real; cluster simulated | [DEV] | Medium | Automated |
| TC-16 | S1 | The owned-Secrets list `osac-install` renders equals the Helm preflight context's, for several release names and Kafka on and off (Guard Rail 7); a chart without the template gives `ErrNoOwnedTemplate` | Unit; the real chart rendered offline | `GOWORK=off go test ./pkg/check/` (`chart_test.go`) | Written | Chart and Helm engine real; no cluster | [DEV] | High | Automated |
| TC-17 | S7 | Output formats: `-o json` and `--json` work on every command and conflict with `-o text`; errors are JSON on stderr with `exitCode`; colors only on a terminal, never with `NO_COLOR` or `--color never`, forced by `--color always` | Unit | `GOWORK=off go test ./cmd/osac-install/` | Written | Cobra real | [DEV] | Medium | Automated |
| TC-18 | S8 | Running the check twice leaves every resource unchanged, with and without `--probe-from cluster` | Component integration; Kind | Proposed: add `case_repeat_run_changes_nothing` to `scripts/test-preflight-kind.py`; build with `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then run `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install --only case_repeat_run_changes_nothing` | Proposed | Real API and Job | [DEV] | High | Automated |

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
  as `tcp`. HTTP listeners: one answering `200` passes, one answering `401`
  passes by default, one answering `500` fails with `unexpected-status`, and one
  answering `404` fails by default and passes with `expect: "404"`. Every message
  names `host:port`; the listener logs show no credential bytes.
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
- **TC-12, TC-19.** Steps: run against a fake client (TC-12) and a Kind cluster (TC-19) that give each verdict, and with a
  forbidden read. Expected: `ready` and `degraded` exit `0`, `not-ready` exit
  `1`, a missing chart exit `2`; the forbidden read makes only the affected
  check `unknown` and the verdict `degraded`.
- **TC-04.** Steps: list the catalog entries whose `runs` contains `cli`; for each, look up the Go kind, the fixture and the RBAC rule in the install guide. Expected: none is missing, and a new entry without a fixture fails the check.
- **TC-03.** Steps: for each fixture, apply it and run both engines. Expected:
  equal `status` for every shared check id.

The remaining rows (TC-01, TC-02, TC-10, TC-11, TC-15, TC-16, TC-17) are unit or contract cases whose input and assertion are in the row; TC-13 and TC-14 are E2E.

## Unresolved

- **TC-13:** no command wires `osac-install` into the e2e lanes. Tracked as
  [OSAC-8938](https://redhat.atlassian.net/browse/OSAC-8938).
- **TC-14:** no disconnected lane. The disconnected proof of concept was manual.
  Tracked as [OSAC-8939](https://redhat.atlassian.net/browse/OSAC-8939). Not
  claimed as covered.
- **TC-01:** the other six kinds, including `secret-keys`, are not ported yet.
  Tracked as [OSAC-9072](https://redhat.atlassian.net/browse/OSAC-9072); it must
  close before the first release, not a deferral.
- **CI leg:** the `GOWORK=off` leg is written but has not run on GitHub; its first
  run is the evidence.
- The OSAC components are not part of any unit or Kind case. Only the e2e lanes
  (TC-13) exercise real OSAC workloads.

## Timing

TC-07 grace: the trigger is scaling a Deployment, the observable result is the
check status, and the bound is the rollout grace (10 minutes by default,
`--rollout-grace`). The test sets a short grace and disables other retries, so the
result measures the rule, not polling.
