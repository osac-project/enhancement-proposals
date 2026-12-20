# Testplan: OSAC-7158

## Overview

- **Design:** `design.md` in this directory.
- **Requirements:** [Merged PRD #466](https://github.com/osac-project/enhancement-proposals/pull/466) at `7068dedd8`. FR-1 through FR-6 refer to the requirement crosswalk below, not bullet positions.
- **Code baseline:** OSAC upstream `main` at `bee6d9812`. The OSAC-6008 API, CLI, checkpoint and feedback tests already exist. Reuse them and the current fixtures, including their explicit tenant scope for catalog and InstanceType references. The new configuration assertions below are planned.
- **Contract:** Public List/Get return compute and External IP operations and retained results in `status.configuration.operations`, independently of `Provisioned` and `last_provisioning_failure`. Fields 5 and 14 remain `external_ip_address` and `interfaces`. An accepted request replaces a finished result of its own kind, not a different kind's result or an independent current operation. Updating an operation does not erase an unrelated provisioning retry.
- **Planned coverage:** 89 cases across 30 active case IDs, six requirements and five interface changes. Parameter rows count separately. No new case has been executed. Cases with two supplied operation records test reporting, not concurrent execution in the existing workflow. VM list and Details cases check the behavior the API enables. The separate UI design chooses the layout, labels, indicators, time format, and refresh schedule, and whether Details shows an elapsed timer.

### Requirement crosswalk

| Reference | Merged requirement |
|---|---|
| FR-1 | The VM list shows configuration separately from lifecycle state. Show that requested configuration is applied without marking it as outstanding. A stopped or paused VM is not evidence of a configuration failure. |
| FR-2 | Distinguish waiting, applying, retry scheduled, final failure, and complete. A known prerequisite blocker is waiting with an explanation. Document missing evidence; do not infer unsupported states. |
| FR-3 | List/Get and Details report each current configuration operation, including parallel operations, **plus** the most recent configuration result. Include operation identity, status, and outcome. Retain no full history. |
| FR-4 | List/Get and UI show the same information. Existing CLI table and describe output summarize it; JSON and YAML include full operation status. Public responses include relevant timestamps. Existing access controls apply. |
| FR-5 | Explanations are safe and in plain language. Do not expose provider job IDs, links, logs, or raw errors. A simple indicator without a percentage or ETA remains a draft presentation choice; the merged PRD does not prescribe a specific indicator. |
| FR-6 | In the VM list, show elapsed time only while actively applying, not during retry waits or for VM lifecycle. Show the transition date and time for applied or final failure. Persist the source timing so reconnecting does not restart the timer. Details timing remains a design choice. |

## Test Case Index

| ID | Scenario | IC | Priority | Count |
|---|---|---|---|---:|
| TC-FR1-01 | Applied configuration and lifecycle are separate | IC-1, IC-2, IC-4 | high | 3 |
| TC-FR2-01 | Compute states and OSAC-6008 retry facts stay distinct | IC-1, IC-2, IC-3, IC-4, IC-5 | critical | 10 |
| TC-FR2-02 | Missing evidence does not invent status or hide known entries | IC-1, IC-2, IC-3, IC-4 | medium | 5 |
| TC-FR2-04 | External IP status follows the attachment attempt | IC-1, IC-5 | critical | 7 |
| TC-FR2-05 | Automatic External IP keeps one ID from allocation through attachment | IC-1, IC-5 | critical | 3 |
| TC-FR3-01 | Non-configuration changes preserve finished results | IC-1, IC-3 | high | 4 |
| TC-FR3-02 | Successive resizes track the latest accepted target | IC-1, IC-3, IC-5 | critical | 4 |
| TC-FR3-03 | Equal-resource InstanceTypes retain distinct identity | IC-1, IC-3, IC-5 | high | 1 |
| TC-FR3-04 | Controlled records retain finished results for both kinds | IC-1, IC-2, IC-3, IC-4, IC-5 | critical | 4 |
| TC-FR3-06 | A new request replaces only its own kind's finished result | IC-1, IC-5 | critical | 2 |
| TC-FR3-07 | A power-triggered rerun only reopens a matching failed result | IC-1, IC-5 | critical | 3 |
| TC-FR3-08 | Detach retires the matching attach and finishes after cleanup | IC-1, IC-5 | critical | 5 |
| TC-FR3-09 | Deployed resize and External IP attach report independent progress | IC-1, IC-2, IC-5 | critical | 1 |
| TC-FR3-10 | Same-kind operations keep the most recent finished result | IC-1, IC-5 | critical | 4 |
| TC-FR4-01 | Tenant personas see the same complete VM status in List/Get | IC-1 | critical | 2 |
| TC-FR4-02 | Table, describe, JSON, and YAML preserve distinct status facts | IC-4 | high | 4 |
| TC-FR4-03 | Public callers cannot overwrite configuration status | IC-1 | critical | 5 |
| TC-FR4-04 | Status does not widen VM visibility | IC-1, IC-5 | critical | 2 |
| TC-FR4-05 | Request acceptance and waiting entry commit together | IC-1, IC-5 | critical | 1 |
| TC-FR4-06 | Live browser reads and presents the public resize result | IC-2, IC-3 | high | 1 |
| TC-FR4-07 | Old and new readers preserve established field meanings | IC-1, IC-4 | high | 2 |
| TC-FR4-08 | VM Create commits automatic External IP status with the request | IC-1, IC-5 | critical | 4 |
| TC-FR5-01 | Provider details do not enter configuration explanations | IC-1, IC-2, IC-3, IC-4, IC-5 | critical | 1 |
| TC-FR5-02 | Progress has no percentage, ETA, or retry control | IC-2, IC-3 | medium | 5 |
| TC-FR6-01 | An applying clock survives remount and reconnect | IC-1, IC-2, IC-5 | critical | 1 |
| TC-FR6-02 | Each retry uses a fresh applying interval | IC-1, IC-2, IC-5 | critical | 1 |
| TC-FR6-03 | Delayed feedback preserves terminal source times | IC-1, IC-2, IC-4, IC-5 | critical | 3 |
| TC-FR6-04 | Controller recovery preserves the applying start | IC-1, IC-5 | high | 1 |
| TC-FR6-05 | Missing provider timing never starts a client-local clock | IC-1, IC-2 | medium | 1 |
| TC-FR6-06 | Controlled records keep independent applying timers | IC-1, IC-2, IC-5 | critical | 1 |

Retired ID `TC-FR1-02` covered the older-VM fallback, which is out of scope for fresh installations. Retired IDs `TC-FR2-03` and `TC-FR3-05` covered External IP attachment. Do not reuse these IDs.

## Test Cases

Case tables list one row per tier and owner. Interface changes, priority, and automation describe the whole case. Extra rows do not add test cases.

Tier names follow the [OSAC testing guide](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md#shared-tiers-and-boundaries). In this plan, Envtest runs the operator with a real Kubernetes API and etcd. Contract checks the operator against real AAP with a test playbook. Component integration includes checks such as Fulfillment saving status in real PostgreSQL. These are separate tiers.

### FR-1: Configuration is separate from VM lifecycle, with a positive applied indication

#### TC-FR1-01: Applied configuration and lifecycle are separate (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-4 | Component integration | [DEV] Fulfillment | high | automated |
| IC-1, IC-2, IC-4 | Unit | [DEV] Fulfillment | high | automated |
| IC-1, IC-2, IC-4 | Unit | [DEV] VMaaS UI | high | automated |
| IC-1, IC-2, IC-4 | E2E | [QE] VMaaS | high | automated |

**Coverage split:** DEV checks the API and renders the supplied lifecycle states in the CLI and UI. QE checks the applied result before and after restart in the deployed VMaaS sanity suite.

**Preconditions:** A VM's `status.configuration.operations` list contains a `COMPLETED` resize with a known transition time. No operations are current.

**Steps:** Read and render the same configuration with each `{vm_state}`.

**Expected:** The result and its source time stay unchanged. The list shows that the resize was applied and shows the source transition date and time, without marking the work as active or showing elapsed time. Actual VM state and its existing status fields stay separate.

**Deployed resize check:** Before requesting a restart, verify that List/Get shows the resize as `COMPLETED / Applied` while `RestartRequired=True` and the VM still runs with its old CPU and memory. Record the resize ID and `state_transition_time`. After restart, verify that the VM uses the new resources and List/Get retains the same resize ID and completion time.

| VM state | Additional assertion |
|---|---|
| RUNNING | No VM lifecycle elapsed time. |
| STOPPED | The lifecycle state does not imply configuration failure. |
| PAUSED | The lifecycle state does not imply configuration failure. |

### FR-2: Waiting, applying, retrying, final failure, and completion are distinguishable

#### TC-FR2-01: Compute states and OSAC-6008 retry facts stay distinct (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Component integration | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Contract | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** QE checks successful application during a real resize. DEV checks the gates, queued attempts, retries, final failures, and rendering from supplied data.

**Preconditions:** Use the compute operation for the matching desired target. Drive the provision task and gates through the suite except where the row explicitly calls for a presentation fixture.

**Steps:** Produce `{evidence}`; read public status and render it in the supported clients. Compare the raw public fields and their presentation.

| Evidence | Expected |
|---|---|
| Initial VM creation accepted | `INITIAL_CONFIGURATION`, `WAITING / RequestAccepted`, with its own ID, request time, and `retry_count=0`. |
| Storage gate before launch | `WAITING / StorageNotReady` and `Waiting for tenant storage to be ready.` No launch or timer. |
| Initial compute network gate before launch | `WAITING / NetworkNotReady` and `Waiting for the VM network to be ready.` No timer. |
| AAP reports pending | `WAITING / ProviderQueued` and `Waiting for the configuration job to start.` No timer. When AAP queues the first attempt after `WAITING / RequestAccepted`, the reason changes to `ProviderQueued` and `state_transition_time` stays at the acceptance time. |
| AAP reports running and a valid start | `IN_PROGRESS / Applying` and `in_progress_since` equals the provider start. The first run leaves `retry_count=0`. |
| Matching provision attempt fails and engine schedules retry | `RETRYING / RetryScheduled`, no timer, one retry summary, and `retry_count=0`. Also `Provisioned=False / RetryScheduled` and retained `last_provisioning_failure` with `Provisioning failed.`, failed attempt 1 and original `observed_at`. No field is merged or dropped. |
| Matching retry attempt runs | Same operation ID, `IN_PROGRESS / Applying`, start from attempt 2, and `retry_count=1`. Repeated polls and replayed reports for attempt 2 leave the count at `1`. `Provisioned=False / RetryRunning` and the same failure object from attempt 1. One Applying summary, not a second provisioning status. |
| Client receives a `RETRYING` compute entry with no active provisioning retry reason or confirmed count (presentation fixture) | Safe configuration retry text; marker false. No invented provisioning retry reason or retry count. |
| Engine records non-retryable failure | The same ID stays in `operations` as `FAILED / ApplyFailed` with safe text, no applying start time, and no active retry marker. Retained failure detail does not imply a retry. |
| Matching compute target is applied | The same ID stays in `operations` as `COMPLETED / Applied`, with its outcome time and no applying start time. The existing rule clears the retry label and failure. No change to VM running type or readiness solely from this report. |

Extend `compute-storage` to check List/Get after a retry that recovers and after a non-retryable failure. Retain its assertions that the original failed-attempt time and VM lifecycle transition time remain unchanged through retry, and that success clears the failure before infrastructure readiness. Queued retry has `WAITING` and no timer even if the legacy condition says `RetryRunning`. The count stays `0` until the retry starts and stays `1` when that retry completes. The recorder supplies both outcomes; this is not a real provider failure test. Inspect the raw AAP launch JSON captured by `compute-storage` for the first provision attempt and its retry. Verify the existing job inputs are preserved and none of the new operation tracking fields is present.

#### TC-FR2-02: Missing evidence does not invent status or hide known entries (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-3, IC-4 | Unit | [DEV] Fulfillment | medium | automated |
| IC-1, IC-2, IC-3, IC-4 | Unit | [DEV] VMaaS UI | medium | automated |

**Steps:** Read and render `{input}` and advance the UI clock. For rows two and three, use a supplied response with a known resize record alongside the unknown entry. This checks rendering only.

| Input | Expected |
|---|---|
| No `configuration` and no applied evidence | The rendered status does not imply success, failure, or active work. No timer is shown. |
| Unknown kind enum on one entry | That entry does not claim application or suppress provisioning retry. The known resize remains visible. |
| Unknown state enum on one entry | That entry has unavailable status and no timer. The known resize remains visible. |
| Known kind/state, unknown reason string | Show known state and safe fallback text; do not display the unknown reason string or derive state from it. |
| Legacy `Provisioned=False / RetryScheduled` with no failure or configuration | Independent provisioning retry remains visible. No new configuration entry or failed-attempt detail is invented. |

#### TC-FR2-04: External IP status follows the attachment attempt (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** QE checks successful attachment on the deployed stack. DEV covers the controlled attempt states, including queued, retry, and failure.

**Preconditions:** Accept a manual attach of an allocated address to a ready VM. Save its operation ID and any compute operation and provisioning retry fields.

**Steps:** Drive `{evidence}` through the attachment controller and its feedback path. Read List/Get for the VM.

**Expected:** The same `EXTERNAL_IP_BIND` ID advances using only its matching source. Its `external_ip_action` stays `ATTACH`. The marker `represents_provisioning_retry` is false; independent compute entries and OSAC-6008 fields do not change.

| Evidence | Expected |
|---|---|
| The controller knows the endpoint is not ready after acceptance | `WAITING / EndpointNotReady`, with no applying time. |
| Only the engine reservation is recorded, without a confirmed phase | No applying claim or timer; once the phase is unavailable, report `UNSPECIFIED`. |
| AAP reports a queued attempt | `WAITING / ProviderQueued`, with no applying time. |
| AAP confirms execution and supplies a valid start | `IN_PROGRESS` with the matching `in_progress_since`. |
| The attach attempt fails and the engine schedules a retry | `RETRYING`, with no applying time. |
| The attach fails with no retry planned | `FAILED` with a safe explanation and its terminal time. |
| The controller confirms attachment readiness | `COMPLETED / ExternalIPAttached` with its source time. The existing address field reports the address through its existing feedback path. |

#### TC-FR2-05: Automatic External IP keeps one ID from allocation through attachment (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** QE checks successful automatic setup on the deployed stack. Operator Envtest covers allocation and attachment reports. Fulfillment component integration checks the stored results, including endpoint failure and recovery, with controlled compute and networking observations.

**Preconditions:** Create a VM requesting automatic external access with room in the pool. Read the two accepted entries and save both IDs and request times. Verify the setup entry has the pending External IP’s ID but no target address. Drive allocation and compute status independently. Confirm that the target address appears only after allocation succeeds.

**Steps:** Confirm that the matching allocation attempt supplies the External IP phase and timer. Deliver `{outcome}`. Where an attachment is created, replay a delayed allocation observation after the attach starts. Read List/Get after each step. Check that the setup operation uses `EXTERNAL_IP_BIND` with action `ATTACH` whenever it appears, including before allocation and after handoff. For endpoint recovery, make allocation succeed on its first retry. Hold automatic attachment creation before marking the VM ready. Attach and detach a separate manual IP to replace the old failure with a newer result. Release automatic attachment creation after the manual attachment is gone.

| Outcome | Expected |
|---|---|
| Allocation and attachment succeed | Allocation success clears its timer and leaves the same External IP entry waiting for the endpoint or attachment. Attachment uses that ID with a new start time, then completes it. Both steps succeed on their first run, so `retry_count` stays `0`. Replay does not restore allocation state or time. No third entry appears. |
| Allocation fails for good after Create succeeds | The External IP entry is `FAILED / ExternalIPAllocationFailed` with its original source time and no applying timer. No attachment was created. The compute entry can still complete under its own ID. |
| IP is allocated; VM fails before attachment and later recovers | Before failure, setup is `WAITING / EndpointNotReady` without a timer. On failure it becomes `FAILED / ExternalIPEndpointFailed` with the first saved confirmation time, the fixed safe message, and no timer. The IP stays allocated without an automatic attachment. VM recovery alone does not reopen setup. When Fulfillment creates the automatic attachment after replacement, setup returns to `WAITING / RequestAccepted` with the original ID, `requested_at`, and External IP target, a new transition time, and no timer. The newer finished result stays intact. `retry_count=1` survives the failure and handoff. The first attach run and a queued attach retry leave it at `1`. A confirmed attach retry start sets a new timer and raises it to `2`. Late allocation reports do not restore the old failure, timer, or count. Attachment readiness completes setup under that ID with the count at `2`. IP status writes do not change the compute operation. |

### FR-3: Show each current operation and retained results

#### TC-FR3-01: Non-configuration changes preserve finished results (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-3 | Unit | [DEV] VMaaS UI | high | automated |
| IC-1, IC-3 | E2E | [QE] VMaaS | high | automated |

**Coverage split:** DEV checks how Details renders the retained result from a supplied response. QE checks the result through the deployed API in the resize suite.

**Preconditions:** One stored `COMPLETED` resize result. Record its ID, kind, safe text and times.

**Steps:** Submit `{update}` using the existing API; allow reconciliation, then read and render the VM.

**Expected:** No new operation appears. The result ID, kind, safe text, and times in Get stay the same. Details still shows the same outcome and does not include old operations that Get does not return.

| Update | Expected identity |
|---|---|
| Equivalent name/ID spelling in the same tenant scope, resolving to the same InstanceType ID | Same result ID. |
| Metadata-only change | Same result ID. |
| Power-only `run_strategy` change | Same result ID. |
| Power-only `restart_requested_at` change | Same result ID. |

#### TC-FR3-02: Successive resizes track the latest accepted target (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-3, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-3, IC-5 | Envtest | [DEV] VMaaS | critical | automated |

**Preconditions:** Resize A has an active `provision` job. Choose eligible resize targets B and C with distinct resolved IDs and different compute configurations. Hold A's outcome until the updates under test have been saved.

| Scenario | Expected |
|---|---|
| Accept B and deliver A's completion | List/Get show B under a new ID and remove A. B starts at `WAITING / RequestAccepted` and shows `PreviousAttemptRunning` when the older job is confirmed active. A's report with the pre-update version returns `Aborted`. Replaying it after a fresh read leaves B unchanged and does not restore A or copy its completion time. |
| Accept B and deliver A's failure | Replay after a fresh read cannot restore A or copy its error, timing, or retry association to B. If the existing provisioning retry remains visible, clients display it separately. |
| Accept B and then C before the next job can launch | Read List/Get after each commit. B and C receive distinct IDs and the correct targets. After C commits, only C is current for compute, with no retained result for A or B. Delayed feedback for either leaves C unchanged. In Envtest, reconcile with A still running and verify no cancellation or new launch. Make C visible on the hub before allowing A to finish. Verify the next launch uses C's configuration, with no launch for B, and verify the controller reports progress and completion for C's ID from its own attempt. |
| Submit the same resolved target or a rejected resize while A is active | Neither update adds an operation ID or changes A's entry. |

#### TC-FR3-03: Equal-resource InstanceTypes retain distinct identity

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-3, IC-5 | Component integration | [DEV] Fulfillment | high | automated |
| IC-1, IC-3, IC-5 | Envtest | [DEV] VMaaS | high | automated |
| IC-1, IC-3, IC-5 | E2E | [QE] VMaaS | high | automated |

**Preconditions:** Two distinct canonical InstanceTypes resolve to the same resources. One is already applied.

**Fulfillment component integration:** Select the second type using Update. Verify that Fulfillment saves the desired type and allocates a different `RESIZE` ID with the second type’s ID and name as its target. Supply confirmation that the target is satisfied without a new job. Get returns `COMPLETED` for that ID with the same target and a time at or after its own request.

**Operator Envtest:** With a successful provision job already recorded, update the hub VM with the second type and its new operation ID. Run reconciliation with a test AAP endpoint that records launch requests. Verify that the desired configuration hash and launch count stay unchanged.

**E2E:** Select the second type in the deployed resize suite and check that the new resize result is visible as completed.

#### TC-FR3-04: Controlled records retain finished results for both kinds (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |

**Preconditions:** Supply resize record A and External IP attach record B, both `IN_PROGRESS`, with distinct IDs, start times, and `requested_at` times. A will report `COMPLETED` and B will report `FAILED`. The fixture supplies both records directly. It does not launch two real changes.

**Steps:** Read and render both current records. Deliver `{terminal_order}`. After the first report, read the VM through a separate observer while the client under test waits for its next read. After both reports, read and render List/Get, Details, the VM list, and CLI output. Replay both reports in reverse order and read again.

**Expected:** Before terminal feedback, each List/Get response shows both entries as `IN_PROGRESS` with their own IDs and start times. The first report changes only the matching entry to its finished state and clears its applying timer. The other ID, state, and start time remain intact. A client that missed the first report still sees both finished entries with their original IDs and source times. Finish order does not reorder the list, which uses `requested_at` then ID. Neither replay changes a record or adds an entry. A's success does not label B as applied.

| Terminal feedback order | Entries after both reports |
|---|---|
| A at 10:03, then B at 10:04 | A `COMPLETED` at 10:03 and B `FAILED` at 10:04. |
| B at 10:04, then delayed A at 10:03 | The same two entries, times, and order. |
| A then B with both at 10:04 | Both finished entries remain at 10:04. Equal source times do not discard either result. |
| B then A with both at 10:04 | The same two entries, times, and order as the previous row. |

#### TC-FR3-06: A new request replaces only its own kind's finished result (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |

**Preconditions:** A VM's `operations` list has a resize A with `{finished_state}` and a finished operation B of a different kind. Save both entries, including their times and safe explanations. Hold new job feedback until the first public read after acceptance.

**Steps:** First submit a rejected resize and a resize to the current InstanceType. Read the list after each. Then accept a resize C to a different InstanceType and read public List/Get before C's first job starts.

**Expected:** Neither the rejected request nor the request to the current InstanceType changes either result. On accepting C, the first read shows C's new ID with `WAITING / RequestAccepted` and no applying start time. B keeps its original ID, state, explanation, and times. A is no longer in the list. A client that did not read A's result before C was accepted cannot retrieve it through List/Get.

| Finished state of A | Replacement check |
|---|---|
| `COMPLETED` | C replaces the completed resize, not B. |
| `FAILED` | C replaces the failed resize, not B. |

#### TC-FR3-07: A power-triggered rerun only reopens a matching failed result (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-5 | Envtest | [DEV] VMaaS | critical | automated |

**Preconditions:** Retain a `FAILED` resize result with a known target, operation ID, and request time. Save an unrelated External IP result.

**Steps:** Use an existing power action and supply the `{provision_evidence}`. Read the VM after each accepted observation.

**Expected:** No power operation appears and the unrelated result is unchanged.

| Provision evidence | Expected |
|---|---|
| A matching new provision attempt can apply the failed target | Reopen the same operation ID with the original request time. Use the new attempt's phase and times. On verified success, retain `COMPLETED` under that ID. |
| No new attempt that can apply the configuration | Keep the original failed result and its times. |
| A newer resize supersedes the failed target before delayed rerun feedback | The newer ID and its status remain unchanged by the delayed report. The old ID does not return. |

#### TC-FR3-08: Detach retires the matching attach and finishes after cleanup (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** QE checks completed detach after real cleanup. DEV covers stale updates, repeated Delete, a lost reply after save, and detach with no provider work.

**Steps:** Delete the manual attachment in `{scenario}`. Repeat Delete. If the attachment is not archived immediately, read the VM before cleanup, then deliver the controller's verified completion and replay any old attach feedback. For the lost-reply row, use the sequence below.

**Expected:** The first accepted Delete creates one new `EXTERNAL_IP_BIND` ID with action `DETACH`, even before cleanup starts. The repeat does not replace it. `DELETING`, a cleared parent `attached` flag, and missing address information do not prove completion. When the controller reports completion, its feedback updates the entry in place with its source time and keeps `DETACH` even if feedback is delayed. The compute entry is untouched.

| Scenario | Additional assertion |
|---|---|
| Attach is ready | Detach replaces the retained attach result. A failed detach attempt remains retrying; only successful cleanup completes it. With only the feedback finalizer remaining, make the completion update return `Aborted`. Verify neither the VM completion nor the private confirmation was saved and the finalizer stays in place. After a fresh read and a successful retry, verify the same detach ID is `COMPLETED` with its original source time and the feedback finalizer can be removed. |
| Attach is still applying when Delete is accepted | Retire only the superseded attach. A late attach success does not restore it or complete the detach. |
| The controller confirms no provider work needs cleanup | The recorded no-cleanup decision completes the detach without a provider job. Do not infer that decision from an absent object. |
| Delete is accepted before the Fulfillment attachment controller saves its finalizer | **Component integration, [DEV] Fulfillment.** In `private_external_ip_attachments_server_test.go`, create and delete the attachment without starting the controller. Verify Delete archives it and the next VM List/Get returns one new detach ID as `COMPLETED / ExternalIPDetached`, with the saved confirmation time and no `in_progress_since`. No hub feedback is needed. Repeating Delete does not add another operation. |
| The save commits, but the detach completion reply is lost | The old attachment still carries confirmation after a newer attach for a different IP replaces the detach result. On retry, the feedback controller reads that confirmation and removes its finalizer without writing another VM result or rerunning cleanup. |

**Lost reply sequence:** With only the hub feedback finalizer remaining, deliver confirmed detach A and lose the successful reply after Fulfillment commits. Then finish attach B for a different IP at a later source time. Verify VM List/Get retains B rather than A. Retry A’s feedback while the old attachment still exists.

- **Component integration, [DEV] Fulfillment:** Discard the successful server response after commit. Read the VM and old attachment to verify the result and private confirmation were saved. After B replaces A, private Get still returns A’s detach ID, source sequence, and completion time. The VM retains B’s ID, result and times; the confirmation never appears in public responses.
- **Envtest, [DEV] VMaaS:** Have the controlled Fulfillment endpoint save the confirmation and drop the reply. Verify the finalizer stays while the controller has not confirmed the save. On retry, return the matching confirmation from Get. Verify the controller removes the finalizer without another completion write or another cleanup launch.

#### TC-FR3-09: Deployed resize and External IP attach report independent progress

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Suite and fixtures:** `[QE] VMaaS` owns this case in the ordered Netris suite, `tests/e2e/networking/vmaas/test_vmaas_networking.py`. Reuse its ready VM and routed IP pool. Move the resize sanity suite’s `medium_instance_type` fixture (`e2e-resize-medium-*`) into `tests/e2e/vmaas/conftest.py` so the networking suite can import it. Keep the target InstanceType until the VM that uses it is removed.

**Preconditions:** A ready VM with provider networking enabled, an allocated unattached IP, and a valid different InstanceType that changes CPU or memory. Use real AAP, provider networking, and KubeVirt.

**Steps:** Reuse the submission step of the networking suite’s `_attach_external_ip` helper. After `ExternalIPAttachments.Create` returns, submit the resize for the same VM with `GRPCClient.update_compute_instance_instance_type` from `tests/e2e/core/grpc_client.py`, before waiting for attachment readiness. Read List/Get while both jobs are running, after one finishes, and after both finish. Use the jobs’ states, not `RestartRequired`, to tell whether they overlap. The overlap check does not restart the VM.

**Expected:** While both jobs are running, List/Get shows two `IN_PROGRESS` entries with distinct IDs and their own verified start times. When one completes, its timer clears and its result remains. The other entry keeps its original start time and active state. After both finish, List/Get shows both retained results under their original IDs.

**Fallback:** If the overlap is too brief to observe reliably, verify that List/Get shows both real operations with distinct IDs and their own successful outcomes. Do not fail the deployed test solely because no read caught both entries applying at once. `TC-FR3-04` checks simultaneous reporting and independent completion with controlled reports. The fallback does not verify simultaneous reporting on the deployed VM.

**Optional setup, not yet verified:** In a disposable Netris lab, test-only AAP templates could hold each started job until it receives its own release signal from a test-owned ConfigMap. If QE and the VMaaS maintainers verify the setup, release one job at a time and read List/Get after each release. This setup is not a prerequisite for the fallback.

#### TC-FR3-10: Same-kind operations keep the most recent finished result (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |

**Preconditions:** Give a VM a current External IP detach A and a newer attach B for a different address. Supply controlled feedback for both. This does not launch two provider jobs.

**Steps:** Deliver `{reports}` and read the VM after each report. Where the row does not specify a delivery order, deliver B before A.

**Expected:** Before feedback, each entry shows its own External IP ID and address. After the first report, the other operation stays current with the same ID, target, state, and applying start time. After both reports, List/Get shows exactly one finished External IP result, with its original ID, target, and source time.

| Reports delivered | Expected result |
|---|---|
| A finished at 10:05, then B finished at 10:04 | Keep A. |
| B finished at 10:04, then A finished at 10:05 | Keep A again. |
| Both finished at 10:05, and B was accepted later | Keep B. |
| Both finish and request times match, and B’s ID sorts later | Keep B. |

### FR-4: Public API, UI, and existing CLI formats agree

#### TC-FR4-01: Tenant personas see the same complete VM status in List/Get (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** DEV compares the full response for both tenant personas using supplied status. QE checks the public response during a real resize.

**Preconditions:** Supply one visible VM whose `operations` list has both current entries and a finished result. Include a linked provisioning retry with its retained failure and existing interface, external address, volume, and running-type values. Freeze observations while reading. This fixture tests public responses, not real overlap.

**Steps:** Call public List and Get as each `{persona}` and compare status for the same VM ID.

| Persona | Expected |
|---|---|
| Tenant User with VM read permission | Both responses carry the same ordered list, with identical IDs, kinds, states, reasons, safe messages, and times for current entries and finished results. Existing condition, failure, interface, address, volume, and running-type values are unchanged. |
| Tenant Admin with VM read permission | Same observable contract and permissions. Private `volume_registration` and source observations are not exposed. |

#### TC-FR4-02: Table, describe, JSON, and YAML preserve distinct status facts (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component integration | [DEV] Fulfillment | high | automated |
| IC-4 | Unit | [DEV] Fulfillment | high | automated |

**Preconditions:** Supply three public snapshots, each with current entries and finished results in `operations`. In one, a recognized compute entry represents the provisioning retry. In another, an External IP entry is retrying but no current entry represents the compute retry. In the third, a resize is `WAITING / ProviderQueued` and represents the active `Provisioned` retry (`represents_provisioning_retry=true`). Include safe failure, timestamp, and interface values. Include a resize target, an allocated External IP target, and an automatic setup target with only the IP resource ID across the snapshots. Include waiting `ATTACH` and `DETACH` actions across the snapshots.

**Steps:** Render each snapshot through `{format}`. Check the known operation order and separate lifecycle output. Verify that the table and describe distinguish waiting attach from waiting detach, and that JSON and YAML preserve both action values.

| Format | Expected |
|---|---|
| get table | `CONFIGURATION` includes each listed kind and state in API order and distinguishes finished results from current work. Match hides only the redundant provisioning retry label. Non-match keeps `PROVISIONING: Retrying`; `LAST FAILURE` still retains its safe value. The queued resize shows `Resize: retry queued` once and keeps the safe failure detail. |
| describe | Each current or finished operation has its own ID, status, safe message, and any available RFC 3339 times. Show the target InstanceType name or address separately from the message. When allocation has not supplied an address, show the External IP ID without an address line. Existing retry/failure rows follow the same match rule. The queued resize shows `Resize: retry queued` once and keeps the safe failure detail. |
| get JSON | The full `configuration.operations` list, `Provisioned` condition, `last_provisioning_failure`, `interfaces`, and other existing fields decode to their original values. Target fields stay separate from the message. No private observation or raw provider diagnostic. |
| get YAML | The same independent fields, operation targets, and all known timestamps survive YAML decoding. |

#### TC-FR4-03: Public callers cannot overwrite configuration status (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component integration | [DEV] Fulfillment | critical | automated |

**Steps:** Send a forged configuration in `{request}`. Read the stored VM using its authorized public identity.

| Request | Expected |
|---|---|
| Update mask `status` | `InvalidArgument`; desired state and all observed fields unchanged. |
| Update mask `status.configuration` | `InvalidArgument`; the operation list is unchanged. |
| Update mask `status.configuration.operations` | `InvalidArgument`; the caller cannot add, replace, or remove a list entry. |
| Maskless metadata update with echoed/modified status | Writable change succeeds; all current entries and finished results remain unchanged. |
| Create with forged status and `spec.auto_external_ip_attachment=false` | Supplied record is ignored. Only the server-assigned initial waiting entry is stored; no supplied failure or terminal result. |

#### TC-FR4-04: Status does not widen VM visibility (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |

**Steps:** Use the public API with an authenticated test identity. List VMs and try to read a known VM outside the caller's `{boundary}`. In the server test, send compute and External IP observations bound to the other VM as feedback for the visible VM.

**Expected:** A reader with only VM read permission sees the visible VM’s own operation targets. After the mismatched observation, the visible VM’s operation list is unchanged. No operation ID, target, or result from the other VM is copied into it.

| Boundary | Public authorization result |
|---|---|
| Different tenant | List omits the other tenant's VM and its operation IDs. Get returns no VM or configuration status. |
| Same tenant, unauthorized project | List omits the VM the reader cannot access. Get returns no VM or configuration status. |

#### TC-FR4-05: Request acceptance and waiting entry commit together

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |

**Preconditions:** An eligible VM has a finished resize, another kind's finished result, and unrelated volume-registration, address/interface, and metering status. Hold operator feedback until the first read after commit.

**Steps:** Submit a resize to a different canonical InstanceType. Force a rollback after candidate preparation and read the VM. Retry with valid input, read immediately after commit, and send a private update using the prior version with locking enabled.

**Expected:** The rollback leaves the requested InstanceType, both results, and unrelated fields unchanged. Commit exposes the new InstanceType and its `WAITING` resize ID in the same read that omits the old resize result. The other kind's result stays unchanged. The stale update returns `Aborted`. Re-reading before a new feedback write preserves other status writers' values.

#### TC-FR4-06: Live browser reads and presents the public resize result

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | E2E | [QE] VMaaS | high | automated |

**Preconditions:** A deployed matching UI and API, real VMaaS resize prerequisites, and a tenant test identity. Use the committed `vmaas-resize` Playwright flow. Once the separate UI design lands, record here the stable accessible roles or names that Playwright will use. This case does not depend on a real provider holding transient states for the browser.

**Steps:** Perform the existing resize flow. After the applied result appears, compare the browser list with public List and compare Details with public Get.

**Expected:** The VM list conveys the same resize kind and applied outcome as List. Details identifies the resize and its applied outcome from Get without adding past operations that Get does not return or showing the same result twice. These checks do not prescribe wording, format, or placement. UI unit tests, not this browser test, check displayed transition and elapsed times. Linked and unrelated retries and two live entries need controlled data. UI unit checks cover those scenarios in the plan; simultaneous reporting on a deployed VM is not yet verified.

#### TC-FR4-07: Old and new readers preserve established field meanings (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-4 | Component integration | [DEV] Fulfillment | high | automated |
| IC-1, IC-4 | Unit | [DEV] Fulfillment | high | automated |

**Steps:** Decode the appropriate response fixture on `{consumer_path}` using a compatible schema. Check decoded values, not just field names.

| Consumer path | Expected |
|---|---|
| Old protobuf reader consumes new response | The existing external address still decodes at field 5, failure details at field 13, and interface name/IP/MAC at field 14. Old reader ignores field 15. Private field 12 round-trips registration where authorized without appearing in the public response. |
| Current reader consumes a response without `configuration` | Old fields render unchanged, including an independent provisioning retry. No new operation or timestamp is generated from the missing field. No guarantee for older writers or JSON readers that reject unknown fields. |

#### TC-FR4-08: VM Create commits automatic External IP status with the request (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |

**Steps:** Request a new VM with automatic external access under `{create_condition}`. Pause controller feedback and check the rows stored by Fulfillment, pool accounting, and the first authorized List/Get where a VM was created.

| Create condition | Expected |
|---|---|
| Provider networking enabled, pool has capacity | The VM, pool reservation, pending ExternalIP, and two distinct waiting operation IDs commit together. The private IP record holds the same setup ID and `requested_at` as the VM entry. No attachment exists yet. |
| Provider networking enabled, no pool has capacity | Create returns the existing error. No VM record, operation entry, or ExternalIP is stored and pool counts are unchanged. |
| Provider networking disabled | The accepted VM has only `INITIAL_CONFIGURATION`. No ExternalIP, reservation, or External IP operation is created. |
| Dry-run Create with automatic external access requested and pool capacity available | The response contains no operation entry or accepted operation ID. Fulfillment stores no VM, ExternalIP, or operation, and pool counts stay unchanged. |

### FR-5: Provide safe explanations and simple progress

#### TC-FR5-01: Provider details do not enter configuration explanations

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Component integration | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-3, IC-4, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |

**Preconditions:** Controlled compute and networking observations contain unique test-only raw-error, credential-like, infrastructure-name, and provider-job-ID strings.

**Steps:** Produce blocked, retry, and final failure observations with those diagnostics. Include a final automatic allocation failure and retrying detach. Read public status and render list, Details, table, describe, JSON and YAML. Check that the diagnostic source carried the strings.

**Expected:** The configuration view returns the fixed safe text. OSAC-6008 keeps its existing safe reason, failure message, and failed-attempt time. None of the test-only strings appears in the configuration view or the OSAC-6008 failure.

#### TC-FR5-02: Progress has no percentage, ETA, or retry control (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Unit | [DEV] VMaaS UI | medium | automated |

**Steps:** Render `{state}` in list and Details. Check the status a user can read without requiring a particular label or indicator in either view.

**Expected:** No percentage, ETA, or stop/cancel retry control in either view.

| State | Expected meaning |
|---|---|
| WAITING | The operation is waiting, with a reason and no applying timer. |
| IN_PROGRESS | The operation is applying. |
| RETRYING | Another attempt is planned. There is no applying timer. |
| FAILED | The operation failed for good and is not applying. |
| COMPLETED | The configuration was applied and the operation is no longer active. |

### FR-6: Measure each active applying interval and keep source times

##### Shared Preconditions

Times are UTC. Feed the controller a specific source operation and attempt. Use fake clocks in local tests and hold provider states until observed in controlled deployed tests. Never use page mount, VM lifecycle, or feedback receipt as the applying start.

#### TC-FR6-01: An applying clock survives remount and reconnect

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |

**Steps:** Start applying at 10:00:00, render the VM list at fake time 10:02:00, remount and refetch the same record on reconnect, then advance one second.

**Expected:** The fresh List response still gives `in_progress_since=10:00:00`. The VM list shows 120 seconds and then 121 seconds, not zero after reconnect. The check does not require a text format or update schedule. The list does not need a separate Get for each VM to calculate elapsed time.

#### TC-FR6-02: Each retry uses a fresh applying interval

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-5 | Unit | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-5 | Component integration | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-5 | Contract | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |

**Steps:** Start attempt 1 at 10:00:00. Observe retry scheduled at 10:00:30, then a queued attempt 2, then running attempt 2 with Started=10:03:00. Read at 10:03:20. Repeat without a client read between attempt 1 running and attempt 2 running.

**Expected:** `state_transition_time` for backoff is the first retry decision, with the original OSAC-6008 failure observation where applicable. It does not advance on repeated backoff polls. When the operation moves from `RETRYING` to `WAITING / ProviderQueued` for attempt 2, use the first saved queue observation as `state_transition_time`. Repeated queue reports do not move that time. The VM list shows no applying timer during queue or backoff. It shows 20 seconds of applying time for attempt 2 in both sequences, not total time since request or combined attempts. Neither the launch sequence nor the existing retry policy changes.

#### TC-FR6-03: Delayed feedback preserves terminal source times (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-4, IC-5 | Unit | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | Envtest | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | Component integration | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | Contract | [DEV] VMaaS | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | Unit | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |
| IC-1, IC-2, IC-4, IC-5 | E2E | [QE] VMaaS | critical | automated |

**Coverage split:** QE checks the successful resize result and its completion timestamp through the deployed public API in the VMaaS sanity suite. DEV checks delayed and repeated reports, final failures, and the fallback when the provider supplies no finish time. UI unit tests check the displayed transition time here and elapsed time in `TC-FR6-01`.

**Steps:** For the controlled checks, cause `{outcome}` at source time `2026-12-03T10:03:00Z`. Hold feedback until 10:10:00. Repeat the unchanged observation, then read public status, the VM list, and describe at 10:20:00.

**Expected:** Source `state_transition_time` stays `2026-12-03T10:03:00Z`. In the UI unit test, the VM list shows the date and time for that same instant, in the format chosen by the UI design. Describe shows the original RFC 3339 value. No elapsed timer, timestamp bump, or duplicate result.

**Deployed timing check:** Reuse the before-and-after restart reads from `TC-FR1-01`. Verify that `state_transition_time` records the applied result before restart and stays unchanged afterward. While the VM waits for restart, the completed operation has no `in_progress_since`.

| Outcome | Evidence that supplies 10:03:00 |
|---|---|
| Compute completed | Matching provider Finished time establishes application. |
| Compute final failure | Matching provider Finished time establishes final failure. |
| Compute final failure without provider end time | First saved terminal operator observation; no invented provider end time. |

#### TC-FR6-04: Controller recovery preserves the applying start

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Envtest | [DEV] VMaaS | high | automated |

**Steps:** Save a valid applying observation for the current compute attempt. Recreate the controller and engine against the same Kubernetes API/etcd. Process the same attempt and read the resulting status.

**Expected:** Operation ID and start time are unchanged. Restarting the observer does not launch an extra job or change the retained failed-attempt checkpoint.

#### TC-FR6-05: Missing provider timing never starts a client-local clock

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2 | Unit | [DEV] VMaaS | medium | automated |
| IC-1, IC-2 | Envtest | [DEV] VMaaS | medium | automated |
| IC-1, IC-2 | Unit | [DEV] VMaaS UI | medium | automated |

**Steps:** Feed a known running observation with an absent or invalid Started value. Render and remount the VM list while advancing fake time.

**Expected:** `IN_PROGRESS` can use the recorded running observation time as its state transition. `in_progress_since` remains absent. The list conveys that applying time is unavailable rather than inventing an elapsed value. This fallback is not evidence that normal timing works.

#### TC-FR6-06: Controlled records keep independent applying timers

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-2, IC-5 | Component integration | [DEV] Fulfillment | critical | automated |
| IC-1, IC-2, IC-5 | Unit | [DEV] VMaaS UI | critical | automated |

**Preconditions:** Supply current resize record A, External IP attach record B, and a fake clock; do not launch real changes for this case.

**Steps:** Set A's start to 10:00:00 and B's to 10:00:20. Read at 10:01:00. Supply a retry for B and read at 10:01:10. Supply B's next start at 10:03:20. Replay an observation from its first attempt, reconnect, and read at 10:03:40.

**Expected:** On the first read the VM list shows 60 seconds of elapsed time for A and 40 for B. On the second it shows 70 seconds for A and no timer for B. On the last it shows 220 seconds for A and 20 for B. The replay does not restore B's old timer or retry state. Reconnect does not reset either timer and no VM lifecycle clock appears.

## Coverage and Execution Matrix

These are planned feature checks. An existing entry point does not mean its OSAC-7158 assertions already exist. DEV owns Unit, Envtest, Component integration and Contract. QE owns deployed user journeys. All commands below assume a matching build and the stated prerequisites. No cluster command was run in this revision.

| Component, tier, owner and boundary | Cases / ICs | Existing entry point and planned extension | Real versus controlled dependencies |
|---|---|---|---|
| Fulfillment, Component integration, DEV: save and merge status in PostgreSQL | FR2-04/05, FR3-02..04/06..08/10, FR4-04/05/08, FR6-06; IC-1, IC-5 | Extend `private_compute_instances_server_test.go`, `private_external_ips_server_test.go`, and `private_external_ip_attachments_server_test.go` under `fulfillment-service/internal/servers/`. From `fulfillment-service/`: `ginkgo run --timeout 10m internal/servers` per its AGENTS.md. Requires PostgreSQL testcontainer and container runtime. | Real server and DB with controlled compute, allocation, and attachment observations. Check acceptance, source handoff, endpoint failure and recovery, version/tenant/target checks, both report orders, and detach confirmation after a lost reply. No real AAP, KubeVirt, or authenticated cross-tenant routing. |
| Operator, Unit, DEV: derive safe state and timing from job evidence | FR2-01, FR5-01, FR6-02/03/05; IC-5 | Extend `osac-operator/internal/networktask/engine_test.go`. From `osac-operator/`: `make test` (Makefile:76–77). | Real engine, controlled provider responses, clocks and Kubernetes client. No live API, DB or provider. |
| Operator, Envtest, DEV: save and replay compute and networking observations | FR2-01/04/05, FR3-02/03/07/08, FR5-01, FR6-02..05; IC-5 | Extend `computeinstance_controller_test.go`, the compute feedback suite, `networking_attachments_test.go`, and `networking_delete_feedback_test.go` under `osac-operator/internal/controller/`. From `osac-operator/`: `make test` prepares Envtest. | Real Kubernetes API/etcd and controllers with controlled AAP and Fulfillment responses. Check attempt phase, source timing, unchanged hash and launch count for equal-resource resize, cleanup before finalizer removal, finalizer release after reading a saved detach confirmation, and conflict recovery. No Fulfillment database or real provider. |
| Fulfillment, Component integration, DEV: authorized public API and CLI | FR1-01, FR4-01..04/07, FR5-01; IC-1, IC-4 | Extend `fulfillment-service/it/it_compute_instance_update_test.go` and its CLI siblings. From OSAC root: `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` (Makefile:1263–1307). Requires disposable Kind, local images and authenticated identities in same and different tenants/projects. | Real Fulfillment/PostgreSQL, Keycloak and CLI. The fixture supplies the status data. This does not establish parallel execution. |
| Fulfillment/operator, Component integration, DEV: compute retry recovery and final failure into public List/Get | FR2-01, FR5-01, FR6-02/03; IC-1, IC-5 | Extend the existing OSAC-6008 retry and clearing case at `fulfillment-service/it/it_compute_instance_storage_handoff_test.go:142`, add a non-retryable failure case there, and extend its HTTP recorder under `it/testdata/compute_storage_aap.py`. Root: `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=compute-storage` (Makefile:1308–1311). Requires disposable Kind and current images/CRDs. Extend the recorder to return explicit queued state and Started/Finished times for these assertions. | Real Fulfillment, PostgreSQL, Kubernetes API, operator and feedback controller. The recorder supplies AAP responses and the fixture sets VM phases. No real AAP, KubeVirt or CSI. |
| Operator/AAP, Contract, DEV: AAP observations that drive compute retry | FR2-01, FR6-02/03; IC-5 | Reuse `TestProvisionRetryAAPBoundary` and extend timing assertions where needed. From `osac-operator/`: `go test ./test/contract -run '^TestProvisionRetryAAPBoundary$' -count=1 -v` per `osac-operator/test/contract/README.md`. Opt-in, pinned fixture EE and project, trusted HTTPS and approved sandbox credentials/cleanup required. | Real AAP API and fixture playbook, in-memory Kubernetes, controlled clock. No Fulfillment or real guest/provider. A skip is not evidence. |
| Fulfillment CLI, Unit, DEV: render summaries and structured outputs | FR1-01, FR2-02, FR3-04, FR4-02/07, FR5-01, FR6-03; IC-4 | Extend `fulfillment-service/internal/rendering/table_renderer_compute_instance_test.go` and CLI get/describe suites. From `fulfillment-service/`: `go test ./internal/rendering ./internal/cmd/cli/describe/computeinstance ./internal/cmd/cli/get`. | Real renderers and encoders with response/reflection fixtures. Does not replace deployed command validation. |
| UI, Unit, DEV: safe VM list and Details status from public data | FR1-01, FR2-01/02, FR3-01/04, FR5-01/02; IC-2, IC-3 as mapped in the cases | The UI design owns presentation checks. Existing starting points are `ListPage/VmTable.test.tsx` and `DetailsPage/VmDetails.test.tsx` in `osac-ui/libs/ui-components/src/components/vm/`. From `osac-ui/`: `pnpm --filter @osac/app-frontend run test` (UI AGENTS.md). | Real React/PatternFly components with controlled Connect. No real browser/provider or deployed API. |
| UI, Unit, DEV: VM list time from public data | FR6-01..03/05/06; IC-2 | Use the VM list test suite above with a controlled clock. No Details timer is required. | Real UI components with controlled Connect and clock. No real browser or deployed API. |
| VMaaS sanity, E2E, QE: real resize and restart contract | FR1-01, FR2-01, FR3-01/03, FR4-01, FR6-03; IC-1, IC-4 | Add the resize-only status checks to `tests/e2e/vmaas/sanity/test_compute_instance_instance_type.py`, reusing its staging and restart flow. Do not duplicate these checks in the mixed-direction regression. From the repository root, use the sanity command listed in `tests/e2e/vmaas/regression/resize/README.md`: `uv run pytest -n 0 tests/e2e/vmaas/sanity/test_compute_instance_instance_type.py -k resize`. Requires a deployed VMaaS stack, public/private clients, image/types, runtime network/storage, AAP, KubeVirt and kubeconfig. | Real API/provider/VM execution and VMI assertions. No browser; no controlled overlap or deterministic provider failures. Keep restart-required versus actually running type assertions. |
| UI/VMaaS, E2E, QE: live browser with public resize result | FR4-06; IC-2, IC-3 | Extend `osac-ui/apps/e2e-tests/src/vmaas/resize/resize.vm.spec.ts`. From `osac-ui/`: `pnpm --filter @osac/playwright exec playwright test --project=vmaas-resize`, whose project and dependencies are defined in `apps/playwright/playwright.config.ts:248–256`. Requires prepared credentials and flow resources per `apps/e2e-tests/README.md` and a deployed matching stack. | Live browser, authentication, UI proxy, real API and VMaaS provider. The new browser checks compare the resize kind and applied outcome, not the time display. No claim of live overlap or controlled retry coverage. |
| VMaaS, E2E, QE: External IP outcomes and deployed resize plus attach | FR2-04/05 (success), FR3-08 (completed detach), FR3-09; IC-1, IC-2, IC-5 | Extend `tests/e2e/networking/vmaas/test_vmaas_networking.py` cases 10–12 for the new List/Get outcomes. This suite owns `TC-FR3-09`. Reuse its networking setup and the shared InstanceType fixture and resize helper named in the case. From OSAC root run the whole ordered suite: `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py` per `tests/e2e/AGENTS.md`. Follow the `TC-FR3-09` fallback if the overlap is too brief. | Deployed Fulfillment, operator, real AAP, KubeVirt, Netris/cudn_evpn, routed pool, guest and test credentials. Existing cases and the fallback do not verify simultaneous reporting on a deployed VM. |

Case references omit the common `TC-` prefix. Ranges refer to the listed IDs, not additional cases.

### Timing and asynchronous checks

- Local VM list timing checks use a controlled clock and verify elapsed values, not display formatting. Trigger the next completed public read separately from the clock advance. Check reconnect independently of periodic refresh, without requiring a particular refresh interval. The list must not need a Get per VM to compute time.
- To test delayed feedback and overlap, hold or release a specific source report after the first expected snapshot. Assert exact source times and record identity after each accepted report. Replay duplicates and reverse order while holding periodic refresh out of the measurement. These are deterministic source/assertion checks, not production latency guarantees.
- Existing `compute-storage` coverage polls public Get once per second and bounds each held transition by 60 seconds. Allow up to five minutes for retry launch to include unchanged engine backoff. Extend the same test gates for source times; do not wait for an uncontrolled intermediate state to appear.
- Use time limits when observing the two deployed jobs and reading their outcomes. If the overlap is too brief to catch reliably, use the `TC-FR3-09` fallback. Hold/release is optional.

## Gaps

### Requirement Coverage Gaps

- **FR-3 / FR-6:** Repeatable deployed overlap is not yet verified. The `TC-FR3-09` fallback checks IDs and outcomes for real jobs. `TC-FR3-04` checks that both operations can be reported as applying and that finishing one leaves the other’s timer unchanged.
- **FR-2 / FR-6:** Saving the confirmed AAP phase, source times, and detach completion is new work. The current `Running` entry and deletion timestamp do not supply those facts.
- **Separate QE follow-up:** A real VM provisioning retry and final failure across the deployed stack belongs to the existing [OSAC-7812](https://redhat.atlassian.net/browse/OSAC-7812) boundary. This design adds controlled compute feedback checks, not a new real-provider failure fixture.

### Interface Change Coverage Gaps

All five interface changes have planned cases. No existing installer phase proves parallel configuration changes through IC-1 and IC-5. The committed resize browser and existing CLI suites can test resize rendering; they do not demonstrate live overlap or controlled retry rendering. No new issue or completed run is assumed.

## Summary

| Metric | Count |
|---|---:|
| Total planned cases | 91 |
| Critical | 62 |
| High | 16 |
| Medium | 11 |
| Low | 0 |
| Automated | 89 |
| Manual | 0 |
| Requirements with planned cases | 6 / 6 |
| Interface changes with planned cases | 5 / 5 |
| Active test case IDs | 30 |
| Executed feature cases | 0 |

Planned reference coverage is complete. Execution readiness is partial until the new cases and fixtures exist. Existing merged tests are not treated as runs of these planned cases.
