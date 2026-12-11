# Testplan — OSAC-7682

## Overview

- **Feature:** OSAC-7682, Show progress and failures for VM start, stop and restart.
- **Total planned test cases:** 21, including parameterized rows.
- **Requirements with planned cases:** 7 of 7 PRD requirement groups. Restart verification is **partially covered**, not delivered by this design.
- **Interface changes with planned cases:** 6 of 6. No cases have been run. See the execution matrix and gaps below.

The PRD has no numbered requirements. R1 to R7 here group its scope and stories for tracing tests. IC identifiers refer to the `API and Access Changes` table in `03-design.md`.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-R1-01 | Accept, retain, and replace the report | IC-1 | critical |
| TC-R1-02 | Ignore late feedback for a replaced action | IC-2 | critical |
| TC-R1-03 | Write the marker with the power change | IC-3 | high |
| TC-R1-04 | List and describe the same report in CLI | IC-4 | high |
| TC-R1-05 | Show pending and failed actions beside power state | IC-5 | high |
| TC-R2-01 | Classify matched job observations | IC-2 | high |
| TC-R3-01 | Keep acceptance and first work times across retries | IC-1 | high |
| TC-R3-02 | Refresh Details and measure age from acceptance | IC-6 | medium |
| TC-R4-01 | Confirm the observed Start or Stop outcome | IC-6 | critical |
| TC-R4-02 | Withhold completion when the target observation is missing | IC-2 | critical |
| TC-R5-01 | Do not present a processed Restart as verified | IC-6 | critical |
| TC-R6-01 | Keep report visibility within existing VM permissions | IC-1 | critical |
| TC-R6-02 | Reject client writes to the report | IC-1 | critical |
| TC-R7-01 | Keep execution and retry rules unchanged | — | critical |
| TC-R7-02 | Read a legacy response with no report | IC-6 | medium |

## Test Cases

### R1: Latest accepted power action and result across interfaces

#### TC-R1-01: Accept, retain, and replace the report

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps

1. Use the existing API update to change an authorized VM from `Always` to `Halted`. Read the update response, then Get and List the VM.
2. Supply matched `FAILED` feedback. Repeat the same Stop update and make a separate non-power edit. Get the VM again.
3. Send an effective Start update. Get and List the VM again.

##### Expected Results

- The initial response and reads contain `STOP`, `WAITING`, and the same `accepted_at`, separate from power state.
- The no-op and non-power edit retain `STOP`, `FAILED`, and its timestamps and explanation.
- The new response contains `START`, `WAITING`, and its new `accepted_at`. The prior failure text and finish time are absent.

#### TC-R1-02: Ignore late feedback for a replaced action

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

**Steps:** 1. Read the VM for Stop feedback, then accept Start before sending that feedback. 2. Retry the old feedback after the version conflict and read the VM again.
**Expected:** The stale write returns `Aborted`. The re-read causes the sender to discard the old observation and Get preserves `START`, `WAITING`.

#### TC-R1-03: Write the marker with the power change

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

##### Steps

1. Start with an existing hub VM CR and accept Stop in Fulfillment. Observe the resource sent to the Kubernetes API by the Fulfillment controller.
2. Change the desired spec again without a new power action. Observe the next hub write and read the public report.

##### Expected Results

- The write that changes `spec.runStrategy` to `Halted` includes the marker for that accepted Stop and the hash of that spec.
- The unrelated spec change does not rebind the Stop to a new spec or replace its public report.

#### TC-R1-04: List and describe the same report in CLI

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

##### Steps

1. Return a VM with power state `Running` and a failed Restart report with known timestamps and a safe message. Also return a VM without a report.
2. Read both through CLI table, JSON, YAML, and Describe output.

##### Expected Results

- The table displays `Running` separately from `Restart: Failed`. There is no action label for the VM with no report.
- JSON and YAML contain the same action, state, timings, and message as the API. Describe shows those facts without presenting a provider diagnostic.

#### TC-R1-05: Show pending and failed actions beside power state

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | automated |

**Steps:** 1. Open the VM list with fixtures for a waiting Start on `Stopped`, a failed Restart on `Running`, and a `Stopped` VM with no report.
**Expected:** The rows respectively show `Start: Waiting`, `Restart: Failed`, and no action label. Each row still shows its power state.

### R2: Distinguish waiting, work, retries, and final failure with safe explanations

#### TC-R2-01: Classify matched job observations (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

##### Steps

1. Begin with a VM with a waiting action and a matched attempt. Supply `{job observation}` to the existing job poll and reconciliation.
2. Read the operator's feedback result for that action. Use a provider diagnostic with a distinctive private string in the failed-attempt fixtures.

##### Expected Results

