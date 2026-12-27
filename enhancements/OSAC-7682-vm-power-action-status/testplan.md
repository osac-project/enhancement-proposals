# Testplan — OSAC-7682

## Overview

- **Feature:** OSAC-7682, Show progress and failures for VM start, stop and restart.
- **Total planned test cases:** 51, across 24 case IDs. Expanded groups are R1-05 (7), R1-07 (2), R1-08 (4), R1-09 (5), R2-01 (6), R2-03 (2), R4-01 (3), R4-02 (2), R5-01 (3), R5-02 (2), and R7-01 (2).
- **Requirements with planned cases:** 7 of 7 PRD requirement groups.
- **Interface changes with planned cases:** 6 of 6. No cases have been run. See the execution matrix and gaps below.

The PRD has no numbered requirements. R1 to R7 here group its scope and stories for tracing tests. IC identifiers refer to the `API and Access Changes` table in `design.md`.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-R1-01 | Accept, retain, and replace the report | IC-1 | critical |
| TC-R1-02 | Ignore late feedback for a replaced action | IC-2 | critical |
| TC-R1-03 | Write the marker with the power change | IC-3 | high |
| TC-R1-04 | List and describe the same report in CLI | IC-4 | high |
| TC-R1-05 | Show all report states beside power state | IC-4, IC-5, IC-6 | high |
| TC-R1-06 | Log acceptance only after persistence | IC-1 | high |
| TC-R1-07 | Invalidate a report on an accepted combined update | IC-1, IC-2 | critical |
| TC-R1-08 | Resolve a projected action without a matched reservation | IC-1, IC-2, IC-3 | critical |
| TC-R1-09 | Classify a strategy change with a replayed Restart timestamp | IC-1 | critical |
| TC-R2-01 | Classify matched job observations | IC-2 | high |
| TC-R2-02 | Log significant outcomes with safe action context | IC-2 | high |
| TC-R2-03 | Show retry and terminal failure in deployed VM Details | IC-1, IC-6 | high |
| TC-R3-01 | Keep acceptance and first work times across retries | IC-1 | high |
| TC-R3-02 | Refresh Details and measure age from acceptance | IC-6 | medium |
| TC-R4-01 | Confirm the observed Start or Stop outcome | IC-1, IC-4, IC-6 | critical |
| TC-R4-02 | Withhold completion when the target observation is missing | IC-2 | critical |
| TC-R5-01 | Bound the Restart snapshot lookup | IC-2 | critical |
| TC-R5-02 | Verify a Restart with a running replacement | IC-1, IC-2, IC-4, IC-6 | critical |
| TC-R5-03 | Retain the last verified Restart time | IC-1 | critical |
| TC-R5-04 | Verify Start, Stop, and Restart with a custom template | IC-1 | high |
| TC-R6-01 | Keep report visibility within existing VM permissions | IC-1 | critical |
| TC-R6-02 | Reject client writes to the report | IC-1 | critical |
| TC-R7-01 | Keep execution and retry rules unchanged | — | critical |
| TC-R7-02 | Read a legacy response with no report | IC-6 | medium |

## Test Cases

### R1: Latest accepted power action and result across interfaces

#### TC-R1-01: Accept, retain, and replace the report

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

1. Create an authorized VM with `Always`. Read the Create response, Get, and List. Supply private feedback that the VM is `Running`, without a power-action report, then Get and List again.
2. Use the existing API update to change the VM to `Halted`. Read the update response, then Get and List the VM.
3. Supply matched `FAILED` feedback. Repeat the same Stop update and make a separate non-power edit. Get the VM again.
4. Send an effective Start update. Get and List the VM again.
5. Seed two separate VMs with `run_strategy` missing from the stored spec and a retained final report. Update one VM's `spec.run_strategy` to `Always` and the other's to `Halted`, then Get both VMs.

##### Expected Results

