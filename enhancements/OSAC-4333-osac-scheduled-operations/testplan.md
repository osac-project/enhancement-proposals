# Testplan — OSAC-4333

## Overview

15 behavioral cases cover 7 PRD requirement groups and 4 interface changes. R1–R7 are local trace references for the unnumbered PRD user stories. Use an injectable clock and controlled VM feedback for integration tests, independent worker replicas for race and recovery tests, and a deployed VM for the UI, CLI and representative end-to-end power workflows. In scheduler integration cases, exercise calendar evaluation, occurrence recovery and terminal event publication with a test handler using an opaque target ID. Use the VM handler for the 0.7 authorization, conflict, precedence and observed power contracts.

## Execution grounding

All locations below are proposed. No cases have been executed. DEV and QE identify the responsible workstream. Individual owners and Jira tickets remain unassigned.

| Suite | Canonical tier and owner | Proposed file and command from repository root | Dependencies and prerequisites |
| --- | --- | --- | --- |
| C | Component integration [DEV], Fulfillment persistence and VM API contracts | `fulfillment-service/internal/servers/scheduled_operations_test.go`. From `fulfillment-service/`, run `go test ./internal/servers -ginkgo.focus=ScheduledOperations`. | Real PostgreSQL test database. Simulated database clock control, worker barriers, feedback and event relay failure. |
| A | Contract [DEV], public Fulfillment API and CLI | `fulfillment-service/it/scheduled_operations_test.go`. From `fulfillment-service/`, run `go test ./it -ginkgo.focus=ScheduledOperations`. | Real deployed Fulfillment API, CLI, PostgreSQL and Events. Provision two test tenants, role fixtures and VM references. |
| V | Deployed E2E [QE], VMaaS lifecycle | `tests/e2e/vmaas/sanity/test_scheduled_operations.py`. From the monorepo root, run `uv run pytest tests/e2e/vmaas/sanity/test_scheduled_operations.py`. | Fully deployed VMaaS, UI, CLI, Kafka and Events, with real VM reconciliation and feedback. VM UI steps are manual until a browser harness is assigned. |

Scheduler component integration uses real scheduler persistence, an injected clock and a simulated Fulfillment API. Proposed command from the scheduler subproject is `go test ./internal/scheduler`. The new subproject path, storage engine and owning Jira ticket remain open. Suite C verifies the actual Fulfillment behavior supporting those tests.

### Shared fixtures

Use isolated tenants A and B, tenant A VMs A1 and A2, and tenant B VM B1. Use an authorized tenant user, a tenant admin, and a separately revocable service principal. Use UTC at 10:00 unless a case specifies another zone. The component suite can control clock and feedback. Deployed cases schedule the next usable minute and use real feedback.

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

**Story/AC** R1 · Per-VM schedule management and delete preserves target. **Priority** High. **Automation** Mixed. **Suite** A + V.

**Preconditions** A1 exists and dispatch can be observed.

**Steps**

1. Run one variant per entry surface. Create a Start schedule on A1 with a future due minute and zone Etc/UTC. Record the returned ID for that variant.
2. List schedules filtered to A1 and fetch that ID across the applicable surfaces.
3. Edit the action to Stop and move the cron to a later minute. Verify the edit by ID and delete the schedule before its next due time using the entry surface.
4. Verify Get and List reflect deletion before creating the next variant.

**Expected results** For each variant, the surfaces show that variant’s ID, target, action and updated cron. A1 remains accessible and no action is accepted after deletion.

#### TC-R1-02. Reject invalid schedules and edits (IC-1)

**Story/AC** R1 · Reject invalid input and preserve immutable target. **Priority** High. **Automation** Automated. **Suite** C + A.

**Preconditions** Create an authorized Start schedule on A1 with version 1.

**Steps**

1. Submit cron @every 1h, zone Invalid/Zone, an unsupported action and a missing target. Try editing the target to A2.
2. Send two edits with the same expected version.
3. Hold dispatch for a Start due at 10:00. Edit to Stop at 10:00:10 and resume within the minute. Repeat after explicitly revoking the retained Start grant.
4. Commit two valid edits during 10:01, first to Stop at 10:02 and then to Start at 10:02, before dispatch reads either revision.
5. Create using the VM project and name and the tenant service account name. Repeat with a name that only exists in tenant B.

