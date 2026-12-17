# Testplan — OSAC-4333

## Overview

15 behavioral cases cover 7 PRD requirement groups and 4 interface changes. R1–R7 are local trace references for the unnumbered PRD user stories. Use an injectable clock and controlled VM feedback for integration tests, independent worker replicas for race and recovery tests, and a deployed VM for the UI, CLI and representative end-to-end power workflows. In scheduler integration cases, exercise calendar evaluation, occurrence recovery and terminal event publication with a test handler using an opaque target ID. Use the VM handler for the 0.7 authorization, conflict, precedence and observed power contracts.

## Execution grounding

| Boundary and owner | Cases | Proposed suite and procedure | Dependencies and status |
| --- | --- | --- | --- |
| Fulfillment component integration [DEV] | R1-02/03, R2–R7 | New scheduler package tests under fulfillment-service/internal/. Run go test on the owning package from fulfillment-service/. | Real PostgreSQL, injected clock and simulated VM feedback. Planned. |
| Fulfillment deployed API/CLI [DEV] | R1-01/02/03, R2-01, R3-01, R7-01 | Extend fulfillment-service/it/. Run the documented integration procedure from fulfillment-service/. | Deployed API, CLI, test tenant and Events backend. Planned. |
| Deployed VMaaS [QE] | R1-01/03, R3-01, R5-01, R7-01 | Extend tests/e2e/ VMaaS lifecycle tests using the deployed suite procedure from tests/e2e/. | Real VM and feedback, tenant admin and user, UI and CLI. Planned. |

Package paths for new suites and owning work tickets remain to be assigned. No behavioral cases have been executed.

## Test Case Index

| Requirement | Cases | Interfaces |
| --- | --- | --- |
| R1 Schedule lifecycle | 01–03 | IC-1, IC-2, IC-3 |
| R2 Tenant identity and authorization | 01–03 | IC-1, IC-2, IC-3, IC-4 |
| R3 Latest run | 01 | IC-1, IC-2, IC-3 |
| R4 Calendar handling and missed runs | 01–02 | IC-1, IC-4 |
| R5 VM completion | 01–02 | IC-1, IC-4 |
| R6 Precedence, conflicts and recovery | 01–03 | IC-1, IC-4 |
| R7 Historical outcomes | 01 | IC-4 |

## Test Cases

### R1 Schedule lifecycle

#### TC-R1-01. Manage a schedule from each tenant surface (IC-1, IC-2, IC-3)

For each entry surface, create a recurring Start on an existing VM, find it in the per-VM list, edit it to Stop with a new cron and zone, then delete it before its next due minute. Verify the same schedule ID and values on the other surfaces, the target remains, and no future action is accepted.

#### TC-R1-02. Reject invalid schedules and edits (IC-1)

Submit invalid cron, a rate descriptor, an unknown zone, an unsupported action, a missing target and an edit to the VM ID. Verify InvalidArgument or NotFound as specified and verify no invalid change appears in a list. Race two edits using the same revision and verify the stale edit returns Aborted. Hold the worker before reading a Start due at 10:00 UTC. Edit to Stop at 10:00:10 UTC and resume before 10:01. Verify the 10:00 action is Start under the retained Start grant and the next matching minute uses Stop. Repeat with explicit revocation of the retained Start grant before dispatch and verify FAILED with a permission reason and no Start write.

#### TC-R1-03. Admin discovers schedules across VMs (IC-1, IC-2)

Create schedules on two tenant VMs and another tenant's VM. As tenant admin, list and inspect both local schedules, edit one while authorized, and delete the other. Verify the foreign schedule is invisible and the edited schedule still uses the tenant execution identity.

### R2 Tenant identity and authorization

#### TC-R2-01. Enforce management and delegation permissions (IC-1, IC-2, IC-3)

Try create and edit with schedule write only, target action only, and both permissions without authority to configure the required binding. Verify each unauthorized request fails, including a guessed foreign ID. Perform an authorized edit and verify attributable creator and editor records, execution identity and target access unchanged for the human actor.

#### TC-R2-02. Check current service identity at dispatch (IC-1, IC-4)

Remove the creator from the tenant, advance to the next due minute and verify the authorized run still executes. Revoke the service identity's target grant before the following occurrence. Verify FAILED with an authorization reason in the latest result and event, with no VM write. For each race variant, restore the grant and verify it is active before dispatch. Pause the worker before it acquires its authorization lock, commit revocation, then resume dispatch. Verify FAILED with a permission reason and no VM write. Restore and verify the grant again. Pause dispatch while it holds the authorization lock and start revocation. Verify revocation waits, then let acceptance commit and verify the action can report its outcome. Also simulate unavailable authorization state and verify that no action is accepted.

