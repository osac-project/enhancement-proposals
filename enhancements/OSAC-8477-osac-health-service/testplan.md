# Test Plan: Install Check (`osac-install`)

Companion to [design.md](design.md) and [prd.md](prd.md). It follows the planning
evidence in the OSAC integration-testing policy (`docs/INTEGRATION-TESTING.md`
in `osac-project/osac`). Owner tags: **[DEV]** developer, **[QE]** quality
engineering. All cases are in `osac-installer` unless the row says otherwise; "PRD
story" is the PRD user-story group the case traces to. "Existing" means the path was verified in `osac-project/osac`.
**Proposed** means it does not exist yet and its command is a proposal. Tiers
use the policy's names: Unit, Component integration, Contract, E2E.

## Overview

18 cases: 3 written (TC-10, TC-16, TC-17), 3 partly written (TC-01, TC-12,
TC-15), 10 proposed (TC-02 to TC-09, TC-11 and TC-18)
and 2 not started (TC-13, TC-14). 16 are owned by [DEV] and 2 by [QE]. Priority
P0 is what must pass before the first release; P1 before the feature is
announced; P2 is hygiene.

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
| TC-01 | Before | Each of the 11 existing kinds returns pass, fail, unknown (forbidden read) and skipped correctly (Guard Rail 5) | Unit; engine against a fake Kubernetes client | `GOWORK=off go test ./pkg/check/` | 5 of 11 kinds written; the other six are tracked as OSAC-9072 and must land before release | Engine real; API simulated | [DEV] | P0 | Automated |
| TC-02 | Before | Value merging equals Helm's (chart defaults, `-f`, `--set`) so `when` and `requiredFor` agree | Unit with the real Helm binary as oracle | Proposed: `pkg/check/values_test.go` | Proposed | Helm real; no cluster | [DEV] | P1 | Automated |
| TC-03 | Before | The same fixture gives the same status in the Helm and Go engines (Guard Rail 2) | Component integration; real API server on Kind, both engines | Proposed: `GOWORK=off go build -o bin/osac-install ./cmd/osac-install`, then `uv run --script scripts/test-preflight-kind.py --context kind-<name> --go-binary bin/osac-install`; after each fixture the script runs `bin/osac-install check --chart charts/osac -n osac -o json` and compares statuses with the Helm report | Proposed | API and Helm real; prerequisites are stand-ins | [DEV] | P0 | Automated |
| TC-04 | Both | Every catalog entry that runs in the CLI has a Go implementation, a fixture and a documented RBAC rule | Unit; static check of the chart | Proposed: a check in `scripts/test-preflight-render.py`, run with `uv run --script scripts/test-preflight-render.py` | Proposed | None | [DEV] | P2 | Automated |
| TC-05 | Before | A missing required CRD fails, names the check id and its fix, exit `1` | Component integration; Kind | New case in the Kind suite | Proposed | As TC-03 | [DEV] | P0 | Automated |
| TC-06 | Before | External service (`endpoint-reachable`): a closed port fails naming host, port and cause; an untrusted, mismatched or expired certificate fails with its cause; a listener that accepts passes; no credential is sent | Component integration; Kind plus local listeners | New case in the Kind suite | Proposed | Probe real; targets simulated | [DEV] | P1 | Automated |
| TC-07 | After | A Deployment scaled to zero gives `not-ready`; a rollout inside grace gives `warn` and `degraded` (Guard Rail 6) | Component integration; Kind, pause-image workloads | New case in the Kind suite | Proposed | Real Deployment controller; OSAC images simulated | [DEV] | P0 | Automated |
| TC-08 | Both | `--probe-from cluster` creates, runs and deletes the Job; the report says `from: cluster`; after an interrupt or a kill the Job is gone after the deadline plus TTL; a run deletes stale Jobs but never the Job of a run still going, including a concurrent one | Component integration; Kind with the image loaded | Proposed: `docker build -t osac-install:test` from `osac-installer`, `kind load docker-image osac-install:test --name <name>`, then `uv run --script scripts/test-preflight-kind.py --context kind-<name> --case probe-job --probe-image osac-install:test` | Proposed | Job and image real | [DEV] | P1 | Automated |
| TC-09 | Both | A Secret with a sentinel value never appears in stdout, JSON or logs (Guard Rail 4) | Component integration; Kind | New case in the Kind suite | Proposed | Real API | [DEV] | P0 | Automated |
| TC-10 | Both | Output validates against `report.schema.json`, including `verdict` and `tier: external` | Contract; JSON schema validation | `GOWORK=off go test ./pkg/check/` (`schema_test.go`); `test-preflight-render.py` keeps validating the Helm reports | Written | None | [DEV] | P1 | Automated |
| TC-11 | Both | A pre-0.0.64 chart exits `2`; a 0.0.64 catalog without `phase` and `runs` still runs | Unit with fixture charts | Proposed: `pkg/check/compat_test.go` | Proposed | None | [DEV] | P1 | Automated |
| TC-12 | After | Exit codes: `0` for `ready` and `degraded`, `1` for `not-ready`, `2` when the run cannot complete; a partly `unknown` result gives `degraded` and exit `0` | Unit plus Kind | `GOWORK=off go test ./pkg/check/ ./cmd/osac-install/`; Kind case | Unit written; Kind proposed | As TC-01 | [DEV] | P0 | Automated |
| TC-13 | Both | The CaaS, VMaaS and BMaaS lanes pass pre-install and post-install checks with no false positives | E2E; deployed lanes | Proposed, `tests/e2e/` (OSAC-8938). Prerequisites: the lane's cluster, the release binary and the lane's chart and values file. Each lane runs `osac-install check --chart $CHART -n $NS -f $VALUES --phase pre-install` before its install and the same with `--phase post-install` after, and fails on exit `1` | Not started | Real deployments | [QE] | P1 | Automated in the lanes |
| TC-14 | Both | Disconnected: both phases run with no internet and a mirrored registry | E2E in a disconnected environment | Manual until a lane exists (OSAC-8939). Prerequisites: a host inside a disconnected network, a mirrored registry, and a directory holding `osac-install` and the chart `.tgz`. From that directory run `./osac-install check --chart ./osac-<version>.tgz -n osac --phase pre-install -o json`, then the same with `--phase post-install`, and keep both reports | Not started | Real | [QE] | P1 | Manual until a lane exists |
| TC-15 | Both | Completion: `--phase`, `-o`, `--color` and `--probe-from` complete statically; `--skip` lists the chart's check ids; an unreachable cluster gives no error and no delay beyond 2 s | Unit; Cobra completion functions | `GOWORK=off go test ./cmd/osac-install/`, modeled on `fulfillment-service/internal/cmd/cli/root_cmd_test.go` | Written, except the 2 s bound | Cobra real; cluster simulated | [DEV] | P2 | Automated |
| TC-16 | Before | The owned-Secrets list `osac-install` renders equals the Helm preflight context's, for several release names and Kafka on and off (Guard Rail 7); a chart without the template gives `ErrNoOwnedTemplate` | Unit; the real chart rendered offline | `GOWORK=off go test ./pkg/check/` (`chart_test.go`) | Written | Chart and Helm engine real; no cluster | [DEV] | P1 | Automated |
| TC-17 | Both | Output formats: `-o json` and `--json` work on every command and conflict with `-o text`; errors are JSON on stderr with `exitCode`; colors only on a terminal, never with `NO_COLOR` or `--color never`, forced by `--color always` | Unit | `GOWORK=off go test ./cmd/osac-install/` | Written | Cobra real | [DEV] | P2 | Automated |
| TC-18 | Both | Running the check twice leaves every resource unchanged, with and without `--probe-from cluster` | Component integration; Kind | New case in the Kind suite | Proposed | Real API and Job | [DEV] | P1 | Automated |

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
- **TC-04.** Steps: list the catalog entries whose `runs` contains `cli`; for each, look up the Go kind, the fixture and the RBAC rule in the install guide. Expected: none is missing, and a new entry without a fixture fails the check.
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
