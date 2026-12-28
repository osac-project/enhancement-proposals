# Testplan — OSAC-7339

## Overview

- **Feature:** OSAC-7339 — DiskImage Pull-Secret References.
- **Status:** Review draft dated 2026-12-22; Version Skew / CDI ≥ v1.65.0 requirement PROPOSED (VMaaS confirms CDI wiring). Accept-time **saved Secret choice** locks the OSAC Secret **id** on the CI; bytes are copied on first successful target Secret write; after the target exists, retries reuse the target copy. AAP `Secrets.Get` uses the CI choice (does not re-select from DiskImage); DiskImage is still read for the registry URL. No hub handoff Secret. Private `PullSecretReady` clears the delete hold asynchronously (does not gate DV create); source delete may succeed before DataVolume populate finishes. Not implementation-ready. No planned feature tests executed.
- **Total test cases:** 20.
- **Requirements covered:** 8 of 9 LOCAL requirements have behavioral cases; L9 requires the separate editorial review recorded under Gaps.
- **Interface changes covered:** 6 of 7; IC-7 documentation review is not a behavioral test.
- **Source:** merged [PRD](prd.md) and [design](design.md). L1–L9 are local
  review IDs mapped from PRD In Scope, not PRD FR/NFR labels.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-L1-01 | API configure/change/clear | IC-1 | critical |
| TC-L1-02 | CLI reference lifecycle | IC-1 | high |
| TC-L1-03 | UI reference lifecycle | IC-1 | high |
| TC-L2-01 | Reject invalid or unauthorized references | IC-1 | critical |
| TC-L3-01 | Complete-secret selection without supplementation | IC-2, IC-5 | critical |
| TC-L3-02 | Empty selection supplies no credential | IC-2 | medium |
| TC-L4-01 | Create before provisioning and mutate source | IC-2 | critical |
| TC-L4-02 | Concurrent image patch/delete versus create | IC-2, IC-4 | critical |
| TC-L4-03 | Existing secret-content update compatibility | IC-2, IC-5 | high |
| TC-L4-04 | Saved Secret choice vs target copy on retry | IC-2, IC-5 | critical |
| TC-L5-01 | Protected provider image inheritance | IC-3, IC-5 | critical |
| TC-L5-02 | Identity/presence oracle and explicit reuse denial | IC-3 | critical |
| TC-L5-03 | Provisioner transport confidentiality | IC-5, IC-6 | critical |
| TC-L6-01 | Tenant reference redaction and masked update | IC-1, IC-3 | high |
| TC-L7-01 | Independent active-image deletion guards | IC-4 | critical |
| TC-L7-02 | Failed deletion/server-owned marking | IC-4 | critical |
| TC-L8-01 | Create versus source deletion | IC-2, IC-4 | critical |
| TC-L8-02 | Retained credential survives import retry | IC-2, IC-5, IC-6 | critical |
| TC-L8-03 | Success releases acquisition retention | IC-4, IC-5 | critical |
| TC-L8-04 | Worker recovery and population-complete cleanup | IC-4, IC-5 | high |

## Test Cases

The planned tiers and harnesses for each ID are mandatory in the evidence matrix below. In API-only cases provider behavior is omitted, not implied passing. Race tests use explicit barriers at actual request/transaction boundaries and bounded request completion under the suite timeout; no sleep-based scheduling or fallback reconciliation is accepted as evidence. For deployed cases wait on the documented public provisioning terminal condition within the environment's configured provisioning timeout; that timeout and supported runtime must be recorded before execution. No PRD latency target is invented.

### L1: Authorized DiskImage configuration via API/CLI/UI

##### Shared Preconditions

- Provider and tenant admin identities, permitted typed pull secrets A/B and image-write authority; retain a separate no-write identity. Existing APIs run against real PostgreSQL; UI/CLI use authenticated public APIs.

#### TC-L1-01: API configure/change/clear

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps
1. Create provider and tenant DiskImages with A through the public API and read back as authorized admins.
2. Patch to B, then explicitly clear using the update mask; read after each action.
3. Repeat a write as the no-write identity.

##### Expected Results
- Authorized reads return A, then B, then an absent reference; denied write returns PermissionDenied and does not change the authorized readback.

#### TC-L1-02: CLI reference lifecycle

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** 1. Run the implemented documented configure/change/clear CLI operations against a permitted tenant image. → 2. Read after each operation using structured and normal output.
**Expected:** Both formats show the authorized current reference or its explicit absence after clear, matching API readback.