**Expected results** Invalid requests return InvalidArgument or NotFound as applicable. The stale update returns Aborted. The earlier minute uses its retained Start grant or returns FAILED when it is revoked. At 10:02 the highest revision version determines the accepted action and grant. A valid name resolves to the intended VM and account IDs. A foreign name cannot bind a target or execution identity.

#### TC-R1-03. Admin discovers schedules across VMs (IC-1, IC-2)

**Story/AC** R1 · Admin tenant-wide discovery and management. **Priority** High. **Automation** Mixed. **Suite** A + V.

**Preconditions** Create schedules for A1, A2 and B1.

**Steps**

1. As tenant A admin, list schedules without a target filter and inspect the A1 and A2 entries.
2. Edit A1 with action and delegation permission and delete A2.

**Expected results** Only A1 and A2 appear in the tenant-wide list. A1 retains tenant execution authority and A2 disappears without deleting its VM.

### R2 Tenant identity and authorization

#### TC-R2-01. Enforce management and delegation permissions (IC-1, IC-2, IC-3)

**Story/AC** R2 · Require management, target and delegation authority. **Priority** High. **Automation** Automated. **Suite** C + A.

**Preconditions** Prepare users with schedule-only, action-only and combined permissions without delegation authority.

**Steps**

1. Try Create and Update for each incomplete permission set. Try Get or Update using B1’s schedule ID from tenant A.
2. Repeat Update with all required grants.

**Expected results** Unauthorized operations do not alter state. Cross-tenant requests cannot access the schedule. The successful update identifies the editor without changing human target permissions.

#### TC-R2-02. Check current service identity at dispatch (IC-1, IC-4)

**Story/AC** R2 · Tenant identity survives creator removal and respects revocation. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** A1 has a schedule and active execution grant. Restore and verify the grant before each race variant.

**Steps**

1. Remove creator access and advance to a due minute.
2. Revoke the grant before another occurrence.
3. Under the selected authorization contract, pause at the dispatch boundary and exercise both revocation and acceptance commit orders.
4. Commit acceptance, revoke the grant before status is recorded, then restart the scheduler and deliver qualifying feedback.
5. Make authorization state unavailable before acceptance in a separate variant.

**Expected results** Creator removal alone permits execution. When revocation wins, return FAILED with an authorization reason and no VM write. When acceptance wins, revocation blocks later dispatch. After restart, the scheduler recovers the accepted run, reports SUCCESS with qualifying feedback, and sends no second power write. Unavailable authority blocks new acceptance.

#### TC-R2-03. Target deleted after schedule creation (IC-1, IC-4)

**Story/AC** R2 · Deleted target fails the next run. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** Create a Start on A1 at 10:00.

**Steps**

1. Delete A1 before 10:00 and advance to the due minute.
2. Fetch the schedule and query Events by its ID.

**Expected results** The schedule remains. The occurrence is FAILED with a missing-target reason and an associated event. No VM write is accepted.

### R3 Latest run

#### TC-R3-01. Expose latest result and relevant UTC timestamps (IC-1, IC-2, IC-3)

**Story/AC** R3 · Expose latest run and relevant UTC times. **Priority** High. **Automation** Mixed. **Suite** C + A + V.

**Preconditions** Create a schedule that has yet to run.

**Steps**

1. Read the unrun schedule through API and CLI in A and through API, CLI and VM UI in V.
2. In C, accept a run and delay its matching feedback, then release qualifying feedback. In a separate run, accept Start, edit the schedule to Stop while Start is pending, then release the Start feedback. Drive later failed and missed occurrences and retrieve each latest result.
3. In A and V, schedule a Start on a stopped test VM and wait for real VM feedback. Read the completed result for the same schedule ID through API and CLI, and also through the VM UI in V.

**Expected results** Initially the result is absent. Accepted work awaiting observation is PENDING. Qualifying feedback yields SUCCESS. The pending Start still reports Start after the edit to Stop. The highest occurrence replaces the result with relevant UTC times and reasons. In deployed runs, each applicable surface reports SUCCESS for the same occurrence and agrees on its due and completion times, accounting for UI time-zone formatting.