- The Create response and reads before Stop contain neither `power_action` nor `last_verified_restart_at`, including after the VM becomes `Running`. Creation does not produce a Start or Created action.
- The Stop response and reads contain `STOP`, `WAITING`, and the same `accepted_at`, separate from power state. `last_verified_restart_at` remains absent through these Start and Stop actions.
- The no-op and non-power edit retain `STOP`, `FAILED`, and its timestamps and explanation.
- The new response contains `START`, `WAITING`, and its new `accepted_at`. The prior failure text and finish time are absent.
- For the first separate VM, Update and Get return `Always` and a new `START`, `WAITING` report with a new `accepted_at`; the retained report is replaced.
- For the second separate VM, Update and Get return `Halted` and a new `STOP`, `WAITING` report with a new `accepted_at`; the retained report is replaced.

#### TC-R1-02: Ignore late feedback for a replaced action

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Component integration | Fulfillment [DEV] | critical | automated |
| IC-2 | Component integration (Envtest) | Operator [DEV] | critical | automated |

##### Steps

1. Read the VM for Stop feedback, then accept Start before sending that feedback. 2. Retry the old feedback after the version conflict and read the VM again.

##### Expected Results

The stale write returns `Aborted`. The re-read causes the sender to discard the old observation and Get preserves `START`, `WAITING`.

**Rejected Start and Restart:** Start with `Halted` and a retained `STOP/COMPLETED` report. Submit `Always` and a new pending restart timestamp in the same Update.

**Expected:** Update returns `FailedPrecondition`. Get returns the unchanged spec and report. The stored action ID stays unchanged.

**Stop withdraws a Restart:** On a VM with `Always`, accept Restart but leave it pending. Submit Stop with a mask selecting only `spec.run_strategy`. Let the sender of the old Restart feedback read the VM after Stop is accepted.

**Expected:** Update and Get show `Halted`, no `restart_requested_at`, and a new `STOP/WAITING` report. The stored action ID changes. The sender discards the old Restart observation and the Stop report stays unchanged.

#### TC-R1-03: Write the marker with the power change

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Component integration | Fulfillment [DEV] | high | automated |
| IC-3 | Component integration (Envtest) | Operator [DEV] | high | automated |

##### Steps

1. Start with a running VM and accept Stop in Fulfillment. Change the instance type before the controller writes `Halted` to the hub.
2. Observe the hub patch, reconcile again with no change, and inspect the marker and the first operator reservation. Then supply matched job success and evidence that the VM stopped.

##### Expected Results

- The hub patch includes `Halted`, the new size, and the accepted Stop ID and kind. The resize does not replace the waiting power report.
- The no-op reconcile preserves the marker and its action ID.
- The operator binds the Stop to the job that applies both settings. The report becomes `COMPLETED` after the VM outcome is verified.

#### TC-R1-04: List and describe the same report in CLI

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | CLI [DEV] | high | automated |

##### Steps

1. Return a VM with power state `Running`, a failed Restart report with known timestamps and a safe message, and a retained `last_verified_restart_at` from an earlier successful Restart. Also return a `Running` VM with neither status field set.
2. Read both through CLI table, JSON, YAML, and Describe output. Parse JSON and YAML to check field presence as well as values.

##### Expected Results

- The table displays `Running` separately from `Restart: Failed`. There is no action label for the VM with no report.
- For the first VM, JSON and YAML contain the same action, state, timings, message, and retained verified restart time as the API. Describe shows those facts without presenting a provider diagnostic.
- For the second VM, JSON and YAML omit both `power_action` and `last_verified_restart_at`; neither key has a `null` value or an empty object.

#### TC-R1-05: Show all report states beside power state

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4, IC-5, IC-6 | Unit | CLI [DEV] | high | automated |
| IC-4, IC-5, IC-6 | Unit | UI [DEV] | high | automated |

##### Steps

Render the VM list, VM Details, CLI Get, and CLI Describe with a fixed VM power state and each of `WAITING`, `IN_PROGRESS`, `RETRYING`, `FAILED`, `COMPLETED`, `UNVERIFIED`, and an absent action report.

##### Expected Results

Each surface shows the matching action label beside the independent VM state. `UNVERIFIED` says the outcome was not verified and shows the safe reason on detail surfaces. An absent report produces no action label.

#### TC-R1-06: Log acceptance only after persistence

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | high | automated |

**Tier and owner:** Component integration, Fulfillment [DEV]. Covers the design's Observability section through the existing server/PostgreSQL suite.