#### TC-L1-03: UI implementation — DiskImage pull-secret lifecycle

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** 1. Select A, change to B, then clear with the details-page pencil editor, saving each operation. → 2. Reload after each save. → 3. As a caller that cannot discover a configured Secret, open the same DiskImage details and editor. → 4. Open the `?` help content.
**Expected:** The persisted UI state matches each authorized selection and the final empty configuration. A redacted configured reference renders only a non-linking “Configured” state; it exposes no Secret identity, does not prefill the editor, and does not grant selection permission. The help content explains credential use and new-VM-only behavior without a private-registry warning.

### L2: Immediate existence/type/authority validation

#### TC-L2-01: Reject invalid or unauthorized references

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Preconditions
- Authorized image writer and valid image; fixtures include opaque wrong-type secret, marked-deleting secret and foreign/protected secret. The explicit caller supplies each ID deliberately; do not discover protected IDs through the product.

##### Steps
1. Submit create and patch with malformed reference, nonexistent ID, wrong type, deleting target, foreign secret and protected explicit target.
2. Read the image through the same authorized surface after each rejection.

##### Expected Results
- Each operation rejects before accepted success. Malformed references, missing/wrong-type targets in a caller-discoverable scope, and unknown/inaccessible (including protected/undiscoverable) explicit targets all use **`InvalidArgument`** with the same generic “not found” style as other Secret refs — do **not** distinguish hidden vs nonexistent via `PermissionDenied`. Marked-deleting uses `FailedPrecondition` only where that shared helper mapping already exists; otherwise the same `InvalidArgument` path is acceptable. Existing selection is unchanged and no hidden resolved identity appears in responses. This one scenario covers all rejection categories, not separately counted parameterized rows.

### L3: One complete selected secret or no DiskImage credential

##### Shared Preconditions

- Isolated registry challenge endpoint records which test identity authenticates; credentials A and B contain disjoint registry authorization. Environment records and isolates node/default credentials so fallback cannot accidentally satisfy the image challenge.

#### TC-L3-01: Complete-secret selection without supplementation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-5 | critical | automated |

**Steps:** 1. Provision image using A where only B can authorize the image; repeat with A authorizing it. → 2. Observe terminal provisioning and registry authentication audit without logging credential values.
**Expected:** The first attempt fails authentication without B supplementation; the second succeeds using only A's identity.

#### TC-L3-02: Empty selection supplies no credential

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | medium | automated |

**Steps:** 1. Create an instance from an empty-reference public image and provision it. → 2. Inspect the isolated registry authentication audit.
**Expected:** Acquisition succeeds without any DiskImage credential identity being used; no OSAC-selected-secret indicator appears in the instance response.

### L4: Creation-time selection and unchanged content-update rules

##### Shared Preconditions

- A/B authorize distinct fixture registries or distinguishable authentication principals. Pause asynchronous provisioning using a test-controlled barrier, not by delaying creation. Public instance create and actual PostgreSQL remain real.

#### TC-L4-01: Create before provisioning and mutate source

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

##### Steps
1. Create I1 from image using A and I0 from an empty image; confirm create accepted before provisioning starts.
2. Set both images to B; create I2. Clear the source and create I3.
3. Release provisioning and observe registry authentication for each instance.

##### Expected Results
- I1 uses A, I0 remains without a selected secret, I2 uses B, and I3 remains empty; no instance exposes internal selection fields. Final acquisition outcomes distinguish selections, not private database assertions.

#### TC-L4-02: Concurrent image patch/delete versus create

Distinct from TC-L8-01: this case is DiskImage revision/delete vs create
ordering; L8-01 is Secret delete / acquisition-hold races.

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-4 | critical | automated |

**Steps:** 1. Force both commit orders for image patch versus create and server-delete marking versus create using request barriers. → 2. Provision any accepted instances and retry a later create.
**Expected:** Patch yields one complete old/new selection consistent with ordering; deletion winning rejects creation, while creation winning retains its accepted selection. No mixture or accepted unprotected acquisition occurs.

#### TC-L4-03: Existing secret-content update compatibility

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-5 | high | automated |

