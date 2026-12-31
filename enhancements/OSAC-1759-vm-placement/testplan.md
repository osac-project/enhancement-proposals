# Testplan — OSAC-1759

## Overview

- **Feature:** VM Placement for Related ComputeInstances. Target: OSAC 0.7, OCP 4.22 and matching CNV 4.22. Implementation baseline: OSAC `2827047f3`.
- **Coverage:** 27 planned cases, none run. R1–R6 cover the six behavioral PRD stories in order. R7 is documentation-only.
- **Backend interfaces:** IC-1 ComputeInstances; IC-2 CLI; IC-4 private placement feedback; IC-5 hub ComputeInstance and AAP job input; IC-6 PlacementGroups.
- This plan tests the public API and CLI. The console uses the same API; UI testing belongs to the UI workstream.

### Test boundaries and prerequisites

| Tier | Suite or proposed extension | Real dependencies | Controlled or missing dependencies |
|---|---|---|---|
| F — DEV Fulfillment integration | Extend `fulfillment-service/it/it_compute_instance_update_test.go` and CLI harness; after Kind installation run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` | Deployed API, auth, PostgreSQL, CLI and hub API for projection tests | Control private feedback, transaction order and downstream reconciliation. No CNV. |
| O — Operator Envtest [DEV] | Extend `osac-operator/internal/controller/computeinstance{,_feedback}_controller_test.go`; `make -C osac-operator test` | Envtest API server and etcd | Fixture KubeVirt CRDs, controlled job engine, Fulfillment client and provider events. No scheduler or guest. |
| A — DEV AAP integration | Extend `osac-aap/tests/integration/targets/compute_instance_create/`; `make -C osac-aap test` | VM role, Kind API and persisted VM template | Fixture VM/CDI CRDs, no AAP controller or KubeVirt. Verify actual manifest, not just task success. |
| Q — QE deployed VMaaS | Extend `tests/e2e/vmaas/regression/lifecycle/` with `test_vm_placement.py`; from OSAC root run `uv run pytest -n 0 tests/e2e/vmaas/regression/lifecycle/test_vm_placement.py` once implemented | Real API, database, hub, operator, AAP, workload scheduler, CNV and guest | No substitute for live placement. Privileged test identity requests independent migrations; tenants use OSAC only. |

**Q setup:** Use an authorized disposable deployment with at least three eligible migration-compatible workers, compatible CPUs, shared migration-capable storage and working network. Verify an ungrouped control can start and migrate. Record OCP/CNV builds, controller image digest and rollout strategy. Constrain eligible workers through test fixtures, not tenant inputs. Clean up only test resources: detach or delete test VMs, then delete their empty groups.

**Evidence:** For each scheduling assertion record desired membership, group IDs on the hub ComputeInstance, resolved rules in the AAP job input, VM template, VMI fields, actual launcher labels and affinity, chosen worker and public outcome. Check guest probes and VM/VMI identity when testing non-disruption. For scheduling assertions, verify the effective settings rather than assuming an edit has reached a running VMI. Inspect the VM template, then the VMI and launcher on a fresh start. A missing template update fails the AAP check. If a running instance retains old settings, record native behavior and verify OSAC does not force a restart or misreport the result. Use bounded waits, not sleeps. No fixed propagation SLA or API-commit cutoff is assumed.

### Execution and ownership matrix

| Owner and behavior | Stories / interfaces | Cases and tier |
|---|---|---|
| Fulfillment: scoped CRUD, references, versions, projection and feedback writes | R4–6 / IC-1,4,5,6 | F: R4-04, R5-01, R5-04, R6-01–05 |
| Operator: desired config changes, retries, current provider state and feedback | R4–6 / IC-4,5 | O: R4-04, R4-05, R4-06, R5-04, R6-03 |
| AAP: merge and remove OSAC placement settings without changing other settings | R2,4 / IC-5 | A: R2-01, R4-03 |
| Public API and CLI: equivalent operations, redaction and reasons | R5,6 / IC-1,2,6 | F: R6-01,02,04 |
| VMaaS: CNV provider contract and tenant outcomes | R1–6 / IC-1,2,4–6 | Q: all Q-tagged cases. Use the deployed suite above. No existing qualifying CNV placement contract or runner identified. |

Create groups and member VMs in the same tenant and project unless testing rejection. Assign VMs by group ID. Read membership IDs from the VM and placement results from the referenced groups. Allow the normal feedback loop to run before asserting a lifecycle outcome. Use standard `metadata.version` for locked Fulfillment writes. Each independently retried migration is a new provider request.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-R1-01 | First member and later peer | IC-1,5 | critical |
| TC-R1-02 | Concurrent first starts | IC-5 | critical |
| TC-R1-03 | No remaining active peer | IC-5 | critical |
| TC-R1-04 | Required together with already split peers | IC-1,4,5 | critical |
| TC-R2-01 | Either member restarts | IC-1,5 | critical |
| TC-R2-02 | Placement excludes another project's VMs | IC-5 | high |
| TC-R3-01 | Required separation cannot fit | IC-1,5 | critical |
| TC-R3-02 | Preference cannot fit | IC-1,5 | critical |
| TC-R3-03 | No compliant migration target | IC-4,5 | critical |
| TC-R3-04 | Preference influences feasible placement | IC-5 | high |
| TC-R3-05 | Overlap: app with cache and apart from replica | IC-1,5,6 | critical |
| TC-R3-06 | Conflicting required groups, then a preference | IC-1,4,5,6 | critical |
| TC-R4-01 | Membership edit during independent migration | IC-4,5 | critical |
| TC-R4-02 | Best-effort edit, then placement after propagation | IC-4,5 | critical |
| TC-R4-03 | Relax old required separation without moving a peer | IC-5 | critical |
| TC-R4-04 | Retry latest desired config after interruption | IC-4,5 | critical |
| TC-R4-05 | AAP temporarily unavailable | IC-4,5 | high |
| TC-R4-06 | Placement after migration handoff | IC-4,5 | critical |
| TC-R5-01 | Delayed feedback crosses an edit | IC-1,4 | critical |
| TC-R5-02 | Mixed pairs, then stopped peers | IC-1,4 | high |
| TC-R5-03 | Capacity blocks an unrelated attempt | IC-4 | high |
| TC-R5-04 | Late result with unchanged membership | IC-4 | high |
| TC-R6-01 | Cross-client group and membership operations | IC-1,2,6 | critical |
| TC-R6-02 | Project-scoped membership and authorization | IC-1,2,6 | critical |
| TC-R6-03 | Invalid, stale and forged writes | IC-1,4,5,6 | high |
| TC-R6-04 | Detach, swap or delete a member | IC-1,2,6 | high |
| TC-R6-05 | In-use guards versus first attachment | IC-1,6 | critical |

## Test Cases

### R1: Keep related VMs together

#### TC-R1-01: First member and later peer
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-5 | critical | automated |

**Q.** Assign stopped A and B to a required-together group. Start A alone and read status. After its guest serves, start B. **Expect:** A starts without B (`pending/waiting_for_peers`). Both guests then serve on the same worker and the group reports `met`. Repeat with reversed start order.

#### TC-R1-02: Concurrent first starts
| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Q.** With two eligible workers and no active peers, release both starts together under required-together. Inspect both launchers and the guest workers. **Expect:** both run on one worker; neither waits indefinitely for the other. For the overlap check, put A in a second required-together group with a stopped VM. Verify both group labels and terms on A’s launcher. Compare each group’s reported outcome with the actual running pairs; do not require OSAC to pick a worker.

#### TC-R1-03: No remaining active peer
| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Q.** Start A; put B's required-together launcher in the scheduling queue while a controlled capacity shortage prevents binding. Stop A, confirm its launcher is gone, then restore capacity. **Expect:** with no active peers B can start alone. `pending/waiting_for_peers`, not `unmet`. No rule edit or disruption to a guest is needed.

#### TC-R1-04: Required together with already split peers
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4, IC-5 | critical | automated |

**Q.** Start A and B on different workers. Assign both and stopped C to one required-together group. Wait for the labels and affinity to take effect. Keep a third worker available throughout.
1. Start C while either member's worker can host it. **Expect:** C runs on one of those two workers. A and B stay in place. The group reports `partly_met`: one of three pairs shares a worker.
2. Stop C. Leave capacity for C only on the worker with no group member, without disrupting A or B. Verify an ungrouped control fits there. Start C again. **Expect:** its launcher stays unscheduled despite the spare worker. Restore capacity on one member's worker; C can run there.
3. Repeat the spare-worker setup with a preferred-together replacement group. **Expect:** C runs on the third worker. Its start succeeds and the group reports `unmet`: no pair shares a worker.

### R2: Keep related VMs apart

#### TC-R2-01: Either member restarts
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-5 | critical | automated |

**A + Q.** Assign A and B to required-separate. In A, inspect template labels and hard anti-affinity after the role applies the VM. Preserve fixture node restrictions, non-OSAC affinity and unrelated labels. Reapply identical input and verify no changes or restart request. In Q, explicitly restart each VM in turn while its peer serves. **Expect:** each replacement VMI runs apart from its peer and the group reports `met`.

#### TC-R2-02: Placement excludes another project's VMs
| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | automated |

**Q.** Create same-named required-separate groups in two projects of one tenant. Start A in the first group on one worker and C in the second group on the only other eligible worker. Start B in A's group. **Expect:** B can share C's worker but cannot share A's. The first group reports `met`; the singleton second group reports `pending/waiting_for_peers`. Neither group's output names a worker.

### R3: Required blocks placement; preferred does not

#### TC-R3-01: Required separation cannot fit
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-5 | critical | automated |

**Preconditions:** Q; one eligible worker, spare capacity otherwise sufficient for two VMs. An unruled control starts there.
1. Start the second member with required separation from the running first member. Observe a real scheduling attempt.
2. Keep the block through the role's readiness deadline; then add an eligible worker to the test fixture.

**Expected:** The second VM does not start on the occupied worker. With only one running member, the group reports `pending/waiting_for_peers` and lists the second VM as waiting to start with reason `no_compliant_placement`. Once it runs on a compliant worker, the group reports `met` and clears the waiting entry.

#### TC-R3-02: Preference cannot fit
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-5 | critical | automated |

**Preconditions:** Q; fresh pair and same single-worker capacity as TC-R3-01.
1. Start B with preferred separation from A. Inspect the launcher term and guest probes.
2. Read both VMs' group IDs, then read the referenced group.

**Expected:** Both guests serve on the single worker. The launcher has a preferred term, not a hard filter. The group reports `unmet` and lists both VM IDs, each once, with the reason “VMs not separated.” Neither VM is reported as waiting to start.

#### TC-R3-03: No compliant migration target
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Q.** Run a required-together pair on one worker. Confirm a control can migrate to another worker. Independently request migration of A and probe its source guest. Then create a preferred-together replacement and swap both members. Inspect the running VMI. If it retains old settings, record that behavior and explicitly restart the test VM with its peer before the next independent migration. Retry migration of A under the observed preferred settings with unchanged capacity. **Expect:** while the first target cannot schedule, current placement remains `met`. The group lists A as waiting to migrate with reason `no_compliant_placement`. When the migration ends, the entry clears. The source stays available during the block. After relaxation, migration succeeds. A generic timeout is not proof.

#### TC-R3-04: Preference influences feasible placement
| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | automated |

**Q.** Use two feasible workers with a verified tie on other scheduling scores, or mark inconclusive. Start B with preferred-together beside A. Stop B, switch both to preferred-separate, wait for provider application, then start B again. **Expect:** actual launcher terms are preferred; B runs with A first, then apart. Both results say `met`.

#### TC-R3-05: Overlap: app with cache and apart from replica
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-5, IC-6 | critical | automated |

**Q.** Run `cache` on worker 1 and `app-2` on worker 2. Put `app` in required-together `app-cache` and required-separate `app-replicas`. Check both rules on its launcher. Restart each peer in turn. **Expect:** `app` stays with `cache` and apart from `app-2`; both groups report `met`. Restarting a peer does not move `app`.

#### TC-R3-06: Conflicting required groups, then a preference
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4, IC-5, IC-6 | critical | automated |

**Q.** A and B share a required-together and a required-separate group. Each alone is feasible on the two available workers. With A running, start B. Stop the blocked B, replace its required-separate group with a preferred-separate group that includes A, then start B after application. **Expect:** the first edit was legal but the combined requirements blocked placement. Attribute the block to the combination. In the second run B serves with A; required-together is `met`, preferred-separate `unmet`.

### R4: Apply edits asynchronously without moving running VMs

#### TC-R4-01: Membership edit during independent migration
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Q.** Request an independent migration of A. While it is underway, attach A to a group with B. Keep old and new placements feasible. Observe migration UID, guest continuity, pending status and later group evaluation. **Expect:** the edit does not cancel, restart or trigger a second migration. KubeVirt may render the target with either set of affinity settings. Never present old feedback as the new result.

#### TC-R4-02: Best-effort edit, then placement after propagation
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Q.** Place A and B on different workers. Hold delivery of A's new required-together membership to the workload cluster. Verify the new membership and `pending/applying_rule` through OSAC. Independently migrate A while its VMI still has the previous rules; use a fixture where those rules allow a different target. Release delivery and check the updated VM template. Record which settings KubeVirt uses on the next independently requested migration. If the running VMI retains old affinity, record that branch instead of requiring a live update. Also start a previously stopped VM from the updated template with B's worker eligible. **Expect:** the edit alone starts nothing. An operation during the delay may use the previous rules. After application, the actual new launcher uses required-together and runs with B. No old result becomes current.

#### TC-R4-03: Relax old required separation without moving a peer
| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**A + Q.** Run A and B apart with required separation. Switch both to a replacement required-together group, keeping A's original launcher running. In A verify that replacing and then clearing the last membership removes only OSAC terms and labels. In Q, inspect A's existing launcher and restart B explicitly. **Expect:** A keeps its VMI UID, worker and serving guest. If A's old anti-affinity or labels still prevent co-location, OSAC reports the observed result without forcing A to restart. Once both VMs use the new settings, B can join A and the replacement group reports `met`.

#### TC-R4-04: Retry latest desired config after interruption
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**F + O.** Stop downstream reconciliation, attach B to A's group, then detach B before downstream recovery. Resume projection and restart the operator with a delayed completion for the older job. Inspect hub objects, job input and public status. **Expect:** affected VMs converge to the latest configuration including the removed membership; stale job completion neither restores a detached group nor clears pending. Reconciliation does not set a restart or migration request.

With the rule already applied to the last member, pause AAP and detach the VM. Verify the VM no longer lists the group. Try deleting the empty group; expect `FailedPrecondition`. Restart the operator and verify the group still reports the VM ID and “Waiting for placement rule removal.” Resume AAP. Once the old settings are gone from the template, verify the entry clears and the empty group reports `pending/waiting_for_peers`. Retry deletion; expect success.

#### TC-R4-05: AAP temporarily unavailable
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | high | automated |

**O + Q.** Make the job engine unavailable while attaching two VMs that already run apart to a required-separate group; probe an existing guest and independently schedule an already-provisioned ungrouped control. Restore the engine and observe effective provider configuration. **Expect:** the group stays `pending/applying_rule` despite matching VM locations. The existing guest stays available; independent scheduling does not depend on OSAC availability. Once both templates reflect the saved rule, feedback reports `met` without a guest restart.

#### TC-R4-06: Placement after migration handoff
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**O + Q.** Start A and C on different workers, then assign them and stopped B to one required-together group. Wait for provider application. Request A’s migration with `addedNodeSelector` restricted to C’s worker. Use KubeVirt VM instance observations for operator feedback in O; observe the real handoff in Q. Start B after A serves on C's worker and its source launcher is gone. **Expect:** feedback counts A once throughout. B joins both peers; no obsolete source location is reported as current.

### R5: Show current outcome and tenant-safe reason

#### TC-R5-01: Delayed feedback crosses an edit
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | critical | automated |

**Preconditions:** F with real database. Hold an operator feedback write for a `met` group after reading its `metadata.version`.
1. Attach a third VM. Check its update response and the other VM reads: each returns only its own group IDs for placement. Before re-evaluation, read the pending result via group Get/List. Release the old locked write.
2. Retry from the current group and fresh VM observations. Repeat with an attach and detach before releasing the old write: membership returns to its original value, but one VM has since moved.
3. After evaluation, edit only a member VM's description. Read placement status again.

**Expected:** Each membership edit shows pending immediately, even when the group was already pending. The delayed write returns `Aborted` in both runs. Fresh evaluation reports the actual placement, including a mismatch. Editing the description leaves that result unchanged.

#### TC-R5-02: Mixed pairs, then stopped peers
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | high | automated |

**Preconditions:** Q; A and B share a worker, C runs on another.
1. Attach all three to a preferred-separate group. After evaluation, expect `partly_met`: two of three pairs are apart. The affected list names A and B once each with the reason “VMs not separated.” It excludes C.
2. Stop B. After normal feedback, expect `met` for A and C with no affected VMs. Stop C. Expect `pending/waiting_for_peers` with no mismatch or waiting-to-start entries; a stopped VM is not waiting to start.

#### TC-R5-03: Capacity blocks an unrelated attempt
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Preconditions:** Q; a compliant worker exists but a test capacity constraint prevents startup.
1. Start the member. Observe a generic scheduler failure, then remove only the capacity constraint.
2. Read placement status before and after a successful bind.

**Expected:** No `no_compliant_placement` based solely on generic `Unschedulable`. The group names the waiting VM without blaming the placement rule. After bind, the waiting entry disappears and the group outcome reflects the actual pair. No raw diagnostics leak.

#### TC-R5-04: Late result with unchanged membership
| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Preconditions:** O for VMI events and F for compare-and-write. Hold a feedback write based on an earlier provider observation. Do not change membership.
1. Stop a member. Allow normal feedback to record `pending/waiting_for_peers` on the group because only one VM is still running. Do not submit a separate pending update for the stop.
2. Release the delayed pre-stop write after that result is saved. On conflict, evaluate current observations again and read the group outcome.

**Expected:** With only one active member the result remains `pending/waiting_for_peers`. Retrying after a fresh resource read does not make old evidence current.

### R6: Equivalent public API and CLI operations under existing permissions

#### TC-R6-01: Cross-client group and membership operations
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-6 | critical | automated |

**Preconditions:** F deployed API and CLI; Q for actual outcomes. Ordinary Tenant User with existing ComputeInstance edit access; no admin grant.
1. Create an empty group via API. Change mode and strength while empty via CLI. Assign one VM on Create and another on Update using different clients.
2. Read each VM's group IDs and follow them to the group result through the public API and CLI after commit and after placement.

**Expected:** The API and CLI show the same memberships and group result. Group reads report affected or waiting VMs, not a full membership list. VM Get/List includes neither peer lists nor a separate placement status. Current status is pending before evaluation. No location details or tenant migration operation.

#### TC-R6-02: Project-scoped membership and authorization
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-6 | critical | automated |

**F.** Create groups in projects A and B of one tenant and in project A of a second tenant.
1. As a tenant admin who can read both local groups, assign a project A VM to its own group. Try creating a second A VM with the B group. Try replacing the first VM's list with both group IDs.
2. Repeat the invalid assignment with the other tenant's group ID and a missing ID. Compare public API and CLI outcomes.
3. As a project A reader, check group and VM Get/List, then try editing membership. As a tenant editor, try group creation in the platform `shared` tenant.

**Expected:** The local assignment succeeds. Each invalid reference returns `NotFound`, including for the admin. No VM is created by the rejected Create; the rejected Update leaves membership and placement status unchanged. The reader sees only authorized resources and cannot edit. No platform-shared group is created.

#### TC-R6-03: Invalid, stale and forged writes
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4, IC-5, IC-6 | high | automated |

**F + O.** Submit duplicate IDs, invalid enums, caller-supplied placement status and competing replacements at the same VM version. Replay a no-op at the latest version. Supply forged group labels in user-controlled inputs and submit private feedback from an out-of-scope identity. **Expect:** invalid values return `InvalidArgument`; one conflicting write succeeds, the other gets `Aborted`; no-op preserves membership and placement feedback. Neither reserved labels nor placement feedback can be forged through tenant inputs or out-of-scope private access.

#### TC-R6-04: Detach, swap or delete a member
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-6 | high | automated |

**Preconditions:** F; `database-replicas` requires separation for `db-1`, `db-2`, `db-3`. Create an empty replacement with preferred separation. Hold evaluation and a pre-edit feedback message.
1. Patch an unrelated `db-1` field, then swap `db-1` to the replacement in one masked update. Take concurrent consistent reads before and after commit.
2. Explicitly clear `db-2`'s group set. Delete `db-3`. Inspect both group results and surviving VMs' references, deliver old feedback, then reuse the empty original group. Compare public API and CLI reads.

**Expected:** Omission preserves membership. Every committed snapshot shows `db-1` in exactly one of those two groups. After the swap, only `db-2` and `db-3` share required separation; there is no cross-group guarantee. Both groups report pending without outdated per-VM reasons. Clear and VM deletion affect no other memberships. A singleton and then an empty group persist. Late feedback cannot restore detached entries or old results.

#### TC-R6-05: In-use guards versus first attachment
| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-6 | critical | automated |

**Preconditions:** F; real PostgreSQL and two authorized clients. Use transaction barriers and independent fresh groups for each race.
1. With a single stopped member, try mode and strength updates and Delete. Detach the VM; verify both rule edits now work. Once rule removal is complete, verify explicit deletion succeeds.
2. Race the first attachment against a rule edit, then separately against deletion. Force each lock order. Read stored references, group state and returned status.

**Expected:** All in-use mutations fail with `FailedPrecondition` and change nothing. If attachment wins, edit/delete fails. If edit wins, the VM joins under the edited rule. If deletion wins, attachment fails without a dangling reference. Stopping a VM never unlocks its group.

## Gaps

- **R7:** Review tenant docs for best-effort application, non-disruptive edits, required versus preferred, pending and blocked outcomes, project-scoped membership, in-use guards, overlap, group replacement and both usage examples. Check that docs distinguish a successful start beside one member from the split group's `partly_met` result. No runtime case for documentation alone.
- **Provider:** Fixtures cannot prove guest continuity, first-member placement, scheduling with split peers, or live changes to peer labels and old launcher restrictions. Q cases require deployed stock CNV 4.22, suitable topology and an independent provider identity. Missing prerequisites mean **not qualified**, not passed. A rule that reaches the scheduler but fails a required constraint is a design gap, not propagation delay.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 27 |
| Critical / high / medium / low | 19 / 8 / 0 / 0 |
| Automated / manual (planned) | 27 / 0 |
| Behavioral requirements with cases | 6 / 6 |
| Backend interfaces with cases | 5 / 5 |