##### Steps

1. Capture Fulfillment's existing logger. On a committed VM with `Always`, submit an effective Stop using the suite's transaction manager. Inspect power-action logs before committing the update, then commit and read the VM in a fresh transaction. Compare the log's action ID with the private stored ID.
2. On a separate VM, submit the same effective update but roll back its transaction. Read that VM in a fresh transaction and inspect the captured logs.
3. Repeat the committed Stop as a no-op and make a separate non-power edit. Inspect the power-action logs again.

##### Expected Results

- No acceptance record appears before commit. After commit, the record contains the persisted VM ID, action ID, `STOP`, and `WAITING`.
- The rolled-back update leaves the stored spec and report unchanged and produces no acceptance record.
- The no-op and non-power edit produce no new acceptance record.

#### TC-R1-07: Invalidate a report on an accepted combined update

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

Start with an unset strategy and a retained Stop report. Run once with `RETRYING` and a retry stage, and once with `COMPLETED`. Submit `Always` and a new restart timestamp in one accepted Update. Inspect the saved ID and public report.

##### Expected Results

Both runs clear the old ID atomically. The unfinished report becomes `UNVERIFIED` with a safe explanation and no retry stage. The completed report retains its timestamps and result. Neither update records a classified action.

#### TC-R1-08: Resolve a projected action without a matched reservation

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-3 | Component integration (Envtest) | Operator [DEV] | critical | automated |

##### Steps

Control projection, provider reads, and the job engine for each row. Inspect feedback, job launches, and Get.

##### Expected Results

| Scenario | Expected result |
|---|---|
| Running with applied `Always`; accept Stop then Start before projecting either | Start completes from fresh evidence with no `started_at` and no new job. |
| Running when Start is projected while earlier Stop can still change VM state | Start cannot complete from the current running observation while that work remains. |
| Clear Start strategy before reservation | Start becomes `UNVERIFIED` without job feedback. |
| Older Restart advances the processed marker beyond the newer unbound Restart | Newer Restart becomes `UNVERIFIED`; verified restart time is retained. |

#### TC-R1-09: Classify a strategy change with a replayed Restart timestamp

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

Seed a processed Restart marker, a retained report, and a saved action ID. Submit an Update with a mask containing the replayed timestamp and, for the strategy-change rows, the new strategy. Read the persisted action ID and the report returned by Update and Get.

##### Expected Results

| Strategy change | Submitted timestamp at hub precision | Report |
|---|---|---|
| `Halted` → `Always` | Equal to marker | New ID, `START/WAITING` |
| `Halted` → `Always` | Older than marker | New ID, `START/WAITING` |
| `Always` → `Halted` | Equal to marker | New ID, `STOP/WAITING` |
| `Always` → `Halted` | Older than marker | New ID, `STOP/WAITING` |
| No strategy change | Older than marker | Retained report and ID unchanged |

No row creates a Restart report or changes the processed marker or verified restart time.

### R2: Distinguish waiting, work, retries, and final failure with safe explanations

#### TC-R2-01: Classify matched job observations (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Component integration (Envtest) | Operator [DEV] | high | automated |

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

**Also check:** After a matched Stop completes, accept a separate resize and return a retryable failure for its job. The existing provisioning retry status still updates, but the retained Stop result and times stay unchanged.

#### TC-R2-02: Log significant outcomes with safe action context

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Component integration (Envtest) | Operator [DEV] | high | automated |

**Tier and owner:** Envtest, Operator [DEV]. Covers the design's Observability section with controlled AAP and VM observations, not live provider execution or log storage.

##### Steps

1. Capture the operator's existing logger. For a matched Stop, supply a retryable timeout followed by final failure. Inspect the new power-action records after each transition. Put distinctive fake credential and provider-output strings in the failure fixtures, and a separate marker in a non-allowlisted resource field.
2. On a second VM with a matched Start and a saved `Stopped` observation, supply job success without the required running evidence, then supply valid running evidence. Inspect the records for `UNVERIFIED` and `COMPLETED`.
3. After each transition in both sequences, reconcile twice more with unchanged observations and compare the power-action records.

##### Expected Results