#### TC-R2-03. Target deleted after schedule creation (IC-1, IC-4)

Delete the VM before a due minute. Verify FAILED with a missing-target reason, an associated event and no action accepted.

### R3 Latest run

#### TC-R3-01. Expose latest result and relevant UTC timestamps (IC-1, IC-2, IC-3)

Inspect a new schedule through all surfaces and verify absent result. Hold back VM feedback after acceptance and verify PENDING. Release matching feedback and verify SUCCESS. Run successive FAILED and MISSED cases and verify the highest occurrence replaces the displayed result. Verify UTC timestamps and reasons where applicable.

### R4 Calendar handling and missed runs

#### TC-R4-01. Spring gap and autumn fold (IC-1, IC-4)

In an IANA zone with DST, advance across a skipped local 02:30 and repeated local 01:30 using the UTC clock. Schedule an opposite action at the first valid local minute after the gap. Verify a DST MISSED outcome for the gap and verify that the valid action executes. Verify one action and one terminal outcome at the first UTC instant for the repeated minute. Repeat the fold with a worker restart between the two UTC instants.

#### TC-R4-02. Skip elapsed occurrences after worker downtime (IC-1, IC-4)

Pause dispatch across two eligible minutes and resume after both expire. Verify MISSED outcomes with timestamps and reasons, no replayed writes, and normal dispatch at the next eligible minute. In another run, hold a dispatch lock across the end of the due UTC minute. Release the lock and verify MISSED with no action accepted.

### R5 VM completion

#### TC-R5-01. Accept power intent and wait for observation (IC-1, IC-4)

Parameterize Start and Stop. Submit the due occurrence and keep the VM in its prior state. Verify PENDING after the update is accepted. Deliver a stale matching report and verify it leaves the result pending. Deliver fresh matching feedback and verify SUCCESS and a terminal event. Repeat with policy-qualifying feedback arriving after the nominal deadline and inside the reconciliation window.

#### TC-R5-02. Expire completion deadline (IC-1, IC-4)

Keep a pending VM in the wrong state through the selected policy’s reconciliation window. Verify FAILED with the expected state in the reason. Send late feedback and verify the terminal outcome stays fixed and no second action is dispatched.

### R6 Precedence, conflicts and recovery

#### TC-R6-01. Newer accepted power intent supersedes older occurrence (IC-1, IC-4)

Run with manual and scheduled superseding requests. In one variant hold the older occurrence before dispatch, accept the newer power intent and verify the older outcome is MISSED. In another accept the older action, block matching feedback, then accept the newer intent and verify the older outcome is FAILED. Verify the newer desired state remains authoritative and each terminal event carries a supersession reason. Repeat with an explicit accepted same-value manual request.

#### TC-R6-02. Arbitrate only authorized opposite actions (IC-1, IC-4)

Run two Starts and one Stop for one VM in one UTC minute with multiple worker replicas. With all authorized, verify three MISSED outcomes and no writes. Repeat after revoking the Stop grant. Verify Stop reports FAILED for authorization and both Starts can complete via a single accepted write. Verify an independent VM can dispatch in the same minute.

#### TC-R6-03. Recover across acceptance and deletion races (IC-1, IC-4)

Crash a worker before acceptance commit and after commit while the occurrence is still pending. Verify aborted work leaves no partial state and committed work resumes observation without dispatching again. Race schedule deletion against acceptance in both orders. Verify deletion before acceptance prevents a write, and an already accepted run can still publish its outcome.

### R7 Historical outcomes

#### TC-R7-01. Retrieve earlier outcomes after reconnect and publication failure (IC-4)

Finish two runs while the event relay is unavailable, restore the relay, and reconnect as an authorized tenant user. Verify the schedule shows the newer result and Events history returns both outcomes with schedule ID, stable IDs, UTC timestamps and relevant reasons. Page with size one and verify no duplicates or omissions. Inject a relay failure after send and verify retry retains the same event ID. Verify another tenant cannot retrieve the events.

## Gaps

### Requirement Coverage Gaps

All seven PRD requirement groups have cases. Exact feedback correlation and the completion deadline need confirmation before finalizing timing assertions.

### Interface Change Coverage Gaps

All four interface changes have cases. History retention boundaries and the execution-context integration need decisions before adding policy-specific assertions.

## Summary

| Metric | Covered | Total |
| --- | ---: | ---: |
| Behavioral cases | 15 | 15 |
| PRD requirement groups | 7 | 7 |
| Interface changes | 4 | 4 |