### R4 Calendar handling and missed runs

#### TC-R4-01. Spring gap and autumn fold (IC-1, IC-4)

**Story/AC** R4 · Record spring gap and execute first autumn fold. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** Use America/New_York and a clock controlling the 2026 transitions.

**Steps**

1. Advance through March 8 at 07:00 UTC with a 02:30 Start and 03:00 Stop for A1.
2. On November 1 schedule Start at local 01:30. Restart after the first UTC match and advance through the second.

**Expected results** The skipped Start is MISSED with a daylight-saving reason. Stop remains eligible. The autumn action is accepted once at 05:30 UTC, with a single terminal event.

#### TC-R4-02. Skip elapsed occurrences after worker downtime (IC-1, IC-4)

**Story/AC** R4 · Skip elapsed occurrences. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** Schedule A1 with minute-resolution cron.

**Steps**

1. Pause dispatch over two complete due minutes and restart.
2. In another run hold a dispatch lock across the cutoff and release it after the due minute.
3. Under the agreed Update contract, pause before the guarded intent write until the due minute ends. Repeat with the write before cutoff and release the commit after cutoff.

**Expected results** Elapsed occurrences are MISSED with UTC due times and no writes. The next eligible minute can dispatch normally. The late guarded write records MISSED with no VM intent. The timely write commits one accepted action even when commit finishes after cutoff. The scheduler records the decision before advancing schedule progress.


### R5 VM completion

#### TC-R5-01. Accept power intent and wait for observation (IC-1, IC-4)

**Story/AC** R5 · Verify requested VM power state. **Priority** High. **Automation** Automated. **Suite** C + V.

**Preconditions** Parameterize Start from stopped and Stop from running. Use the agreed feedback contract for evidence-specific variants.

**Steps**

1. Advance to the due minute and observe accepted intent while the VM is in its prior state.
2. Supply qualifying observed state in C or observe the real transition in V. In C, also exercise the evidence contract when the VM already matches and no new transition occurs.
3. In C, supply obsolete evidence and, separately, feedback during the reconciliation window under the selected policy.

**Expected results** Acceptance while the VM remains in its prior state yields PENDING. Qualifying observation yields SUCCESS and an event. Obsolete, already-satisfied and grace-window evidence assertions follow the selected policy once defined.

#### TC-R5-02. Expire completion deadline (IC-1, IC-4)

**Story/AC** R5 · Report the expected state on timeout. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** Start is pending and the selected completion policy and window have been specified.

**Steps**

1. Keep feedback in the wrong state through the selected window.
2. Supply matching feedback after terminal finalization.

**Expected results** At the policy cutoff the run is FAILED and names the expected Running state. Later feedback leaves the terminal outcome fixed and does not trigger a second action.

### R6 Precedence, conflicts and recovery

#### TC-R6-01. Newer accepted power intent supersedes older occurrence (IC-1, IC-4)

**Story/AC** R6 · Respect newer accepted power intent. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** A1 has an older scheduled Stop and no qualifying confirmation yet. Parameterize a newer manual or scheduled Start.

**Steps**

1. Hold the older occurrence before dispatch and accept the newer intent.
2. Repeat with the older occurrence already accepted, then accept the newer intent before qualifying observation.
3. Repeat with an explicit accepted same-value request.

**Expected results** A prevented occurrence is MISSED. An already accepted run with no qualifying evidence becomes FAILED according to the selected supersession policy. The newer intent remains authoritative and events explain supersession.

#### TC-R6-02. Arbitrate only authorized opposite actions (IC-1, IC-4)

**Story/AC** R6 · Count only authorized same-minute conflicts. **Priority** High. **Automation** Automated. **Suite** C.

**Preconditions** Two Starts and one Stop are due for A1 at 10:00 with two worker replicas.

**Steps**

1. Run with all grants active.
2. Repeat after revoking the Stop grant. Include an unrelated due action for A2.
3. With only the two Starts due, pause just before acceptance. In separate variants delete one schedule or revoke only its grant, then resume.