| Job observation | Expected report |
|---|---|
| First job `waiting`, local entry `Running` | `WAITING`. `started_at` absent. |
| First job `running` with a start timestamp | `IN_PROGRESS`. `started_at` equals that timestamp. |
| Matched timeout and engine backoff | `RETRYING`, stage `SCHEDULED`. `The power action attempt timed out.` No provider diagnostic. |
| Matched retry confirmed, next job `running` | `RETRYING`, stage `RUNNING`. Retains the safe failure explanation. |
| Matched retry confirmed, next job state unavailable | `RETRYING` with no `retry_stage`. No claim that the retry has started. |
| Matched failure and engine terminal decision | `FAILED` with `finished_at` and a fixed safe explanation. No provider diagnostic. |

### R3: Outstanding age and timestamps

#### TC-R3-01: Keep acceptance and first work times across retries

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

##### Steps

1. Use a controlled clock for acceptance and the first matched job start. Read the report after each.
2. Return retry backoff, then a later job start with a different time. Read the report after each and after an unchanged poll.
3. Return an observed finish. Get the report again.

##### Expected Results

- `accepted_at` is the initial server time, and `started_at` is the first matched start. Neither resets on retry.
- `updated_at` advances as published facts change but stays equal across unchanged polls. `finished_at` is absent before the final result and is set when OSAC records it.

#### TC-R3-02: Refresh Details and measure age from acceptance

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | medium | automated |

##### Steps

1. Open a foreground Details view. Use the production query interval and a controlled clock. Serve a `WAITING` report accepted 60 seconds before the first read.
2. Serve `RETRYING` on the next Get, with an intervening `started_at`. Advance one 10-second query interval and settle the request. Do not trigger a mutation, focus, or remount.

##### Expected Results

- The top summary shows `Waiting`, then `Retrying` with the unchanged VM state. The latter appears after the interval and response, with no manual refresh.
- The outstanding age increases from 60 to 70 seconds. It does not reset to the retry or work start. The Details text identifies the timestamps and safe reason without relying on color.

### R4: Observed Start and Stop completion

#### TC-R4-01: Confirm the observed Start or Stop outcome (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | critical | automated |

##### Steps

1. In the deployed VM lifecycle journey, start from `{pre-action state}` and use the `{action}` button once. Observe the existing accepted-request toast.
2. Read Details and the public report until the requested power state and terminal report are visible. Use the existing three-minute lifecycle bound per action. Do not assert an intermediate label.

##### Expected Results

| Action | Pre-action state | Expected result |
|---|---|---|
| Start | `Stopped` | Details and Get report `START`, `COMPLETED`, and VM state `Running`. The report has a finish time at or after acceptance. |
| Stop | `Running` | Details and Get report `STOP`, `COMPLETED`, and VM state `Stopped`. The report has a finish time at or after acceptance. |

#### TC-R4-02: Withhold completion when the target observation is missing

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

**Steps:** 1. Give a matched Stop job a successful result and an observed `Halted` strategy while the VM still has an active VMI. 2. Reconcile and inspect the feedback report.
**Expected:** The report is `UNVERIFIED` with no `finished_at`. It does not report `COMPLETED` or `FAILED` from that input.

### R5: Verified Restart outcome and restart time

#### TC-R5-01: Do not present a processed Restart as verified

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | critical | automated |

##### Steps

1. In the deployed lifecycle journey, submit Restart on a running VM and wait for the legacy processed-restart marker to advance using the existing three-minute wait.
2. Read Details and Get after work has ended. Compare the report with the legacy marker.

##### Expected Results

- The VM returns to `Running`. The last processed marker still advances on the existing API path.
- Get and Details show `Restart: Outcome not verified`. Neither reports `COMPLETED`, a verified finish time, or a verified restart date from the legacy marker.

### R6: Existing permissions and system-only status

#### TC-R6-01: Keep report visibility within existing VM permissions

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps

1. Read a VM with a report using an identity with existing VM read permission.
2. Use an identity from a different tenant with no access to the VM for Get and List.

##### Expected Results

- The authorized reader gets the report and no action identifier or provider diagnostic.
- Get returns `NotFound` for the unauthorized identity. List does not include the VM or its report.

#### TC-R6-02: Reject client writes to the report

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** 1. Use the public Update RPC with `status.power_action` in its update mask and a fabricated `COMPLETED` result. 2. Read the VM again.
**Expected:** Update returns `InvalidArgument` for an output-only field, and the stored report is unchanged.

### R7: No change to work, retry policy, or compatibility

#### TC-R7-01: Keep execution and retry rules unchanged

| Interface Change | Priority | Automation |
|---|---|---|
| — | critical | automated |

##### Steps

1. Run the controller with identical VM power intent and a controlled AAP endpoint, once without and once with the reporting marker and new status fields.
2. Return the same retryable failure for both runs. Use the test clock to observe the launch schedule and request payload at the AAP client boundary.

##### Expected Results

- Both runs send the same template, labels, and execution inputs for the same initial attempt. No reporting fields reach the job.
- Both runs launch the next attempt at the same point in the existing retry schedule. Reporting does not add a job or alter the captured VM phase or phase timestamp.