**Steps:** 1. Run the existing content-update contract against the selected Secret backend before and after enabling this feature, with source identity unchanged. → 2. Compare accepted updates and subsequent acquisition outcomes.
**Expected:** Existing permitted/refused updates and documented reader behavior remain identical; changing content never reselects a different source Secret. The inspected baseline writes permitted Vault updates and fetches current content; HUB fetches the current referenced object and rejects nonempty OSAC data updates. This case proves ordinary update/read compatibility; retry saved-choice vs target-copy behavior is TC-L4-04.

#### TC-L4-04: Saved Secret choice vs target copy on retry

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-5 | critical | automated |

##### Additional Preconditions

- Decided design policy (when credentials are copied):
  - **Before first successful target write:** first successful
    `Secrets.Get` + target Secret write may use **current** contents of
    the accept-time saved Secret id.
  - **After target Secret exists:** retries and AAP DV create reuse
    the **target copy only** — do not re-fetch the OSAC Secret and do
    not re-select the Secret from DiskImage (URL lookup from DiskImage
    remains allowed). Even if the source Secret still exists and its
    contents were updated to B, authentication must use the target copy.
  - Same saved Secret **identity** throughout (not a DiskImage
    reselection).
- Keep synthetic credentials A and B both valid at the controlled registry.
  Pause/fail deliberately around the target-write boundary. This fixture
  controls credential validity; it does not claim real-world rotation
  always leaves A usable. Clear/remove active DiskImage guards before
  source-delete steps so image delete-protection does not mask retention
  behavior.

##### Steps
1. Accept a VM with saved Secret choice A; ensure the target Secret
   has copied A. While a first population attempt using those credentials
   is active or about to retry, update the same OSAC Secret to B via
   permitted existing methods (source still exists).
2. Fail the first attempt; start the next initial attempt **after** the
   target Secret already exists; observe which registry principal
   authenticates.
3. Separately: write target Secret with A, clear DiskImage references,
   delete the OSAC Secret, then fail and retry initial acquisition;
   observe authentication and that retry can still complete from the
   target copy.

##### Expected Results

| Decision point | Expected registry-observable outcome |
|---|---|
| Attempt already running with A when B is written | No automatic hot-reload of the in-flight attempt is required. |
| Next initial attempt **after target exists**, source still present with B | Uses **target copy A** — not live B; no DiskImage Secret reselection. |
| Next initial attempt after source deleted (image guards cleared) | Uses **target copy A**; retry remains possible; no fallback to a different Secret. |