**Expected results** All three authorized opposing occurrences become MISSED without a power-intent write. In the second run Stop is FAILED for authorization, both Starts can share one acceptance, and A2 dispatches independently. In each two-Start variant the remaining eligible Start produces one VM write. The deleted member has no acceptance. The revoked member reports FAILED for authorization.

#### TC-R6-03. Recover across acceptance and deletion races (IC-1, IC-4)

**Story/AC** R6 · Recover materialized and accepted work without duplicate dispatch. **Priority** High. **Automation** Automated. **Suite** Scheduler component integration plus C for the VM contract.

**Preconditions** Prepare controllable worker barriers, a retained revision and prior VM intent. Resolve the VM Update contract before finalizing ambiguous-response assertions.

**Steps**

1. Persist a due group and restart before dispatch. In another variant, disconnect the worker, make two edits effective in different UTC minutes, then reconnect with only the latest spec in List. Recover through the agreed source. For grouped Watch, also crash after delivery but before persisting a revision. Check replay or gap detection before dispatch resumes.
2. Stop before VM Update and recover both within and after the eligible minute.
3. Commit VM Update and drop its response. Recover via the proposed execution ID and agreed acceptance evidence. Repeat with a newer write or target deletion before recovery. In another variant, interrupt status publication.
4. Use two Starts for one VM. Crash after recording the group decisions and again after projecting only the first schedule status. Resume and inspect both schedules.
5. Under the agreed acceptance contract, pause after the scheduler reads the schedule. Commit deletion before VM acceptance. Repeat with acceptance committed first. If a finalizer is selected, verify that deletion blocks new dispatch while an accepted run reports its outcome. Exercise bounded cleanup after worker failure.

**Expected results** The group and revisions survive restart. List alone cannot resolve the revision gap. Affected dispatch and progress pause while the gap is unverified. After recovery, expired occurrences use their actual revisions and report MISSED without catch-up. Under the agreed Update contract, recovery preserves newer intent and resumes observation of accepted work without another power write. Recovery completes partial status projection for both members. Schedule deletion before acceptance blocks dispatch. Prior acceptance can still report its outcome.

### R7 Historical outcomes

#### TC-R7-01. Retrieve earlier outcomes after reconnect and publication failure (IC-4)

**Story/AC** R7 · Retrieve earlier outcomes through Events. **Priority** High. **Automation** Automated. **Suite** C + A + V.

**Preconditions** A tenant A schedule can complete two runs. Use a real Events surface in A and V.

**Steps**

1. In C, keep the 10:00 run pending, record the 10:01 run as MISSED and then finalize 10:00 with qualifying feedback. Read the schedule and capture its terminal Watch snapshot. Compare a successful status Update reporting MISSED with the MISSED outcome on the object.
2. Halt the relay, complete two runs and restore publication. Inject failure after send.
3. Once maintainers confirm the history contract, reconnect after two runs in A and V and retrieve the outcomes by schedule ID. Repeat after schedule deletion and as tenant B. If audit history is selected, verify its link to the corresponding Events outcomes.

**Expected results** Once the event representation is agreed, verify the late terminal event reports 10:00 SUCCESS. The schedule still shows 10:01 MISSED as its latest run. Relay retry keeps its event ID. Once history is defined, verify both expected outcomes within retention, with schedule association, UTC timestamps and applicable reasons. Tenant B receives no outcomes.

## Gaps

### Requirement Coverage Gaps

All seven PRD requirement groups have cases. Exact feedback correlation and the completion deadline need confirmation before finalizing timing assertions.

### Interface Change Coverage Gaps

All four interface changes have cases. History retrieval and retention boundaries and the execution-context integration need decisions before adding policy-specific assertions.

Confirm revision replay and the VM Update and authorization contracts before finalizing recovery, cutoff, deletion, revocation and supersession assertions. Historical retrieval remains open.

## Summary

| Metric | Covered | Total |
| --- | ---: | ---: |
| Behavioral cases | 15 | 15 |
| PRD requirement groups | 7 | 7 |
| Interface changes | 4 | 4 |