#### TC-R7-02: Read a legacy response with no report

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | medium | automated |

**Steps:** 1. Open Details for a response with `Running` and a legacy restart marker but no `power_action`.
**Expected:** Details shows `Running` and the existing power buttons. It shows neither an action badge nor a verified restart time.

## Gaps

### Requirement Coverage Gaps

- **R5:** TC-R5-01 checks the safe absence of a verified result, not successful Restart verification or retention of a verified time. The existing workflow does not link a replacement VMI to the accepted Restart. A later design needs that evidence and a test that a newer failure preserves a previous verified time. No separate follow-up issue has been assigned.
- **R1 and R4:** The report does not guess when one update changes both power signals or the operator lacks the VM observation. TC-R4-02 checks that a successful Stop job without a stopped VM does not become a false completion or final failure. There is no new timeout for that case. Confirm observation availability before treating TC-R4-01 as feasible on additional templates.

### Interface Change Coverage Gaps

- All six interface changes have planned cases. The component harnesses below do not by themselves prove live permission enforcement or restart verification. Deployed negative retry coverage is not planned because the existing workflow offers no deterministic fault control for that journey. TC-R2-01 uses controlled provider responses.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 21 |
| Critical | 9 |
| High | 10 |
| Medium | 2 |
| Low | 0 |
| Automated | 21 |
| Manual | 0 |
| Requirements with test cases | 7 / 7, R5 partial |
| Interface changes with test cases | 6 / 6 |

## Execution Matrix

Commands are planned for implementation. They select existing suites. None was run as part of the design. Paths and prerequisites below identify which part each suite can prove.

| Cases | Tier and owner | Suite to extend | Command and prerequisites | Real and simulated dependencies |
|---|---|---|---|---|
| R1-01, R1-02, R3-01, R6-01, R6-02 | Component integration, Fulfillment [DEV] | `fulfillment-service/internal/servers/compute_instances_server_test.go` | From `fulfillment-service/`, `ginkgo run --timeout 10m internal/servers`. Ginkgo and a container runtime for the PostgreSQL test container. | Real PostgreSQL and public/private server logic in process. Stubbed caller scopes and feedback inputs. Not a live identity-provider check. |
| R1-03 | Contract, Fulfillment [DEV] | `fulfillment-service/internal/controllers/computeinstance/computeinstance_reconciler_function_test.go` | From `fulfillment-service/`, `go test ./internal/controllers/computeinstance`. | Real projection logic with test clients. Verifies the patch sent by Fulfillment, not deployment behavior. |
| R1-02, R2-01, R4-02 | Envtest, Operator [DEV] | `osac-operator/internal/controller/computeinstance_controller_test.go` and `computeinstance_feedback_controller_test.go` in the same directory | From `osac-operator/`, `make test`. Needs Envtest assets prepared by the target. | Real Kubernetes API server and etcd. Fake AAP, VM/VMI observations, and private Fulfillment client. PostgreSQL behavior is checked in the Fulfillment row. |
| R7-01 | Contract, Operator [DEV] | `osac-operator/internal/networktask/engine_test.go` plus the ComputeInstance caller suite above | From `osac-operator/`, `go test ./internal/networktask` and the Envtest target above for the caller. | Real job engine and ComputeInstance request construction. Fake AAP and controlled retry clock. Confirms wire input and scheduled attempts, not AAP internals. |
| R1-04 | Unit, CLI [DEV] | `fulfillment-service/internal/cmd/cli/get/get_cmd_test.go`, `fulfillment-service/internal/cmd/cli/describe/computeinstance/describe_computeinstance_test.go`, and `fulfillment-service/internal/rendering/table_renderer_compute_instance_test.go` | From `fulfillment-service/`, `go test ./internal/cmd/cli/get ./internal/cmd/cli/describe/computeinstance ./internal/rendering`. | Real renderers and command paths with test VM data. No live API. |
| R1-05, R3-02, R7-02 | Unit, UI [DEV] | `osac-ui/libs/ui-components/src/components/vm/ListPage/VmTable.test.tsx` and `osac-ui/libs/ui-components/src/components/vm/VmDetailsPage.test.tsx` | From `osac-ui/`, `pnpm --filter @osac/app-frontend run test VmTable.test.tsx VmDetailsPage.test.tsx`. The refresh case needs the app's query options and a controlled clock. | Real UI components with mock Connect responses. No live gRPC, cluster, or browser deployment. |
| R4-01, R5-01 | E2E, VMaaS [QE] | `osac-ui/apps/e2e-tests/src/vmaas/lifecycle.vm.spec.ts` | From `osac-ui/`, `bash apps/e2e-tests/run_scripts/run-ui-e2e.sh --tag=vmaas_full_happy_basic`. Requires the deployed VMaaS flow setup, test identity, CLI access, and Chromium. | Real UI, Fulfillment, database, hub operator, AAP, and KubeVirt. The existing VM lifecycle suite owns its test VM. |