Once initial DataVolume population is ready, this scenario does not start
new acquisitions for VM lifetime, VM deletion, or a new post-terminal
retry feature. Observe via registry authentication and public population
outcome, not private-row assertions. (L3/L4/L8; User; PR #477)

### L5: Protected inherited use without discovery or reuse

##### Shared Preconditions

- Provider-managed image is usable by tenant identity lacking protected-secret discovery/read/select. Privileged fixtures know the source identity and recognizable synthetic credential sentinel solely for leak assertions; no real credentials enter logs.

#### TC-L5-01: Protected provider image inheritance

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-5 | critical | automated |

**Steps:** 1. Request and provision the permitted provider image as tenant. → 2. Attempt direct secret retrieval and selection with that identity.
**Expected:** VM provisioning succeeds, while secret retrieval/explicit reuse is denied; no new tenant secret permission is granted.

#### TC-L5-02: Identity/presence oracle and explicit reuse denial

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Steps
1. Compare hidden-source configured/unconfigured controls through public/private tenant get/list, filters, sort/pagination, selectors, create/update responses, CLI JSON/text and UI details — including ComputeInstance **public** status and conditions during and after credential copy.
2. Submit guessed protected IDs and nonexistent controls in the same undiscoverable scope, then trigger inherited acquisition failures.
3. Check all captured responses/output for identity, value, origin, field-dependent membership differences, and any Ready/condition that appears only when a protected Secret was selected. DiskImage `status.pull_secret_set` is the allowed presence signal and carries no id or name.

##### Expected Results
- Secret identity is not disclosed on any **tenant-visible** surface. DiskImage responses may set `status.pull_secret_set` when a secret is stored and `spec.pull_secret` is omitted. Public ComputeInstance status must not show `PullSecretReady` or any condition that appears only when a protected Secret was selected. Unauthorized reuse and nonexistent controls in the same undiscoverable scope have identical generic denial codes/text (`InvalidArgument` / “not found” style — not a distinct `PermissionDenied` oracle); errors name no protected source. Authorized normal selections retain visibility on Get when discoverable.
- List filters (and equivalent membership probes) that reference `spec.pull_secret` or `status.pull_secret_set` are **rejected** with `InvalidArgument` so a hidden reference cannot change which images are returned; redaction of the response field alone is not sufficient evidence.
- Timing analysis is not claimed covered by these content/membership checks.

#### TC-L5-03: Provisioner transport confidentiality

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5, IC-6 | critical | automated |

##### Steps
1. Provision and fail/retry with a synthetic protected sentinel while collecting **tenant-visible** objects/events/status under documented tenant roles.
2. Separately, under the **trusted** acquisition role (AAP), confirm the job uses **only** the fulfillment-selected Secret id, validates scope + pull-secret type, and that ordinary job records/logs omit both sentinel bytes and source identity (privileged checks may confirm Get used the selected id without dumping bytes into captured output).
3. Attempt tenant Secret read and pod-mount access to any staging location (there is no hub handoff Secret).

##### Expected Results
- Tenant-visible provision records never show the sentinel, the source identity, or a Ready condition that appears only when a protected pull-secret was selected. DiskImage `status.pull_secret_set` may still report that a secret is stored.
- Trusted handoff may call `Secrets.Get` on the selected id only; ordinary job output still contains neither id nor bytes.
- Tenant cannot retrieve/mount credential material. Supported runtime placement is prerequisite G1.

### L6: Tenant DiskImage reference visibility

#### TC-L6-01: Tenant reference redaction and masked update

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3 | high | automated |

##### Preconditions
- Same tenant image is viewed by an authorized secret discoverer and an image editor without secret discovery; both use real API, CLI and UI.

**Steps:** 1. Read/list the image as both identities in all three surfaces; the hidden viewer changes an unrelated image property. → 2. Read as the authorized discoverer, then explicitly clear as an authorized selector.
**Expected:** Only the discoverer sees the source reference. When the reference is omitted, `status.pull_secret_set` is true and the response has no Secret id, name, or placeholder reference. An unrelated masked update preserves the stored secret; an authorized clear removes it and `pull_secret_set` is then false.

### L7: Independent active DiskImage deletion guards

##### Shared Preconditions

- Real PostgreSQL/server delete path; images D1/D2 reference S. Test both supported source backend classes, explicitly including HUB. No instance is needed to demonstrate image guards.

#### TC-L7-01: Independent active-image deletion guards

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** 1. Delete S with both images active, then after D1 alone receives committed server deletion marking. → 2. Mark D2 for deletion while holding background cleanup paused and delete S.
**Expected:** First two deletes are in-use failures; final delete succeeds before background image cleanup for Secrets on either supported backend (`VAULT` or `HUB`). Removing one image never releases another's guard.

#### TC-L7-02: Failed deletion/server-owned marking

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** 1. Attempt a client-supplied deletion timestamp and a server deletion that fails/rolls back. → 2. Attempt S deletion after each and read the image lifecycle.
**Expected:** Image remains active and blocks S deletion in both cases; only successfully committed server marking releases that image's guard.

### L8: Initial-acquisition safety without VM-lifetime retention

##### Shared Preconditions

- Real API/database, controlled copy/acquisition barriers and valid registry credential. Remove image references through authorized clear/server marking when testing acquisition-only protection; otherwise image guards would mask release behavior.

#### TC-L8-01: Create versus source deletion

Distinct from TC-L4-02 (image patch/delete vs create) and TC-L4-04 (which
bytes on retry): this case is Secret delete vs create/hold/copy ordering.

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-4 | critical | automated |

##### Steps
1. While the image still references S, confirm source deletion is blocked. Race image clear against create with durable acquisition copy paused, forcing both legal image-lock orders.
2. If create wins, clear the image and other references to S. Make a
   separate OSAC request to delete S before AAP creates the target
   Secret+SA/DV, through that create/retry, and after target Secret+SA
   verification but before fulfillment records private
   `PullSecretReady`. Then resume, wait for recorded Ready and try
   deletion again; finish initial population.
   If clear wins, create an empty-selection instance and delete
   otherwise-unreferenced S.
3. Separately use a clearly marked stale/deleting-source fixture to test defensive nonempty-create rejection; do not claim this fixture is a reachable source-delete win against an active-image guard.

##### Expected Results
- Active image blocks deletion. With other references cleared, create-first
  still blocks the separate source-delete request from acceptance through
  AAP Secret+SA/DV create/retry until fulfillment records private
  `PullSecretReady`. Target Secret+SA existence alone does not release
  that block. After recorded Ready, deletion succeeds without breaking
  initial population. Clear-first yields an empty selected credential and
  permits otherwise-unreferenced deletion. The defensive stale-source
  fixture rejects nonempty creation; no accepted create loses retry access.

#### TC-L8-02: Retained credential survives import retry

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-5, IC-6 | critical | automated |

##### Steps
1. Accept a VM with nonempty saved Secret choice S. Verify the **target**
   Kubernetes Secret and ServiceAccount exist for this boot (SA lists that
   Secret) and wait until fulfillment records private `PullSecretReady`
   (delete hold released). Saving the OSAC Secret id alone is not enough.
2. Clear the DiskImage reference to S and delete S. Confirm delete
   succeeds only after Ready from step 1.
3. Force a first import/job failure, restart the responsible controller,
   and retry initial acquisition without registry node-cache success
   masking authentication.
4. Observe final provisioning and registry audit.

##### Expected Results
- Source delete succeeds only after target Secret+SA and
  `PullSecretReady`. Initial retry completes using the **target** copy,
  and failure/recovery messages expose no protected identity. DiskImage
  may still be read for the registry URL; it must **not** re-select the
  Secret.

#### TC-L8-03: Success releases acquisition retention

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

##### Steps
1. Accept a VM that needs pull credentials; observe **private**
   `PullSecretReady` become True when target Secret+SA exist, **while**
   DataVolume populate is still in progress (not yet Ready / not yet
   `PROVISIONED`). Clear all active DiskImage references to S.
2. Delete S during that in-flight populate window; confirm delete succeeds
   (hold already released). Let population finish; restart VM from its
   acquired disk.

##### Expected Results
- OSAC Secret delete succeeds at/after `PullSecretReady` **before**
  image population completes — do not wait for DV Ready or `PROVISIONED`.
- VM remains; ordinary restart from the completed disk does not need
  credentials for that completed population. This does not promise a
  general post-terminal reacquisition/retry capability. Runtime observation
  must establish real Ready / populate progress, not a mocked condition.

#### TC-L8-04: Worker recovery and population-complete cleanup

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | high | automated |

##### Steps
1. Accept a VM that needs pull credentials. Barrier after the **target Secret** is written but **before** the ServiceAccount exists and/or before private Ready is acknowledged to fulfillment (AAP job stop or controller restart is fine).
2. Resume the same creator path. Confirm it **adopts** the existing target Secret (no overwrite of bytes / no unnecessary re-`Secrets.Get` when Secret present), creates the SA if missing, sets private Ready, and feedback clears “copy still needed” **without** waiting for DataVolume populate.
3. Let the same initial DataVolume population reach ready (or fail and retry using the **target** copy). Repeat completion cleanup; after other active-image guards are removed, delete the OSAC source Secret.

##### Expected Results
- Restart mid-copy does not duplicate or overwrite the target Secret; SA is created/adopted; private Ready reaches fulfillment independently of job success or populate.
- Population/retry reuses the target copy; cleanup is idempotent; source deletion can succeed once Ready is acknowledged even if populate was still in flight earlier. No general cancellation, VM-deletion or post-terminal retry feature is asserted.

## Gaps

### Requirement Coverage Gaps

- L9 / IC-7: documentation-only requirement. Manual editorial review must verify UI/CLI/API examples, validation/error conventions, redaction and lifecycle against implementation; not counted as a behavioral test case.
- G1: real CDI/node-pull version, format and confidentiality placement unverified. TC-L3-01/02, TC-L5-01/03 and TC-L8-02/03 require it. Owner To be determined; impact is design Version Skew / CDI ≥ v1.65.0 and deployed authentication/privacy proof. API library pins are not deployed-runtime evidence. No follow-up ticket assigned.
- G2: content policy decided (first target write copies bytes; after target exists retries use the target copy even if the OSAC Secret still exists). TC-L4-04 expected outcomes follow that rule; TC-L8-01/02/04 still require retention-safety implementation for delete races. TC-L8-02 explicitly requires target Secret+SA and `PullSecretReady` before source delete.
- G3: all cases are planned, not existing passing feature coverage. Deployed private-registry runner command and timeout are not established in the inspected baseline; implementation/QE owners must supply these before executing G1 cases. No guessed pytest invocation substitutes for that boundary.

### Interface Change Coverage Gaps

- IC-7 uses documentation review as above. IC-1 through IC-6 have planned cases; their runtime prerequisites are not satisfied merely by API harness coverage.

### Boundary evidence matrix

Role ownership below is proposed implementation responsibility, not a named person's approval. Existing commands come from `docs/INTEGRATION-TESTING.md` and component Makefiles; new file locations are explicitly proposed.

| Cases / behavior / interfaces | Component and owner role | Required tier / actual boundary | Existing suite or proposed extension | Verified command / working directory | Real versus omitted / prerequisites |
|---|---|---|---|---|---|
| L1-01, L2-01, L6-01; IC-1/3 | fulfillment [DEV] | Component integration: authenticated APIs, database and CLI projection | Extend `fulfillment-service/it/it_disk_images_api_test.go`, `it_disk_images_tenant_isolation_test.go`, `it_metadata_test.go` | From fulfillment-service: `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` | Real service/PostgreSQL/Keycloak/CLI; Kind/toolchains required; provider/network readiness fixtures, no actual VM. |
| L1-02; IC-1 | fulfillment [DEV] | Contract + deployed CLI/API | Existing create/diskimage unit suite; proposed lifecycle cases in `it/` | Same deployed fulfillment command; unit `ginkgo run -r internal` from fulfillment-service | Real CLI and API for integration; unit mocks cannot establish authority. New clear/change syntax implementation required. |
| L2-01, L4-02, L7-01/02, L8-01/04; IC-1/2/4 | fulfillment [DEV] | Component integration: request transactions and actual PostgreSQL lock/delete paths | Proposed tests in `internal/servers` and `internal/database/migrations`; extend real DiskImage API suite for public outcomes | `go test ./internal/servers ./internal/database/migrations -timeout 20m` from fulfillment-service | Real PostgreSQL test container, backend failure injection for rollback; provider omitted. Transaction barriers required; no mock DAO race proof. |
| L5-02, L6-01; IC-1/3 | fulfillment [DEV] | Contract and authenticated API projection/filter boundary | Extend `it_metadata_test.go` and DiskImage isolation suite | Deployed fulfillment command above | Real public/private request auth and DB; protected fixture identities synthetic; provider omitted. |
| L1-03, L5-02, L6-01; IC-1/3 | UI [DEV] | UI component workflow plus authenticated API integration | Existing `osac-ui/apps/e2e-tests/src/vmaas/create.disk_images.spec.ts` extension | Runner command not verified; unresolved G3, do not invent one | A mocked UI fixture proves rendering only; real API variant required for server redaction. UI dependencies/identity setup needed. |
| L3-01/02, L4-01/03/04, L5-01/03, L8-02/03; IC-2/3/5/6 | cross-component [QE] | Deployed E2E: fulfillment → operator → AAP → CDI → registry → usable VM | Proposed extension under existing `tests/e2e/vmaas/`; runtime auth cases not found | Deployed runner command unresolved G1/G3 | All components, storage, node pull and registry real; isolate accidental cache/fallback authentication. Record CDI distribution/version and provisioning timeout. L4-04 expects retained target A after target exists (even if source updated to B or deleted); L8-03 expects Secret delete at PullSecretReady before populate completes (G2 decided). |
| L8-02/04; IC-5/6 | operator [DEV] | Envtest: real API server/controller lifecycle; provider acknowledgment simulated | Proposed acquisition-handoff tests under existing operator controller test suites | `make test` from osac-operator | Real envtest API server, fake AAP/CDI; validates restart/idempotency only, never actual registry acquisition. |
| L5-03, L8-02/04; IC-5/6 | AAP [DEV] | Unit/isolated role: rendered transport and sanitized failure paths | Proposed extension under `osac-aap/tests/unit` | `make test` from osac-aap | Real role rendering with mocked Kubernetes/AAP dependencies; does not prove target RBAC or node-pull credentials. |

All matrix case shorthand `Lx-yy` denotes `TC-Lx-yy`. For asynchronous races, force each ordering and require both requests to terminate within the documented server/database suite timeout; deployed acquisition pass/fail uses actual registry audit plus public terminal outcome within the recorded provisioning timeout, never periodic-resync coincidence.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 20 |
| Critical | 14 |
| High | 5 |
| Medium | 1 |
| Low | 0 |
| Automated (planned) | 20 |
| Manual behavioral cases | 0 |
| Requirements with test cases | 8 / 9 LOCAL |
| Interface changes with test cases | 6 / 7 |
| Executed feature cases | 0 |