- The records identify `RETRYING`, `FAILED`, `UNVERIFIED`, and `COMPLETED` as those outcomes are recorded. Each contains the matching VM ID, action ID, and action kind. Records for the two actions are not mixed.
- When a safe reason is available, the record includes it. Timeout uses `The power action attempt timed out.` The unverified record identifies the missing evidence without claiming success or failure.
- None of the new power-action records contains the fake credentials, raw provider-output strings, or resource-payload marker.
- Unchanged reconciliations add no power-action records.

#### TC-R2-03: Show retry and terminal failure in deployed VM Details

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-6 | E2E | VMaaS [QE] | high | automated |

**Prerequisite:** Use an isolated deployed VMaaS environment. Adapt the [OSAC-7812 deployed retry fixture](https://github.com/osac-project/osac/blob/main/tests/e2e/vmaas/regression/provisioning/test_compute_instance_retry_status.py) to fault only the matched Restart attempts for one test VM. Use fail-once for the retry case and add a fail-always variant for terminal failure. Remove the fault control before cleaning up the VM.

##### Steps

1. For each variant, create a running VM, submit Restart from VM Details, and record the accepted timestamp from Get.
2. For fail-once, fail the first matched attempt before changing the VM. Hold the next attempt until Get and VM Details show retry, then release it.
3. For fail-always, fail matched attempts until the existing retry policy reaches final failure. Poll Get and VM Details within the suite's bounded wait for the configured retry policy.

##### Expected Results

| Variant | Get and VM Details |
|---|---|
| Fail-once | Both show `RETRYING` for the accepted Restart before the held attempt is released. |
| Fail-always | Both show `FAILED` for the accepted Restart, include a safe explanation when available, and preserve the last verified restart time. |

Details shows VM power state separately in both variants.

### R3: Outstanding age and timestamps

#### TC-R3-01: Keep acceptance and first work times across retries

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | high | automated |

##### Steps

1. Use a controlled clock for acceptance and the first matched job start. Read the report after each.
2. Return retry backoff, then a later job start with a different time. Read the report after each and after an unchanged poll.
3. Return an observed finish. Get the report again.

##### Expected Results

- `accepted_at` is the initial server time, and `started_at` is the first matched start. Neither resets on retry.
- `updated_at` advances as published facts change but stays equal across unchanged polls. `finished_at` is absent before the final result and is set when OSAC records it.

#### TC-R3-02: Refresh Details and measure age from acceptance

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-6 | Unit | UI [DEV] | medium | automated |

##### Steps

1. Open a foreground Details view. Use the production query interval and a controlled clock. Serve a `WAITING` report accepted 60 seconds before the first read.
2. Serve `RETRYING` on the next Get, with an intervening `started_at`. Advance one 10-second query interval and settle the request. Do not trigger a mutation, focus, or remount.

##### Expected Results

- The top summary shows `Waiting`, then `Retrying` with the unchanged VM state. The latter appears after the interval and response, with no manual refresh.
- The outstanding age increases from 60 to 70 seconds. It does not reset to the retry or work start. The Details text identifies the timestamps and safe reason without relying on color.

### R4: Observed Start and Stop completion

#### TC-R4-01: Confirm the observed Start or Stop outcome (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-4, IC-6 | E2E | VMaaS [QE] | critical | automated |

##### Steps

1. In the browser lifecycle test, start from `{pre-action state}` and use the `{action}` button once. Observe the accepted-request toast. Read Details and Get until the requested power state and terminal report are visible. Use the existing three-minute bound per action. Do not assert an intermediate label.
2. In the CLI lifecycle test, read the KubeVirt VM before the action. Confirm `{pre-action state}` and record the VM's `metadata.uid`. Submit the matching `run_strategy` change with `osac edit`. Poll Get with the suite's five-second delay and 60-attempt limit.
3. When Get first reports `COMPLETED` for that action in the CLI test, read the VM and its instances from KubeVirt. If the provider observations are incomplete, re-read within the same per-action polling window. Use an isolated VM and require the same action acceptance time and VM UID throughout. Fail at the existing bound if the evidence is missing.

##### Expected Results

In the browser test, Details and Get agree. In both tests, Get reports the action kind and VM state below, a `COMPLETED` report, and a `finished_at` at or after `accepted_at`. In the CLI test, the KubeVirt VM UID is the same before and after the action.

| Action | Pre-action state | Get result | KubeVirt evidence at completion |
|---|---|---|---|
| Start | `Stopped` | `START`, VM state `Running` | VM status `Running`, strategy `Always`, and a VMI in phase `Running` whose owner UID matches the VM UID. |
| Stop | `Running` | `STOP`, VM state `Stopped` | VM status `Stopped`, strategy `Halted`, and no active VMI owned by that VM. A failed Kubernetes read does not count as absence. |
| Stop | `Paused` | `STOP`, VM state `Stopped` | VM status `Stopped`, strategy `Halted`, and no active VMI owned by that VM. A failed Kubernetes read does not count as absence. |

#### TC-R4-02: Withhold completion when the target observation is missing

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Component integration (Envtest) | Operator [DEV] | critical | automated |

##### Steps

1. Start with a VM observed as `Running`. 2. Give its matched Stop job a successful result. Observe the same VM UID with strategy `Halted` and status `Stopped`, and use two controlled VMI reads in separate runs. Return an owned VMI that is still starting in one run and a target API read error in the other. 3. Reconcile and inspect the feedback report.

##### Expected Results

The report is `UNVERIFIED` with no `finished_at`. It does not report `COMPLETED` or `FAILED` from that input.

### R5: Verified Restart outcome and restart time

#### TC-R5-01: Bound the Restart snapshot lookup (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Component integration (Envtest) | Operator [DEV] | critical | automated |

##### Steps

1. Start with a waiting Restart and no verified restart time. Use a controlled clock and return `{snapshot reads}` from the target VM API double before the first matched launch.
2. Observe the launch at the AAP boundary. Return matched job success and an observation of the same VM owning a new `Running` VMI.
3. Read the power-action feedback and compare it with the lookup and launch observations.

##### Expected Results

| Snapshot reads | Lookup and launch | Expected report |
|---|---|---|
| Temporary error, then owned `Running` VMI not being deleted | Retry the lookup once. Launch the existing job once. | `RESTART`, `COMPLETED` once the old VMI is replaced. Set the verified time from the observed outcome. |
| Both reads time out | Each read gets at most five seconds. The lookup ends within ten seconds and the job launches once as usual. | `RESTART`, `UNVERIFIED`, no `finished_at`, and no verified time, even if the legacy marker advances. |
| Successful read finds no VMI | Do not retry the lookup. Launch the existing job once. | `RESTART`, `UNVERIFIED`. The new running instance and processed marker do not prove a power cycle. |

#### TC-R5-02: Verify a Restart with a running replacement

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-4, IC-6 | Component integration (Envtest) | Operator [DEV] | critical | automated |
| IC-1, IC-2, IC-4, IC-6 | E2E | VMaaS [QE] | critical | automated |

##### Steps

1. In the deployed CLI lifecycle test, record the VM UID and its owned `Running` VMI UID. Submit one Restart with the existing CLI path.
2. Read Get for the terminal report. When Get reports `COMPLETED`, read the VM and VMI in KubeVirt. Check the CLI's verified time against Get.
3. In the browser lifecycle test, submit Restart from Details and check that Details and Get agree. Keep the existing three-minute wait for the browser flow.
4. In an operator integration variant, reload the persisted predecessor snapshot after an operator restart. Deliver no predecessor deletion event. Return matched job success and a fresh read of a different, non-deleting `Running` VMI at the same key with the saved VM UID as controller owner.

##### Expected Results

- Get reports `RESTART`, `COMPLETED`, and a verified time at or after acceptance. The legacy marker still identifies the processed request.
- In the CLI test, the VM UID is unchanged. The VM owns a `Running` VMI with a different UID from the one recorded before Restart.
- CLI Describe and VM Details show the verified time from Get and describe the observed power cycle.
- In the recovery variant, feedback reports `COMPLETED` and sets the verified time from the fresh read.

#### TC-R5-03: Retain the last verified Restart time

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

1. Submit Restart and supply verified completion feedback at a known observation time `T1`, distinct from the request timestamp. Read Get.
2. Accept another Restart. Read Get while it is `WAITING`, then supply matched `FAILED` feedback and read Get again.
3. Accept a third Restart and supply matched `UNVERIFIED` feedback. Read Get again.
4. Accept a fourth Restart and supply verified completion feedback at an observation time `T2` later than `T1` and distinct from that request's timestamp. Read Get before and after completion.
5. Accept Stop, supply verified completion, then accept Start and supply verified completion. Read Get after each acceptance and completion.

##### Expected Results

- The first Get returns `COMPLETED` and `last_verified_restart_at` equal to `T1`, not the request timestamp.
- The pending, failed, and unverified Restarts leave the verified time at `T1` while showing the latest action status.
- The fourth Restart retains `T1` while pending and replaces it with `T2` only on verified completion.
- The later Stop and Start reports replace the latest action report but leave `last_verified_restart_at` equal to `T2`.

#### TC-R5-04: Verify Start, Stop, and Restart with a custom template

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | E2E | VMaaS [QE] | high | automated |

##### Steps

1. In an isolated deployed VMaaS environment, use the [OSAC-7812 suite's template registration and cleanup pattern](https://github.com/osac-project/osac/blob/main/tests/e2e/vmaas/regression/provisioning/test_compute_instance_retry_status.py). Register a custom template that honors `Always` and `Halted`, produces an owned VMI at the VM's namespace and name, and runs without the retry fault role.
2. Create a stopped VM from the custom template. Record its VM UID and initial verified restart time. Submit Start and then Stop, waiting for each action report before issuing the next. Compare each report in Get with KubeVirt evidence within the existing action polling bound.
3. Start the VM again. Record its running VMI UID before submitting Restart. Poll Get and read the VM and VMI within the same per-action bound. Delete the test VM before cleaning up the template.

##### Expected Results

- Start reports `COMPLETED` with the same VM UID and an owned running VMI. Stop reports `COMPLETED` with the same VM UID, `Halted` strategy, and either no VMI at the canonical key or an owned terminal VMI. The verified restart time stays unchanged through the Start and Stop actions.
- Restart reports `COMPLETED` with the same VM UID and a different, non-deleting running VMI owned by that VM at the canonical key. The verified restart time is set from the replacement observation and is at or after acceptance.

### R6: Existing permissions and system-only status

#### TC-R6-01: Keep report visibility within existing VM permissions

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

1. Read a VM with a report using an identity with existing VM read permission.
2. Use an identity from a different tenant with no access to the VM for Get and List.

##### Expected Results

- The authorized reader gets the report and no action identifier or provider diagnostic.
- Get returns `NotFound` for the unauthorized identity. List does not include the VM or its report.

#### TC-R6-02: Reject client writes to the report

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | Fulfillment [DEV] | critical | automated |

##### Steps

Start with a VM that has a report and a verified restart time. With explicit public Update masks, try to write a fabricated `status.power_action` and, in a separate request, a different `status.last_verified_restart_at`. Read the VM again.

##### Expected Results

Both writes return `InvalidArgument`. The stored report and verified restart time are unchanged.

**Existing deployed permissions check for TC-R6-01 and TC-R6-02:** See `docs/testing/fulfillment-service.md:67` in the OSAC repo. The deployed case checks authenticated Get and List, cross-tenant hiding, and rejection of public writes to provisioning failure status. It does not exercise the new power-action fields. The two planned cases above check those fields with simulated caller permissions.

### R7: No change to work, retry policy, or compatibility

#### TC-R7-01: Keep execution and retry rules unchanged

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| — | Unit | Operator [DEV] | critical | automated |
| — | Component integration (Envtest) | Operator [DEV] | critical | automated |
| — | E2E | VMaaS [QE] | critical | automated |

##### Steps

1. Run the controller twice with equivalent hub VMs and identical power intent. Seed the power-action annotation and `status.powerActionObservation` in only one run. Record the first request at the AAP client boundary.
2. Return the same retryable failure in both runs. Use the test clock to record the delay and capture the retry request.
3. Request deletion after the provisioning attempt ends. Capture the delete request and read the hub object while deletion is still in progress.

##### Expected Results

- For the first launch, retry, and delete, corresponding requests use the same template, labels, and inputs. Allow Kubernetes-generated metadata to differ between fixtures; it must still match each job's source VM. Neither run sends the power-action annotation or `status.powerActionObservation`. The VM spec, existing annotations, and legacy `lastRestartedAt` stay in the input.
- Building those requests does not remove the reporting fields from the hub object.
- Both runs use the same delay from failure to the next attempt. Reporting does not add a job or alter the captured VM phase or phase timestamp.

For the deployed variant, launch provision and delete for a test VM whose hub object carries both reporting fields. Use authorized read access to the AAP jobs in the deployed VMaaS test environment. Decode only the serialized hub-object input for the matched job and assert both reporting fields are absent and `lastRestartedAt` is preserved. Do not log job payloads. The environment must provide access to both jobs' inputs for this coverage.

#### TC-R7-02: Read a legacy response with no report

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-6 | Unit | UI [DEV] | medium | automated |

##### Steps

1. Open Details for a response with `Running` and a legacy restart marker but no `power_action`.

##### Expected Results

Details shows `Running` and the existing power buttons. It shows neither an action badge nor a verified restart time.

## Gaps

### Requirement Coverage Gaps

- **R4 and R5:** The main deployed checks use the built-in VM template. TC-R5-04 adds one representative compatible custom template under VMaaS QE ownership. Other custom templates remain outside deployed coverage. TC-R4-02 and TC-R5-01 use controlled observations to check that job success does not prove a power outcome when required evidence is missing.

### Interface Change Coverage Gaps

- All six interface changes have planned cases. The component harnesses do not by themselves prove live permission enforcement or provider outcomes. VMaaS QE owns TC-R2-03. Its deployed coverage requires adapting the OSAC-7812 fixture to matched Restart jobs and adding the terminal-failure variant. TC-R2-01 and TC-R5-01 use controlled provider responses.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 51 |
| Critical | 28 |
| High | 21 |
| Medium | 2 |
| Low | 0 |
| Automated | 51 |
| Manual | 0 |
| Requirements with test cases | 7 / 7 |
| Interface changes with test cases | 6 / 6 |

## Execution Matrix

Unit checks exercise code with controlled dependencies. Component integration checks component behavior, including the Envtest harness with a real Kubernetes API and simulated providers. E2E checks deployed boundaries.

Commands are planned for implementation. They select existing suites. None was run as part of the design. Paths and prerequisites below identify which part each suite can prove.

| Cases | Tier and owner | Suite to extend | Command and prerequisites | Real and simulated dependencies |
|---|---|---|---|---|
| R1-01, R1-02, R1-06, R1-07, R1-09, R3-01, R5-03, R6-01, R6-02 | Component integration, Fulfillment [DEV] | `fulfillment-service/internal/servers/compute_instances_server_test.go` | From `fulfillment-service/`, `ginkgo run --timeout 10m internal/servers`. Ginkgo and a container runtime for the PostgreSQL test container. | Real PostgreSQL and public/private server logic in process. R1-06 controls real transaction commit/rollback and captures the existing logger. Stubbed caller scopes and feedback inputs. No live identity provider or log collector. |
| R1-03 | Component integration, Fulfillment [DEV] | `fulfillment-service/internal/controllers/computeinstance/computeinstance_reconciler_function_test.go` | From `fulfillment-service/`, `go test ./internal/controllers/computeinstance`. | Real projection logic with test clients. Verifies the patch sent by Fulfillment, not deployment behavior. |
| R1-02, R1-03, R1-08, R2-01, R2-02, R4-02, R5-01, R5-02 (recovery) | Envtest, Operator [DEV] | `osac-operator/internal/controller/computeinstance_controller_test.go` and `computeinstance_feedback_controller_test.go` in the same directory | From `osac-operator/`, `make test`. Needs Envtest assets prepared by the target. | Real Kubernetes API server and etcd. Fake AAP, VM/VMI observations, and private Fulfillment client. R2-02 captures the existing logger; no live provider or log collector. PostgreSQL behavior is checked in the Fulfillment row. |
| R7-01 (job engine and retry schedule) | Unit, Operator [DEV] | `osac-operator/internal/networktask/engine_test.go` | From `osac-operator/`, `go test ./internal/networktask`. | Real job engine with a controlled clock, fake Kubernetes client, and fake AAP. Checks the delay and launch decisions, not live AAP. |
| R7-01 (ComputeInstance launch inputs) | Envtest, Operator [DEV] | `osac-operator/internal/controller/computeinstance_networking_test.go` | From `osac-operator/`, `make test`. Needs Envtest assets prepared by the target. | Real Kubernetes API server and etcd. Fake AAP records decoded provision and delete inputs at the client boundary. No live AAP or playbook execution. |
| R1-04, R1-05 | Unit, CLI [DEV] | `fulfillment-service/internal/cmd/cli/get/get_cmd_test.go`, `fulfillment-service/internal/cmd/cli/describe/computeinstance/describe_computeinstance_test.go`, and `fulfillment-service/internal/rendering/table_renderer_compute_instance_test.go` | From `fulfillment-service/`, `go test ./internal/cmd/cli/get ./internal/cmd/cli/describe/computeinstance ./internal/rendering`. | Real renderers and command paths with test VM data. No live API. |
| R1-05, R3-02, R7-02 | Unit, UI [DEV] | `osac-ui/libs/ui-components/src/components/vm/ListPage/VmTable.test.tsx` and `osac-ui/libs/ui-components/src/components/vm/VmDetailsPage.test.tsx` | From `osac-ui/`, `pnpm --filter @osac/app-frontend run test VmTable.test.tsx VmDetailsPage.test.tsx`. The refresh case needs the app's query options and a controlled clock. | Real UI components with mock Connect responses. No live gRPC, cluster, or browser deployment. |
| R4-01 (display), R5-02 (display) | E2E, VMaaS [QE] | `osac-ui/apps/e2e-tests/src/vmaas/lifecycle.vm.spec.ts` | From `osac-ui/`, `bash apps/e2e-tests/run_scripts/run-ui-e2e.sh --tag=full_vm_power`. Requires the deployed VMaaS flow setup, test identity, CLI access, and Chromium. | Real UI, Fulfillment, database, hub operator, AAP, and KubeVirt. The suite owns its test VM and checks the displayed and API results without direct KubeVirt reads. |
| R4-01 and R5-02 (VM and VMI evidence) | E2E, VMaaS [QE] | `tests/e2e/vmaas/sanity/test_compute_instance_instance_type.py` for Start/Stop and `tests/e2e/vmaas/sanity/test_compute_instance_restart.py` for Restart | From the repo root, `uv run pytest -n 0 tests/e2e/vmaas/sanity/`. Use the built-in VM template and each suite's deployed prerequisites, including metering for the existing Restart suite. The test runner needs read access to the hub and VM clusters. | Real CLI, Fulfillment, database, hub operator, AAP, and KubeVirt. The suite reads VM and VMI evidence for its own test VM. No browser or simulated provider data. |
| R7-01 (actual AAP inputs) | E2E, VMaaS [QE] | `tests/e2e/vmaas/sanity/test_compute_instance_restart.py` | From the repo root, `uv run pytest -n 0 tests/e2e/vmaas/sanity/test_compute_instance_restart.py` with the deployed prerequisites and provision and delete job-input read access. | Real operator and AAP job inputs. |
| R2-03 | E2E, VMaaS [QE] | `osac-ui/apps/e2e-tests/src/vmaas/lifecycle.vm.spec.ts` | Extend the deployed VM power-action browser flow with the OSAC-7812 fixture adapted to Restart and a fail-always variant. | Real browser, Fulfillment, operator, AAP, and KubeVirt. A test-scoped fixture controls the matched AAP attempts. |
| R5-04 | E2E, VMaaS [QE] | `tests/e2e/vmaas/sanity/test_compute_instance_restart.py` for lifecycle assertions, with template setup adapted from `tests/e2e/vmaas/regression/provisioning/test_compute_instance_retry_status.py` | From the repo root, run the deployed VMaaS sanity suite with custom-template registration and KubeVirt read access. | Real Fulfillment, operator, AAP, and KubeVirt with a QE-registered compatible custom template. |
