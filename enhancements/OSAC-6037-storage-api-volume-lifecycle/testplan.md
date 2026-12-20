# Testplan — OSAC-6040

## Overview

- **Feature:** [OSAC-6037](https://redhat.atlassian.net/browse/OSAC-6037) — Storage API integration for ComputeInstance volume lifecycle management.
- **Design:** [design.md](design.md), Volume API record IDs correlated through DataVolume annotations while the existing ComputeInstance CR and corresponding Ansible-template path through AAP/CDI/vendor CSI remains in place.
- **Total planned cases:** 16 (10 backend, 6 UI).
- **Requirements covered:** backend creation, deletion and status/API visibility have planned cases. The separately owned UI follow-up has planned console cases below.
- **Interface changes covered:** all five active interface changes (IC-1, IC-3, IC-4, IC-5 and IC-6).
- **Execution:** No backend implementation tests were run for this revision. A manual Titan60 UI run performed partial checks; see the console section for the precise results and untested variants. The proposed UI automation does not yet exist. Planned cases are not claims of passing coverage.
- **Baseline:** OSAC 0034f1eb6; [merged PRD at its pinned revision](https://github.com/osac-project/enhancement-proposals/blob/3da4e31a12a626f0571a42f076c89333c11a3e01/enhancements/OSAC-6037-storage-api-volume-lifecycle/prd.md).

The PRD has no FR/NFR identifiers. C, D, V and P below are local test-ID aliases for its actual In Scope and Dependencies bullets, not new published requirements. UI visibility is owned by separate UI work, with console cases added to this plan. This plan tests stable named requests to the Volume API, caller recovery of committed records after lost responses, persisted ComputeInstance IDs, the AAP annotation handoff and confirmed Volume-record removal after existing workload cleanup. Existing AAP/operator completion is the accepted acknowledgment; production PVC/PV/backend cleanup verification and manual-recovery behavior are outside this feature. Volume API implementation changes, new server-side idempotency guarantees and Storage-side status tracking are also outside scope. Extra physical disks created by Volume API alongside AAP are accepted under Storage ownership; this plan has no test or special merge gate proving their absence or record-only backend behavior. TC-P-01 retains actual API acceptance and record-removal checks, including LVMS request compatibility. TC-C-06 remains an explicit recovery release gate; mocked recovery or existing uniqueness code alone cannot satisfy it. [User: physical-disk duplication agreement with Storage]

| Local alias | Actual source | Design/interface mapping | Planned cases |
|-------------|---------------|--------------------------|---------------|
| C | In Scope — create a Storage API Volume record for each boot/additional disk and retain its ID from provisioning; user clarification — stable names and lost-response recovery | Sections 4.1–4.6; IC-1, IC-3 and IC-4 | TC-C-01, TC-C-02, TC-C-05, TC-C-06, TC-P-01 |
| D | In Scope — delete all associated Volumes through Storage API; user clarification — consume existing workload completion, resolve registrations and confirm record absence before parent archival | Sections 4.1–4.3, 4.6–4.7; IC-5 and IC-6 | TC-D-01–03, TC-C-06, TC-P-01 |
| V | In Scope — IDs in ComputeInstance status and UI | Backend status/API: Sections 4.2–4.3; IC-4. UI work is separate; the merged name/ID-fallback presentation does not establish the PRD's ID-visibility requirement. See G10. | TC-V-01, TC-UI-01–05 |
| P | Dependencies — private Storage Create/List/Get/Delete; user clarification — Storage owns extra physical allocations; no separate attach/detach prerequisite | Sections 4.1, 4.3, 4.7 and 8; IC-3 and IC-5 | TC-P-01, TC-C-06 |
| Compatibility | Existing ComputeInstances and existing AAP physical disk flow; actual pre-AAP API requests | Sections 4.1 and 8; IC-1, IC-3, IC-5 and IC-6 | TC-C-02, TC-P-01, TC-S-01 |

## Planning evidence and ownership

Unit, Envtest, component integration and Contract cases belong to DEV implementation work. Deployed cross-component user journeys belong to QE. The UI follow-up is outside the backend design; its separately owned console cases are planned here and tracked for automation by [OSAC-9313](https://redhat.atlassian.net/browse/OSAC-9313).

Commands identify existing documented runners or explicitly proposed invocations from the listed working directories. Proposed assertions and test files do not exist yet. Existing runner availability does not mean a new case already runs. VMaaS DEV owns caller/API compatibility assertions; Storage owns extra physical disk handling and any separate API/reconciler/backend changes.

### Accepted physical-disk risk and retained functional coverage

Storage owns any extra physical disks created by Volume API alongside AAP, including their handling and cleanup. Their presence does not fail this feature's tests or block its implementation PRs. No provider-operation observer, zero-allocation assertion or separate record-only qualification is required. Normal functional validation remains: actual Create requests must return usable IDs, recovery must preserve record identity, and Delete/Get must confirm record removal. TC-P-01 checks API acceptance, including LVMS without node topology unavailable before AAP; TC-C-06 retains the API-record recovery release gate. This agreement does not waive API errors or duplicate/untracked API-record recovery. [User: clarified physical-disk scope]

### Harness registry

| Harness | Existing evidence / planned extension | Command and working directory | Prerequisites and real/fake boundary | Execution readiness |
|---------|---------------------------------------|-------------------------------|--------------------------------------|---------------------|
| H1 — Fulfillment server/database | Existing ComputeInstance server tests and database fixtures; extend under fulfillment-service/internal/servers/ | ginkgo run --timeout 10m internal/servers from fulfillment-service/ | Go/Ginkgo and PostgreSQL container; real ComputeInstance server, transaction and database code; auth/attribution and Volume API responses may be controlled. No real vendor backend. | Existing runner; add private request-intent/dispatch persistence, concurrent status updates, retained IDs/parent finalizer and tenant/private-field visibility assertions. This harness does not prove the real Volume API recovery or its physical side effects. |
| H2 — Fulfillment controller and CLI | Existing ComputeInstance controller tests and internal/cmd/cli/get/ tests; extend the focused suites | ginkgo run --timeout 20m -r internal from fulfillment-service/ | Go/Ginkgo; controller logic and CLI rendering with controlled API/AAP dependencies; no deployed cluster, CDI or vendor backend. | Existing broad runner; add stable naming, uncertainty handling, exact lookup/collision checks, AAP arguments, registration condition transitions/CLI output and record Delete/Get ordering across all parent-finalizer release paths. |
| H3 — AAP component integration | Existing create/delete targets under osac-aap/tests/integration/targets/compute_instance_create/ and compute_instance_delete/ | make test from osac-aap/ | Ansible dependencies, container engine and Kind; real role execution and Kubernetes metadata persistence. Minimal VM/CDI APIs with controlled workload behavior; no real CSI controller or vendor disk. | Existing baselines bypass some real tasks. Register the annotation case against actual creation tasks and retain existing deletion behavior in compatibility cases. No new physical-cleanup checker or checkpoint is planned. |
| H4 — deployed VM lifecycle | Existing tests/e2e/vmaas/regression/test_compute_instance_storage_tier.py and test_compute_instance_delete_during_provision.py | uv run pytest tests/e2e/vmaas/regression/test_compute_instance_storage_tier.py tests/e2e/vmaas/regression/test_compute_instance_delete_during_provision.py from repository root | Isolated deployed Fulfillment, operator, AAP, CDI/KubeVirt and usable vendor storage; tenant/infrastructure credentials and private API reads. Proposed fixtures control existing AAP job progression and hold a test-owned Volume-record finalizer through the existing API. No backend-absence verifier or CSI failure injection is required. | Existing runner; add annotation, existing AAP/CR completion, Volume Delete/Get and parent-finalizer ordering assertions. Early-cancellation and record-retention fixtures are required. This tier exercises the existing physical path but does not independently qualify backend deletion. |
| H5 — VMaaS client to existing Volume API | Existing fulfillment-service/it/ deployed-service harness and it_volume_lifecycle_test.go; proposed caller-contract cases in it_compute_instance_volume_records_test.go | make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment from repository root | Kind, Helm, container engine, service images and auth fixtures; real private API, caller and PostgreSQL commits. Proposed barriers stop the dispatcher after its attempted marker commits but before invoking Create, or withhold a real committed Create response. A test-owned metadata.finalizers entry holds record deletion for Get/absence assertions and is removed by fixture teardown using the existing API. AAP/CDI/vendor progress is omitted or controlled; the operator is disabled. | Existing runner; new pre-Create crash retention, named recovery, Delete-accepted/Get-present, restart and eventual-NotFound cases are required. This tier qualifies record recovery and removal. API incompatibilities are external findings, not authorization for API changes. |
| H-UI — deployed console | Existing Playwright VM journeys in `osac-ui/apps/e2e-tests/src/vmaas/`; extend the existing VM flow for the cases below. | Manual: authenticated browser against the deployment; working directory N/A. Proposed Playwright: `osac-ui/`; no case-specific command exists yet. See `osac-ui/apps/e2e-tests/README.md` in the OSAC repository. | Authorized disposable deployment with the UI, authentication, Fulfillment, VM provisioning, ready storage tier and capacity. LVMS is the planned backend; use real services, not mocked browser responses. | Runner exists; cases are not automated. Manual results are recorded in the console section. UI CI is tracked by [OSAC-8858](https://redhat.atlassian.net/browse/OSAC-8858). |

### Boundary-to-case ownership

| Changed boundary | Tier / owner | Cases | Harness / gap |
|------------------|--------------|-------|---------------|
| Immutable parent metadata/disks → derived per-disk Create payload and private dispatch state → durable disk-key/ID status → AAP input | Database component integration and controller unit / DEV | C-01, C-05, C-06 | H1/H2; H5 qualifies real recovery |
| Persisted dispatch claim/attempted marker → crash before Create → restart retains unresolved intent and parent | Contract / component integration / Fulfillment DEV | C-06 | H5 pre-Create barrier and request trace; H1/H2 support persistence and concurrency cases |
| Committed Volume Create with lost response → scoped List → original ID → later Delete | Contract / component integration / Fulfillment DEV | C-06 | H5; release-blocking response-loss/restart fixture required |
| AAP disk-key/ID input → DataVolume annotation while retaining existing sources/classes | Component integration / DEV | C-02 | H3 |
| VMaaS client → existing private Create/List/Get/Delete requests, tenant/project attribution and responses | Contract / component integration / VMaaS DEV | P-01, C-06 | H5; caller cases required, API compatibility unverified |
| Existing AAP/operator completion → Volume Delete → Get confirms every record absent → parent finalizer release | Deployed E2E / QE; controller retry / DEV | D-01, D-02 | H4, H2; API finalizer-retention fixture and ordered trace required |
| Early cancellation, CR absence and existing parent-finalizer shortcuts → persistent record cleanup across restart | Controller unit and database component integration / Fulfillment DEV; deployed cancellation / QE | D-03, C-06 | H2/H1; H4 cancellation fixture; no new operator checkpoint or physical evidence gate |
| Registration progress → existing public PROVISIONED reason/message → tenant API and CLI JSON/YAML output | Controller unit and component integration / DEV | C-01, C-05, C-06, V-01 | H1/H2; H5 supplies real uncertain-outcome recovery for C-06 |
| Tenant-visible, read-only ComputeInstance status | Component integration and CLI unit / DEV | V-01 | H1/H2 |
| VM Storage console and tenant isolation | Deployed browser E2E / QE | UI-01–05 | H-UI; component fixtures cover controlled error and loading states |
| VM delete confirmation disk count | Deployed browser E2E / QE | UI-06 | H-UI; depends on OSAC-8718 |
| Existing VM path and legacy ComputeInstances | Component integration / DEV | C-02, S-01 | H3, H4 |

### Timing and fault evidence

These are proposed test budgets, not product SLAs.

- Unit/controller cases use controlled responses or barriers. Avoid arbitrary sleeps; assert the next API call, persisted status or finalizer after releasing the barrier.
- Server/database cases use committed transactions and verify persisted status after the server response. Simulate one API failure at a time and inspect the exact stored disk-key/ID pairs.
- AAP Kind cases inspect DataVolume metadata and storage source/class fields after the role has completed. They do not claim a physical disk was created.
- Deployed cases capture each disk key/Volume ID and its DataVolume annotation, then record an ordered trace of existing AAP deprovisioning, ComputeInstance CR disappearance, Volume Delete acceptance, per-ID Get results and parent-finalizer release. This proves lifecycle/record ordering and does not claim backend disk absence.
- TC-D-01 keeps the existing AAP job pending behind a fixture barrier, then releases it to complete its normal tasks. A separate test-owned Volume-record finalizer keeps at least one record present after Delete succeeds. Hold that barrier until the caller has observed the pending record and retained its parent; then remove only the fixture-owned finalizer through the existing API. Restore fixtures in teardown even on failure. Use existing suite deadlines and controller polling/backoff; expiry fails the test and cannot authorize production cleanup.
- TC-D-03 controls early cancellation and controller restarts. Missing PV/CSI metadata is deliberately allowed; no physical inventory, CSI finalizer manipulation or manual-recovery state is needed. Existing AAP tasks remain responsible for their current checks.
- Caller-contract tests use existing Volume API request/response shapes and verify stable names, exact tenant/project filters, recovered IDs, Delete arguments and Get confirmation. TC-P-01 checks actual pre-AAP request acceptance, real deletion-pending visibility and eventual archival; TC-C-06 proves lost-response recovery against real commits. H5 omits the operator/provider path and makes no physical-side-effect claim. Storage owns those side effects and any required API changes; H4 retains deployed workload/record lifecycle coverage.
- TC-C-06 places a barrier after the real Create commits, confirmed by an independent database/API read, and before the response reaches the caller. The test may retain the ID as an oracle; the restarted production caller receives only the persisted ComputeInstance, including its immutable ID, tenant/project and disk fields and minimal per-disk dispatch/outcome state. Repeat with concurrent reconcilers and temporarily failed/empty lookups. Use controlled barriers and the existing H5 test deadline; expiry fails release qualification rather than authorizing replacement Create calls.
- TC-C-06 also stops a dispatcher after an independent database read confirms its claim/attempted marker is committed, before the Volume client is invoked. Record zero Create invocations and zero matching records as test-only evidence; do not give that evidence to the restarted caller. Observe at least three completed exact-scope lookup/reconcile cycles after restart and again after cancellation, within the existing H5 deadline. Assert zero Create/AAP calls and unchanged intent/finalizer after each cycle. Failure to observe progress fails the test; a quiet interval is insufficient to pass. [User: cover dispatcher crash before Create]
- Parent deletion completion requires existing workload-lifecycle completion/no-resource handling, all attempted registrations resolved and every saved Volume ID confirmed absent through authorized Get. Successful Delete, DELETED status, an empty List, denied visibility and elapsed time cannot satisfy record-removal confirmation.

## Test Cases

### C: In Scope — creation and tracking of every required disk

#### TC-C-01: Fulfillment creates and persists one returned ID per disk before invoking AAP

**Interface Change:** IC-3, IC-4
**Priority:** Critical
**Tier / owner / harness:** Component integration / DEV / H1 and H2.

##### Preconditions

- **Tier / owner:** Component integration / [DEV].
- A ComputeInstance fixture whose persisted, resolved disks match the payload table below. Each StorageTier has a distinct fixture ID and canonical name; exercise original references supplied by name and by ID.
- Input variants produce the same resolved disks through explicit values, editable Catalog defaults and Template boot-disk defaults. Include partial boot overrides so omitted fields inherit defaults without replacing supplied fields. Additional disks may inherit an omitted Catalog list; do not invent Template additional-disk defaults.
- A controlled Volume API returns distinct IDs and captures full requests; a controlled AAP client captures its inputs. H1 exercises real server/default/reference resolution and persistence; H2 drives dispatch, validation and restart with controlled dependencies.
- Separate fixtures cover an explicitly empty additional-disk list under an editable Catalog with a nonempty default, an omitted list without defaults, and missing/invalid disk fields.

##### Steps

1. Pause the asynchronous ComputeInstance reconciler and submit each explicit/defaulted/by-ID input variant through existing ComputeInstance Create. Verify the API returns the persisted, resolved ComputeInstance with no Volume Create calls or Volume IDs. Resume reconciliation and observe the finalizer persistence pass, registration and dispatch. Before allowing any Volume Create, independently read the committed parent metadata/spec, finalizer, disk key and attempted marker. Derive the expected request from that parent and inspect private registration entries for duplicated request data. Capture every Create request and response; inject failed persistence at the finalizer, intent and attempted-marker boundaries in separate runs.
2. Compare each request by disk key with the exact expected payload table, including canonical tier name, integer GiB size and access-mode enum. Assert metadata.name and tenant/project independently; do not match requests only by their arrival order.
3. On a separate run, inject a positively known non-committed Create failure, restart the caller and change Catalog/Template defaults after the original ComputeInstance was persisted. Retry and compare the rebuilt request with the original captured request and the immutable parent values. Committed/ambiguous failures remain covered by TC-C-06.
4. Hold one disk registration unresolved and verify no managed ComputeInstance CR is created. Read the public PROVISIONED condition and its reason/message. Complete registration, inspect committed public status before allowing CR creation, and verify the disk-key/ID mapping and resolved disk size/tier values passed to the existing workload path. Deliver existing operator progress feedback, then reconcile again to check the condition handoff.
5. Repeat with the empty/omitted-without-defaults additional-disk fixtures. Assert exactly one boot Create, one status entry and one AAP correlation entry.
6. For boot and additional disks separately, exercise a missing disk object, absent/zero/negative size, missing tier, and failed tier-reference resolution. H1 verifies existing server rejection; H2 also exercises malformed persisted state with no canonical tier name. Assert zero Volume Create calls and zero AAP dispatches for these fresh attempts, including when the invalid additional disk follows valid disks.

##### Expected Results

- With the reconciler paused, synchronous ComputeInstance Create succeeds and persists the resolved disks without making Volume Create calls; the response has no registered Volume IDs. After reconciliation resumes, registration proceeds asynchronously and populates status. API request completion is independent of registration progress.
- Exactly one record Create is requested for each required disk key.
- The three-disk fixture sends exactly these specs, with the API's int64 `size_gib` preserving the numeric GiB values:

  | Disk key | Source in resolved ComputeInstance spec | `spec.storage_tier` | `spec.size_gib` | `spec.access_mode` |
  |----------|-----------------------------------------|---------------------|-----------------|--------------------|
  | `boot` | `boot_disk` | `vm-boot` | `40` | `VOLUME_ACCESS_MODE_READ_WRITE_ONCE` |
  | `disk-1` | `additional_disks.items[0]` | `vm-data-fast` | `100` | `VOLUME_ACCESS_MODE_READ_WRITE_ONCE` |
  | `disk-2` | `additional_disks.items[1]` | `vm-data-capacity` | `250` | `VOLUME_ACCESS_MODE_READ_WRITE_ONCE` |

- By-ID references and inherited defaults produce the same canonical names and sizes in the table. No StorageTier ID, StorageClass name, GiB unit suffix, byte conversion, boot-field reuse or UNSPECIFIED access mode appears in a Volume Create payload. Optional topology is unset; TC-P-01 checks actual API acceptance for supported tiers, including LVMS.
- Names equal `ci-<immutable-compute-instance-id>-boot` and `ci-<immutable-compute-instance-id>-disk-N`, satisfy the existing DNS-label/63-character rule and remain unchanged across reconciliation. A second instance with the same display name receives different Volume names. No truncated or random replacement name is used.
- The ComputeInstance metadata/spec, existing parent finalizer, disk key and attempted marker are committed before Volume Create; a failed finalizer, intent or attempted-marker write prevents dispatch. Private registration entries contain only disk keys and dispatch/outcome state, with no copied name, tenant/project, creator or VolumeSpec. A pass that adds the finalizer persists it and returns without dispatch. Private registration state is preserved by other status writers.
- After a known non-committed failure/restart, the retried name, tenant/project and spec are reconstructed from the persisted ComputeInstance and equal the original request field-for-field despite subsequent Catalog/Template changes. Already recorded disks are not recreated; no new defaults are applied during registration.
- Empty resolved additional-disk lists produce only the boot request and correlation. Omitted lists with Catalog defaults produce the default disks; explicitly empty editable lists do not regain those defaults.
- Any invalid or unresolved disk prevents all registration and AAP calls for the attempt; no partial batch is dispatched before validating the remaining disks. Existing API validation rejects invalid input, and malformed persisted-state fixtures report the existing provisioning error path.
- Every returned ID is durably associated with its disk key before the managed ComputeInstance CR is created and AAP can be invoked. An unresolved disk blocks that CR creation.
- While registration is in progress, PROVISIONED=False has reason VolumeRegistrationPending and a message identifying the blocked disk(s), persisted-ID count and current action. With all IDs saved and the workload still held, PROVISIONED remains False with WaitingForVM and no stale registration message. Existing workload feedback subsequently replaces it, and later Fulfillment reconciliation does not reintroduce registration reasons. Record registration alone never sets PROVISIONED=True.
- AAP receives the same key/ID pairs, with no ordering-based ambiguity.
- The boot/additional size and tier values sent to the existing AAP path match the corresponding parent-derived Volume spec; TC-C-02 checks the resulting DataVolume request size and ReadWriteOnce mode.
- Public status later exposes the same IDs.

#### TC-C-02: AAP annotates the matching DataVolume and retains the existing physical disk path

**Interface Change:** IC-1
**Priority:** Critical
**Tier / owner / harness:** Component integration / DEV / H3.

##### Preconditions

- **Tier / owner:** Component integration / [DEV].
- An AAP integration scenario executes the real DataVolume creation tasks of the Ansible template corresponding to the ComputeInstance CR. Any separate Volume-subsystem AAP workflow is outside this case.
- Inputs include boot and additional disk keys/IDs, existing tenant storage mappings and a legacy instance fixture.

##### Steps

1. Create managed boot and additional DataVolumes through the AAP role.
2. Inspect annotations, sources, StorageClasses and existing tenant/owner metadata.
3. Run the legacy fixture and inspect its DataVolumes.

##### Expected Results

- Each managed DataVolume has osac.openshift.io/storage-volume-id set to the ID for its disk key.
- Boot and additional DataVolume sources and StorageClass selection remain as before.
- With TC-C-01's resolved-disk fixture, the root and additional DataVolumes request `40Gi`, `100Gi` and `250Gi` respectively and each has `accessModes: [ReadWriteOnce]`; their tier-to-StorageClass mapping remains the existing AAP behavior.
- The ComputeInstance template's tasks retain the existing DataVolume/CDI/StorageClass/vendor-CSI path and select no OSAC CSI class. These assertions cover the resources generated by that template; extra physical allocations caused by Volume API are accepted under Storage ownership and are not counted or prohibited by this test.
- Tenant and applicable owner-reference annotations remain present; legacy DataVolumes do not gain fabricated Volume IDs.

#### TC-C-05: Partial registration and AAP retries preserve known Volume IDs

**Interface Change:** IC-3, IC-4
**Priority:** Critical
**Tier / owner / harness:** Controller unit / DEV / H2, with database persistence assertions in H1.

##### Preconditions

- **Tier / owner:** Unit / [DEV].
- A ComputeInstance requiring boot and additional disks, with the boot Volume ID already persisted.
- Controlled Volume API responses and AAP calls; the additional-disk Create can return an explicit failure without committing, then return an ID on a later attempt.
- The failure fixture includes a safe error category and synthetic private-detail markers, allowing assertions that the public message explains the failure without echoing raw internal text.

##### Steps

1. Fail registration for the additional disk with an explicit known non-committed outcome and inspect the persisted parent inputs, per-disk dispatch/outcome state, reconstructed name/request, public PROVISIONED condition and AAP call count.
2. Pause the later retry before returning its response and inspect the Pending condition. Return a successful ID for that disk, then inspect the full AAP mapping and the condition handoff to WaitingForVM.
3. Fail and retry AAP while observing Volume Create calls and persisted IDs.

##### Expected Results

- The known boot ID is retained and its Create call is not repeated.
- The known non-committed additional-disk attempt reconstructs the identical metadata.name, tenant/project and request spec from the retained parent. Its API-assigned creator remains `system`.
- AAP is not invoked while any required disk lacks a persisted ID; no ID is fabricated for the failed request.
- The confirmed failure exposes PROVISIONED=False with reason VolumeRegistrationFailed. Its message identifies disk-1, reports 1 of 2 persisted Volume IDs, gives the safe failure category and states the next retry action. Synthetic private-detail markers are absent. During the retry, the reason is VolumeRegistrationPending; after both IDs are saved it becomes WaitingForVM while workload provisioning is still pending. None of these registration transitions sets PROVISIONED=True.
- Once all returned IDs are persisted, AAP receives the complete mapping and retries reuse it without additional Volume Create calls.
- This case covers known non-committed outcomes and AAP retries. TC-C-06 covers committed Create responses lost before ID persistence and is a release gate.

#### TC-C-06: Create crash windows retain unresolved intent or recover the original record across restart and cancellation

**Interface Change:** IC-3, IC-4, IC-5, IC-6
**Priority:** Critical
**Tier / owner / harness:** Contract / component integration / Fulfillment DEV / H5, with intent/concurrency persistence in H1 and failure-matrix unit coverage in H2.
**Release gate:** Required before feature release. Missing fixtures or a failing recovery contract leave the release blocked; existing uniqueness tests or mocked responses alone do not qualify it.

##### Preconditions

- **Tier / owner:** Component integration / [DEV].
- The real existing Volume API and PostgreSQL are available with their normal name-uniqueness, attribution and List behavior. The caller persists private registration state before dispatch.
- A boot/additional-disk ComputeInstance fixture created through the public API has a user creator different from `system`, immutable tenant/project and resolved disk values, persisted disk keys/dispatch state, and no AAP job dispatched. The private Volume API uses its normal `system` attribution. Include both a named project and the empty/default project, plus another tenant/project and conflicting records for isolation checks. No per-disk name, scope, creator or spec snapshot is provided to the caller.
- H5 has a transport fixture that forwards Create to the real server and drops the response only after independently confirming commit. The test knows the original ID as an oracle but must not hand it to the restarted caller.
- A separate fresh boot-only fixture pauses after the durable dispatch claim/attempted marker and before the Volume client invocation. Request tracing spans the original caller and restarted reconcilers; an independent database read confirms the marker and absence of a matching Volume. These observations remain test-only evidence.

##### Steps

1. Start registration, let the API commit the selected disk's Volume, suppress the response and stop the caller before it persists the ID. Verify the database contains exactly one matching Volume and the ComputeInstance has a saved attempted intent but no ID for that disk.
2. Restart the caller from persisted state. Temporarily return a lookup failure and an empty visible result before allowing the actual exact-scope List result through. Read the public condition after reconciliation and assert no new Create, AAP dispatch or parent completion occurs during uncertainty.
3. Allow recovery. Verify the caller derives the name and exact tenant/project from the parent, validates the parent-derived spec, `system` creator and deletion state, persists the original ID and only then makes the completed mapping eligible for AAP. Repeat the crash immediately after receiving Create success but before committing the ID to status.
4. In the fresh boot-only fixture, stop the dispatcher at the pre-Create barrier after confirming the committed attempted marker. Verify zero Create invocations and zero matching Volume records. Restart from persisted state only, with two reconcilers and real exact-scope List returning no match. Observe at least three completed lookup/reconcile cycles and inspect the trace and persisted state after each. Request parent deletion, let the existing no-resource path run, and repeat those observations. Verify the same attempted intent and parent finalizer remain, no ID is fabricated, and no Create or AAP dispatch occurs. Releasing the crashed process's lock, or expiry of a claim if the implementation uses one, cannot reset the attempted marker or authorize dispatch.
5. In a separate run that allows Create to commit, run two reconcilers against the same pending intent, with a barrier around intent dispatch and ID persistence. Verify only one dispatcher claims the intent and both converge on the same ID. Separately issue simultaneous same-name requests against the real API to qualify its existing uniqueness behavior and AlreadyExists handling without modifying the server.
6. Exercise forbidden/incomplete lookup, a same-name record in another tenant/project, a creator other than `system`, a spec differing from the immutable parent mapping, multiple matches in a controlled caller fixture, a deleting record and disappearance/archival before recovery. Verify none causes adoption of an unrelated ID, a replacement Create or successful parent cleanup. Restore a valid original match where possible and confirm recovery resumes.
7. Repeat response loss with parent deletion requested before recovery. Let the existing workload lifecycle complete or take its no-resource path, recover the original ID, delete that exact Volume through the existing API and wait for authorized Get to return NotFound before parent completion. Hold the record with a fixture finalizer after Delete succeeds to prove that acknowledgment alone is insufficient. Existing AAP completion is controlled in H5; H4 covers deployed ordering.

##### Expected Results

- A real committed record is recovered after process restart without a second record or a fabricated ID. The public status and subsequent AAP mapping contain the original ID.
- For the crash after the attempted marker commits but before Create, the caller remains blocked: the same disk key and attempted state survive restart, concurrent reconciliation and cancellation, while the retained parent's immutable ID, tenant/project and disk fields reconstruct the identical name, scope and payload. Create invocations, matching records and AAP dispatches remain zero; no Volume ID is fabricated, intent cleared or parent finalizer removed. Lookup retries continue under existing backoff. The test proves the selected safety behavior, not automatic recovery from this crash.
- All attempts retain the same name/request. Empty or failed lookups after an attempted Create remain unresolved; they are not classified as rollback. Concurrent reconciliation cannot overwrite a recovered ID or dispatch independent replacement requests.
- During provisioning recovery, PROVISIONED=False uses VolumeRegistrationPending. The message identifies the unresolved disk, persisted-ID count and lookup/recovery action, including after restart and for the pre-Create crash. A lost response or empty/failed lookup does not produce a claim that Create failed without committing, or a physical-allocation claim. Once every ID is recovered, reporting returns to WaitingForVM and existing workload progress as in TC-C-01.
- Lookup uses the exact parent tenant/project, including an explicit empty/default project; it never broadens to the service account's other scopes. Name/spec values are derived from the immutable parent and disk key. A matching Volume with creator `system` is recovered even when the parent creator is a different user; a different Volume creator, conflicting scope/spec or deleting record prevents adoption and cleanup. A persisted ID is never replaced by a reused name after deletion/archival.
- Cancellation retains unresolved intents and known IDs, issues no new Create and deletes the recovered original record after existing workload completion/no-resource handling. The parent remains until Get confirms record absence. A managed instance with no returned IDs is not mistaken for a legacy instance.
- The test records the durable claim and zero-call trace for the pre-Create crash, plus the real commit, lost response, restart, scoped recovery and final record deletion for committed cases. Empty lookup, lock release, claim expiry or elapsed time never prove that an attempted Create was not sent. No Volume API schema, new idempotency key, server behavior or Storage lifecycle-status update is needed to make it pass. If those existing semantics cannot support the contract, report a release blocker and separate Storage follow-up.

### D: In Scope — deletion of associated Volume records

#### TC-D-01: Existing workload completion and confirmed record removal gate parent cleanup

**Interface Change:** IC-5, IC-6
**Priority:** Critical
**Tier / owner / harness:** Deployed E2E / QE / H4.

##### Preconditions

- **Tier / owner:** E2E / [QE].
- H4 runs deployed Fulfillment, operator, AAP and the existing VM storage path in an isolated stack accepting the VMaaS Volume API requests. This case proves workload/record-cleanup ordering; handling extra physical allocations from Volume API remains Storage-owned.
- A ComputeInstance has boot/additional Volume IDs and matching DataVolume annotations.
- Fixtures can hold and release the existing AAP deletion job, add/remove their own Volume-record finalizers through the existing private API, and capture ordered API/job/CR/parent events. They never remove a production controller or CSI finalizer.

##### Steps

1. Save the complete disk-key/ID list and verify the DataVolume annotations. Add fixture-owned finalizers to the associated Volume records and start the ordered trace.
2. Delete the ComputeInstance while holding its existing AAP deletion job pending. Verify no Volume Delete occurs while the existing workload lifecycle remains pending; the parent and IDs remain.
3. Release the AAP job to execute its existing tasks. Observe normal deprovisioning completion and ComputeInstance CR disappearance before Fulfillment requests Volume deletion.
4. Let every Volume Delete return success while the fixture finalizers retain the records. Verify Get still returns them, and the Fulfillment parent finalizer and full ID list remain.
5. Remove one fixture finalizer and confirm that record becomes NotFound. Restart/reconcile Fulfillment while another record remains; verify partial completion does not release the parent or recreate any Volume.
6. Remove the remaining fixture finalizers. Verify Get confirms every saved ID absent before the parent finalizer is removed and the parent is archived.

##### Expected Results

- Existing AAP deletion operations and checks execute unchanged. The feature introduces Volume API deletion and confirmation reads without new physical deletion or evidence-gathering operations.
- The ordered trace establishes existing AAP/operator completion, then Volume Delete requests, then confirmed absence of all records, then parent completion.
- Successful Delete responses alone do not release the parent. Pending records preserve all correlation IDs across restart, including after the ComputeInstance CR is gone.
- The test makes no independent backend-absence claim and requires no physical-disk inventory or manual-recovery condition.

##### Gap

H4 needs job-progression and test-owned record-finalizer fixtures plus ordered observations. Existing tests do not yet assert this sequence. Track the missing QE work under G5 until concrete Tasks are created; controlled H2 tests do not replace the deployed path.

#### TC-D-02: Delete and confirmation failures retain IDs and retry until records are absent

**Interface Change:** IC-5, IC-6
**Priority:** High
**Tier / owner / harness:** Controller unit / Fulfillment DEV / H2; real API confirmation contract in TC-P-01 / H5.

##### Preconditions

- **Tier / owner:** Unit / [DEV].
- A managed ComputeInstance has persisted disk IDs and has reached its existing workload-lifecycle completion point.
- Controlled Volume Get/Delete results, a parent-finalizer observer and explicit reconciliation barriers are available.

##### Steps

1. Fail one Delete while another is accepted. Return the accepted record from Get with a deletion timestamp; repeat with status DELETED while the record remains present.
2. Return PermissionDenied, Unavailable and timeout errors from confirmation Get. Exercise a caller-scope mismatch and a returned record with unexpected attribution. Observe parent finalization after each attempt.
3. Lose a Delete response after acceptance, then restart the caller. Return the original record as deletion-pending, then NotFound through the authorized Get path. Separately return NotFound from Delete while Get is still inconclusive.
4. Allow only some IDs to become NotFound and inspect the parent and full correlation list. Finally return NotFound for every saved ID and inspect finalization.

##### Expected Results

- Delete errors, accepted-but-pending deletion, DELETED status and inconclusive Get results keep the parent finalizer and all IDs.
- Delete NotFound alone is insufficient; authorized Get must confirm absence. Wrong scope, failed access and an empty List cannot substitute for confirmation.
- Restarted reconciliation uses original IDs. It observes already-deleting records, retries Delete for existing records that are not marked deleting, and never recreates an absent record.
- The parent is finalized only after all saved IDs are confirmed absent. Retry cadence follows the existing controller backoff and introduces no new AAP or physical deletion call.

#### TC-D-03: Early cancellation and existing finalizer release paths preserve record cleanup

**Interface Change:** IC-5, IC-6
**Priority:** Critical
**Tier / owner / harness:** Controller unit / Fulfillment DEV / H2; database persistence / DEV / H1; deployed early-cancellation confirmation / QE / H4.

##### Preconditions

- **Tier / owner:** E2E / [QE].
- Managed fixtures contain persisted boot/additional IDs or unresolved registration intent; TC-C-06 supplies the real lost-Create-response contract.
- H2 can represent an existing AAP job in progress, an absent ComputeInstance CR, no assigned hub and a decommissioned hub. H1 persists parent finalizers and status across caller restart.
- H4 can cancel an instance during existing provisioning before PVC binding, using a reproducible fixture barrier. No PV name or CSI handle is supplied to the new record-cleanup caller.

##### Steps

1. Cancel while existing AAP/operator cleanup is pending and the PVC is unbound. Verify no premature Volume Delete; release the existing lifecycle to complete its current deletion tasks and checks.
2. Observe the record-cleanup caller after CR disappearance. Verify absence of PV/CSI metadata adds no new prerequisite; record Get/Delete can proceed.
3. Independently exercise no assigned hub, absent CR and decommissioned-hub branches. At each existing parent-finalizer release point, keep a Volume record present and assert the parent remains.
4. Restart the caller after CR removal and partial record deletion. Inject a concurrent status update and verify the registration state, full ID list and finalizer are preserved.
5. Cancel with an unresolved Create intent and an empty public ID list. Let workload cleanup finish, but keep the parent pending until recovery resolves the attempted registration. Resolve to the original ID, then delete/recheck it; never create a new record during cancellation.
6. Confirm all saved IDs absent through Get and verify parent archival. Repeat early cancellation through the deployed H4 path, recording current AAP completion, record absence and parent-removal ordering.

##### Expected Results

- Every existing Fulfillment parent-finalizer release path applies the record-cleanup gate; a still-present record or unresolved registration prevents archival.
- Existing AAP/operator checks, finalizers and failure/skip policies remain unchanged. The feature does not require PVC binding, PV/CSI identity capture, backend probes or a manual-recovery state.
- Parent status and IDs survive restart and concurrent updates. Already-absent IDs are not recreated, and managed instances with unresolved requests cannot enter the legacy path.
- Once existing workload handling completes and registration/record cleanup finishes, cancellation can complete without the removed physical-evidence prerequisite.
- H2/H1 prove caller control flow and persistence; H4 proves deployed early-cancellation ordering. Neither asserts a new physical-disk cleanup guarantee.

### V: In Scope — Volume IDs in ComputeInstance status

#### TC-V-01: Status exposes tenant-visible disk correlations and registration progress

**Interface Change:** IC-4
**Priority:** Critical
**Tier / owner / harness:** Component integration and CLI unit / DEV / H1 and H2.

##### Preconditions

- **Tier / owner:** Component integration / [DEV].
- ComputeInstance fixtures with no recorded ID yet, partial registration with a confirmed failure, uncertain-outcome recovery and completed registration; each has private registration state. A second tenant fixture is available.
- Public Get/List and update paths are available in H1. H2 uses the existing CLI get command fixture with controlled API responses for JSON/YAML rendering; no deployed workload is required.

##### Steps

1. Read each ComputeInstance fixture through public Get and List using an authorized tenant identity; inspect disk correlations and PROVISIONED status/reason/message.
2. Attempt to set or replace the Volume correlation list through public Create/Update.
3. Read the same instance as an unrelated tenant.
4. Render the authorized API results through the existing CLI JSON and YAML output modes and inspect the same status fields.

##### Expected Results

- Authorized Get/List returns the disk keys and matching Volume IDs.
- Authorized Get/List and CLI JSON/YAML expose PROVISIONED=False with VolumeRegistrationPending or VolumeRegistrationFailed and the disk/count/recovery-or-retry message defined in Section 4.3 of the design. The Pending condition remains visible when the public Volume ID list is empty. Completed-registration fixtures show existing workload progress instead of stale registration reasons. These assertions require no new CLI columns or UI presentation.
- Public callers cannot choose, replace or clear the lifecycle-owned values.
- Other tenants cannot observe the ComputeInstance, its Volume IDs or its registration condition messages.
- Public callers cannot set private registration entries or Create dispatch/outcome state, and public responses omit status.volume_registration. The public correlation entries contain only disk_key and volume_id; they add no request payload or creator fields. No provider, hub or backend details appear in the public correlation list.
- API/CLI condition messages omit raw request payloads, creator details, provider identifiers, credentials and the synthetic private-detail markers used by the failure fixtures; private status.volume_registration is absent from both output formats.

### P: Dependencies — private Storage API

#### TC-P-01: Existing API supports named recovery and Get-confirmed record removal

**Interface Change:** IC-3, IC-5
**Priority:** Critical
**Tier / owner / harness:** Contract / component integration / VMaaS DEV / H5.

##### Preconditions

- **Tier / owner:** Component integration / [DEV].
- A VMaaS client using the existing private API, a deployed Fulfillment service and authenticated tenant fixtures.
- Candidate Volume API/database versions and configured StorageTier fixtures for every supported VM tier, including LVMS. Use the Section 4.1 canonical tier name, requested integer GiB size and READ_WRITE_ONCE mode before AAP dispatch; leave node topology unset. Use normal server validation and tier resolution. H5 tests API acceptance and record persistence/recovery/removal with the operator disabled; required API compatibility changes belong to Storage.

##### Steps

1. For each supported tier, run the VMaaS record-creation caller before AAP and inspect its derived metadata.name, parent tenant/project, exact boot/additional-disk spec and returned ID. Check that the stored Volume creator is `system` under the existing private API attribution. Confirm the record through Get, then run existing List with exact name/tenant/project filters and validate the same ID. Include LVMS without a scheduler-selected node; do not invent topology or bypass server validation. TC-C-06 separately qualifies response-loss recovery.
2. Add a test-owned Volume metadata.finalizers entry through the existing private API. Supply existing workload completion as a controlled dependency and let the caller request deletion of the persisted ID.
3. Verify Delete succeeds while Get still returns the deletion-pending record from the real database. Assert the parent finalizer and IDs remain; repeat after caller restart.
4. Remove only the fixture-owned finalizer through the existing API. Verify the record is archived, Get returns NotFound and the caller may complete parent cleanup. Restore the fixture in teardown even if assertions fail.
5. Exercise existing authentication/authorization rejection and incorrect caller scope; inspect error handling and ensure neither is treated as confirmed absence.

##### Expected Results

- Requests use existing RPCs and fields, with tenant/project derived directly from the ComputeInstance, including the empty/default project. The private API assigns Volume creator `system`; a different ComputeInstance creator is valid.
- Create always supplies the stable disk name, and recovery List uses safely encoded exact scope/name filters. Names never replace Volume IDs in Delete requests or DataVolume annotations.
- The caller persists the returned Create ID and uses that exact ID for Get/Delete.
- Every supported tier accepts the actual pre-AAP request and returns a usable ID, including LVMS with topology unset. Missing fixtures or a rejected request cannot be reported as passing compatibility. Current LVMS rejection remains a Storage-owned gap; accepted extra physical allocation does not waive this API outcome.
- A real deletion-pending record remains visible to Get after Delete succeeds. Parent completion follows confirmed NotFound after archival, including across restart. A successful Delete response alone cannot satisfy this contract.
- Existing API errors propagate to the caller's failure handling; no incomplete AAP mapping or successful parent cleanup is reported on a rejected request.
- This feature implements no Volume API validation, authorization, Create/Delete or status-tracking changes to make the test pass. Required compatibility fixes are separate Storage work. No assertion counts extra physical disks or requires zero backend allocation/deletion.

##### Gap

H5 has an existing runner but needs the VMaaS caller-contract fixtures and assertions, including supported-tier acceptance with the real API's normal validation. Current LVMS requires node topology that VMaaS lacks before AAP; a separate Storage compatibility fix is needed for that case to pass. H5's disabled operator prevents physical-side-effect claims, which are outside this plan. H4 covers the deployed workload/record lifecycle with active components. The current Volume implementation is in the monorepo; its behavior is a consumed dependency, and changes to it are outside this feature.

### Compatibility

#### TC-S-01: Existing ComputeInstances keep their current disk lifecycle

**Interface Change:** IC-1, IC-6
**Priority:** High
**Tier / owner / harness:** Component integration / DEV / H3; deployed confirmation / QE / H4.

##### Preconditions

- **Tier / owner:** E2E / [QE].
- A legacy ComputeInstance fixture with neither private managed registration state nor Volume ID status entries. Unresolved managed requests are covered by TC-C-06 and must not enter this path.
- Existing AAP storage mappings and the current physical storage backend.

##### Steps

1. Reconcile and delete the legacy instance using the existing workflow.
2. Inspect AAP inputs, DataVolumes and Storage API calls.

##### Expected Results

- No Volume IDs are fabricated or adopted from existing DataVolumes.
- Legacy AAP storage selection and deletion remain unchanged.
- No managed record Delete is issued for an ID that was never persisted.

## Console test cases — OSAC-7763

These cases cover the VMaaS UI follow-up [OSAC-7763](https://redhat.atlassian.net/browse/OSAC-7763), not backend lifecycle or physical-disk cleanup. The Storage table is implemented by [OSAC-8717](https://redhat.atlassian.net/browse/OSAC-8717) and [OSAC PR #3119](https://github.com/osac-project/osac/pull/3119). The current PRD requires Volume IDs visible in the UI, and Jira specifies separate ID and state columns. The merged UI presents Volume **names**, sizes and tiers, with IDs as fallback and no Volume-state column. Bat-Zion confirmed the name-based presentation after discussion with UX and said state should be added once it is meaningful. [PR #624](https://github.com/osac-project/enhancement-proposals/pull/624) proposes aligning the PRD; it is not yet merged. Jira alignment and tracking for the later UI state work remain open; see G10. Bat-Zion confirmed that the delete warning in [OSAC-8718](https://redhat.atlassian.net/browse/OSAC-8718) is intended for this release and still needs implementation; TC-UI-06 depends on its deployment.

**Shared prerequisites:** An explicitly authorized disposable deployment containing the UI and backend feature, with working UI authentication, tenant-scoped users, VM provisioning, a ready LVMS-backed storage tier and sufficient compute and disk capacity. Verify tenant quota and default networking readiness; a provider admin may need to grant the disposable user tenant-admin access through a role binding. NetApp is not required for the planned LVMS run. [OSAC-6925](https://redhat.atlassian.net/browse/OSAC-6925) records a subsequent placeholder-topology implementation that differs from the original backend plan; it does not establish a deployed UI or LVMS lifecycle pass. Confirm the target build and usable storage before execution. Record the deployment/build, storage backend and tier, execution date and outcome. The existing VM Playwright journey configures a boot and additional disk; it can be extended, but does not yet assert these storage cases. No UI CI run is implied by the backend CI profile; the [runner container](https://github.com/osac-project/osac/pull/2461) is separate from CI integration.

Use uniquely named test resources and record their IDs and ownership immediately after creation. Run cleanup on both success and failure: delete only verified run-owned VMs, wait for removal, and clean up any run-owned prerequisites in reverse dependency order. Do not delete shared fixtures. Protect credentials and tenant data in logs and browser artifacts. Use bounded waits for registration and provisioning, not fixed sleeps. A missing fixture, unavailable service or unobserved transient is **Not run**, not a pass. Capture failures and retained resources without secrets.

**Tier and status:** All six cases are QE-owned deployed browser E2E, proposed for Playwright under `osac-ui/apps/e2e-tests/src/vmaas/`; none has been automated. On 2026-12-17, a manual Titan60 run with LVMS `local` and UI image digest `sha256:90d5fdb0d43725b859d40ad1810eaec01638c20d839d4cd130d5548359a1042b` verified the TC-UI-01 two-disk display and API comparison as a tenant admin; the Tenant User variant remains unverified. It also checked TC-UI-02 help and read-only controls; the tier-description fixture was unavailable. The two-disk delete dialog had no disk-count warning; TC-UI-06 remains conditional on the OSAC-8718 fix being deployed. TC-UI-03–05 were not run. On 2026-12-20, Bat-Zion said the feature is ready for QA apart from the delete-dialog fix. Use the real UI, proxy, authentication and service responses. Existing UI component tests in PR #3119 use controlled fixtures for loading, error, missing-record, fallback, empty-state and pagination behavior; they are supporting coverage, not evidence of a deployed browser pass. Do not deliberately damage shared resources to trigger failure states.

### TC-UI-01: Show registered boot and additional disks

**Interface Change:** IC-4 (status visibility); UI presentation follows OSAC-8717.
**Priority:** High
**Tier / owner / harness:** Deployed E2E / QE / H-UI.

1. As a Tenant User, create a run-owned VM with a boot disk and one additional disk of different sizes, using a ready LVMS tier. Record the VM ID and wait for registration and provisioning.
2. Read the VM's `status.volumes` and corresponding public Volume records with the same authorized tenant identity; record each disk key, ID, Volume name, size and tier as the comparison oracle.
3. Open the VM's Storage section, wait for the details to load and compare each displayed row with its corresponding record. Refresh and repeat the comparison. During loading, IDs and placeholder sizes may appear temporarily; wait for the completed Volume reads before comparing names, sizes and tiers.

**Expected on the merged UI:** `Storage (2)` is shown with exactly two rows, the record name (or ID if the name is unavailable), correct size and tier for each disk, and a **Boot disk** label only on the boot row. Values remain correct after refresh. The Conditions table remains available. A missing record or failed read is not a successful comparison. This observed implementation check does **not** establish that each Volume ID is visible when a name exists, or that Volume state is displayed; those PRD/Jira assertions remain unresolved under G10 and must not be marked passed on a name-only row.

### TC-UI-02: Storage help and read-only controls

**Interface Change:** UI presentation follows OSAC-8717.
**Priority:** High
**Tier / owner / harness:** Deployed E2E / QE / H-UI.

1. Open the Storage section of the VM from TC-UI-01 and activate its help control.
2. If the selected tier has a description, activate its tier popover; otherwise use a run-owned VM whose selected tier has a configured description.
3. Inspect the Storage table and section for disk controls.

**Expected:** Help explains that disks are created with the VM, cannot be added on this page afterward and are deleted with the VM. The tier popover shows the configured tier name and description. There is no Actions column, add/edit disk action or copy control in this section. An unavailable tier-description fixture leaves the popover check Not run.

### TC-UI-03: Empty or registration-pending Storage

**Interface Change:** IC-4 (registration status); UI presentation follows OSAC-8717.
**Priority:** High
**Tier / owner / harness:** Deployed E2E / QE / H-UI.

1. For each fixture below, read the run-owned VM's public `status.volumes` and PROVISIONED condition, then open Storage while the list is empty. Verify the state using the real deployed API, not mocked browser responses.
2. Record the result separately for each condition. If its fixture or state is unavailable, mark that scenario Not run and record the blocker under the QE follow-up; never change shared infrastructure to force it.

| Empty-list scenario | Safe deployed fixture / follow-up |
|---------------------|-----------------------------------|
| PROVISIONED=True | Use a verified run-owned legacy VM created before Volume registration, with an empty public list and true condition, if an isolated legacy fixture is available. Otherwise Not run; QE to arrange one under OSAC-9313. |
| `VolumeRegistrationPending` | In a fully isolated disposable deployment, use a test-owned registration barrier to hold the first disk before its Volume ID is recorded; confirm the real public condition and empty list. The barrier is proposed, not an existing fixture; if unavailable or the state is missed, Not run; QE and Fulfillment DEV to establish it under OSAC-9313. |
| `VolumeRegistrationFailed` | In the same isolated setup, inject a controlled registration failure for the run-owned VM through an authorized test-only service fixture, then confirm the real public condition and empty list. This fixture is proposed; if unavailable or no matching condition appears, Not run; QE and Fulfillment DEV to establish it under OSAC-9313. |
| Other or absent condition | Use a run-owned VM whose public empty list and other or absent PROVISIONED condition can be observed, for example during early creation; if the state cannot be captured reproducibly, Not run; QE to identify a safe fixture under OSAC-9313. |

Release any test-only barrier or failure injection during teardown and verify removal of run-owned resources. Do not deliberately disrupt a shared service or alter a public response.

**Expected:** `Storage (0)` appears without a volume table. A PROVISIONED=True fixture shows `No volumes registered.`; a pending-reason fixture shows `Volume registration pending`; a `VolumeRegistrationFailed` fixture shows `Volume registration failed`; other conditions show `Storage details pending`. The Conditions section remains available. Each unavailable state is Not run; a transient that was never observed cannot pass.

### TC-UI-04: Paginate registered disks

**Interface Change:** UI presentation follows OSAC-8717.
**Priority:** Medium
**Tier / owner / harness:** Deployed E2E / QE / H-UI.

1. In an isolated deployment with sufficient quota, capacity and supported per-VM disk limits, create a run-owned VM with one boot disk and at least five additional disks on the ready LVMS tier. Record the authorized status and Volume records. Wait for registration and open Storage. This fixture has not been verified on Titan60; if the deployment or catalog cannot support it safely, mark pagination Not run and have QE and UI owners establish a supported fixture under OSAC-9313.
2. Visit every page in order and collect the displayed rows. Compare the complete collection against the recorded records for omissions and duplicates, then return to the first page. Also inspect the two-disk VM from TC-UI-01.

**Expected:** The heading count matches the full registered list. With the default page size, the first page has five rows and subsequent pages expose the remaining rows without omissions or duplicates. Navigation returns to the original rows. The two-disk table has no pagination control. If six disks cannot be provisioned safely, this case is Not run; fixture-based component pagination tests do not replace it.

### TC-UI-05: Keep VM storage private between tenants

**Interface Change:** IC-4 (tenant-visible status); UI presentation follows OSAC-8717.
**Priority:** High
**Tier / owner / harness:** Deployed E2E / QE / H-UI.

1. Use independent non-admin users in tenants A and B with no cross-tenant access. Each has a run-owned VM with registered disks; record the VM URLs and Volume IDs using the respective authorized user.
2. As B, verify B's own VM and storage rows are visible. Use B's tenant-authenticated public `Volumes/Get` to read B's own Volume ID as a positive control. Search for A's unique VM name and attempt A's recorded VM URL. Inspect relevant successful browser responses in memory for A's VM and Volume identifiers; do not print response bodies.
3. As B, call the same public `Volumes/Get` for A's known Volume ID. Then, as A, successfully read that same ID using A's tenant identity and verify A can still view its own VM and storage rows. Keep identities and credentials isolated.

**Expected:** B sees its own VM and storage and can read its own Volume; A can read its own Volume. B's direct read of A's known Volume is denied or returns not found without the Volume record or its details. B cannot view A's VM or storage; A's VM and Volume identifiers do not appear in B's relevant successful responses, and direct navigation does not render A's details. A successful cross-tenant Volume read is a failure. Authentication failure, server error, missing positive controls or an unavailable second tenant makes the isolation check inconclusive, not a pass.

### TC-UI-06: Warn before deleting attached disks

**Interface Change:** Separate delete-confirmation UI in OSAC-8718.
**Priority:** High
**Tier / owner / harness:** Deployed E2E / QE / H-UI.
**Dependency:** OSAC-8718 is intended for this release but must be implemented and deployed before this case can pass.

1. On the verified run-owned two-disk VM, open the delete confirmation. Inspect the warning, then cancel and verify the VM and storage remain visible.
2. Reopen the confirmation and, with authorization to delete this run-owned VM, confirm deletion. Wait until that VM is removed from the tenant's list.
3. If a safe run-owned VM fixture with zero registered volumes is available, open its delete confirmation and cancel.

**Expected:** For two registered volumes, the modal states the count and that attached disks are permanently deleted and the action cannot be undone; it does not list individual disks. Cancel leaves the VM and its storage visible. Confirm removes the selected VM from the list. With zero registered volumes, the existing confirmation has no disk-count sentence; if that fixture is unavailable, the zero-volume check is Not run. This case does not prove Volume-record ordering or physical-disk deletion; backend cases cover their own boundaries.

## Gaps

### Requirement Coverage Gaps

The backend portions of the PRD's create, delete and status visibility behaviors have planned cases. UI visibility is outside the backend design but has separately owned console cases in this plan; Jira and the merged UI contract still need alignment. Extra physical disk allocation is accepted under Storage ownership and has no absence test or special merge gate. TC-P-01 retains actual API acceptance, including the unresolved LVMS topology compatibility, and TC-C-06's recovery contract remains an explicit release blocker until qualified against real API/database commits. Deletion coverage uses the accepted existing AAP/operator completion boundary and adds confirmed record removal before parent archival. TC-D-01 covers deployed ordering, TC-D-02 retry/confirmation failures, TC-D-03 early cancellation/restart/finalizer branches and TC-P-01 the real API/database contract.

### Interface Change Coverage Gaps

| Interface | Cases |
|-----------|-------|
| IC-1 | TC-C-02, TC-S-01 |
| IC-3 | TC-C-01, TC-C-05, TC-C-06, TC-P-01 |
| IC-4 | TC-C-01, TC-C-05, TC-C-06, TC-V-01, TC-UI-01, TC-UI-03, TC-UI-05 |
| IC-5 | TC-C-06, TC-D-01, TC-D-02, TC-D-03, TC-P-01 |
| IC-6 | TC-C-06, TC-D-01, TC-D-02, TC-D-03, TC-S-01 |

### Execution and decision gaps

| Gap | Missing evidence / required action | Owner and tracking |
|-----|------------------------------------|--------------------|
| G1 | API compatibility: add supported-tier fixtures to TC-P-01 and verify the actual pre-AAP request returns a usable ID. Current LVMS rejects missing node topology; any required fix belongs to Storage. Backend allocations and their cleanup are Storage-owned, and extra physical disks do not fail this feature's tests or impose a separate merge prerequisite. No zero-allocation fixture or provider-operation observer is required. | VMaaS DEV owns caller assertions under [OSAC-6040](https://redhat.atlassian.net/browse/OSAC-6040); Storage owns extra physical disk handling and separate API/reconciler/LVMS compatibility work. Concrete implementation Task and separate Storage follow-up URL are not yet supplied. |
| G2 | Release blocker: implement per-disk dispatch/outcome persistence and recovery using parent-derived request values and exact scope, and pass TC-C-06 for both a crash after the attempted marker commits but before Create and a real committed Create whose response is lost. The pre-Create case must retain the unresolved intent and parent without dispatch after restart/cancellation. Existing required names, uniqueness and filtered List are building blocks; the combined contract has not been executed. Any required API change belongs to separate Storage work. | Fulfillment DEV; [OSAC-6040](https://redhat.atlassian.net/browse/OSAC-6040). Concrete implementation Task not created. |
| G4 | Existing AAP tests need a registered case that executes real DataVolume tasks and checks annotation while proving source/class selection is unchanged. | AAP DEV; add assertions to H3 in the OSAC-6040 implementation work. |
| G5 | H4 needs fixtures for existing AAP job progression, early cancellation and test-owned Volume-record finalizer retention, plus ordered assertions for TC-D-01/03. Add them in an isolated stack using current AAP deletion tasks. Backend absence verification is not required by the accepted contract. | QE with VMaaS support; [OSAC-6040](https://redhat.atlassian.net/browse/OSAC-6040). Concrete QE Task not created. |
| G6 | The PRD's standalone-delete wording conflicts with existing public Volume CRUD behavior. Clarify the requirement; this feature uses existing Volume API authorization and introduces no deletion-policy change. | PRD owner; [OSAC-6037](https://redhat.atlassian.net/browse/OSAC-6037). |
| G7 | UI console cases TC-UI-01–06 are not automated; see the console section for partial manual results. Track the OSAC-8717 contract alignment in G10, deploy the OSAC-8718 fix for TC-UI-06, and establish safe fixtures for empty states and pagination. UI CI is not yet connected. | QE and UI owner; [OSAC-7763](https://redhat.atlassian.net/browse/OSAC-7763), automation [OSAC-9313](https://redhat.atlassian.net/browse/OSAC-9313), [OSAC-8717](https://redhat.atlassian.net/browse/OSAC-8717), [OSAC-8718](https://redhat.atlassian.net/browse/OSAC-8718) and [OSAC-8858](https://redhat.atlassian.net/browse/OSAC-8858). |
| G8 | Add Fulfillment Get/Delete cleanup before every existing parent-finalizer release path. Extend H2/H1 with TC-D-02/03 for partial deletion, pending records, lookup failures, cancellation and restart. Existing AAP/operator completion remains a consumed dependency. | Fulfillment DEV; [OSAC-6040](https://redhat.atlassian.net/browse/OSAC-6040). Concrete Tasks not created. No new AAP physical check, operator cleanup checkpoint or Volume API implementation is included. |
| G9 | Add H5 pre-Create crash barriers, request traces and response-loss/restart cases for TC-C-06, plus real Delete/Get/finalizer-retention assertions for TC-P-01, including normal deletion-pending visibility and archival. Qualify name uniqueness, the private API's `system` creator independently of the parent creator, and exact parent-scope reads. Mocked clients cannot qualify the recovery release gate. | VMaaS DEV; [OSAC-6040](https://redhat.atlassian.net/browse/OSAC-6040), concrete implementation Task not created. |
| G10 | The current PRD requires Volume IDs in the UI and OSAC-8717 specifies ID and state columns, but the merged UI shows names with ID fallback and no state column. Bat-Zion confirmed the name-based UI after UX discussion and said state should be added when meaningful. [PR #624](https://github.com/osac-project/enhancement-proposals/pull/624) proposes changing the PRD to names and deferring state until the [OSAC-7318](https://redhat.atlassian.net/browse/OSAC-7318) lifecycle work; it is open, not an accepted PRD change. Align OSAC-8717 and TC-UI-01 once the contract is accepted; identify tracking for subsequent UI state work, since OSAC-7318 itself excludes UI design. A name-only observation does not pass the current PRD's ID-visibility requirement or state coverage. | Product and UI owners; [OSAC-6037](https://redhat.atlassian.net/browse/OSAC-6037), [OSAC-8717](https://redhat.atlassian.net/browse/OSAC-8717), lifecycle dependency [OSAC-7318](https://redhat.atlassian.net/browse/OSAC-7318), and QE automation [OSAC-9313](https://redhat.atlassian.net/browse/OSAC-9313). |
| G11 | TC-UI-03's ready-empty, pending, failed and other-condition fixtures and TC-UI-04's six-disk fixture have not been established on Titan60. Track each unavailable deployed scenario as Not run; component fixtures are supporting evidence only. | QE with UI/Fulfillment DEV; [OSAC-9313](https://redhat.atlassian.net/browse/OSAC-9313). |

Registration-condition coverage is planned within TC-C-01/05/06 and TC-V-01. H1/H2 still need the Pending/Failed message, retry, workload handoff, public API visibility and existing CLI JSON/YAML assertions; Fulfillment DEV owns them under OSAC-6040. They add no new condition type or Storage observer. TC-C-05 now also maps to IC-4 because it checks the public failure and retry condition.

The former Storage implementation/status-tracking cases TC-C-03 and TC-C-04 and gap G3 remain outside this feature. TC-C-05 covers known caller outcomes; TC-C-06 retains the lost-response and pre-Create crash contract using existing capabilities. TC-D-01/02/03 retain their IDs and IC mappings and exercise the accepted existing-workload/record-removal contract. Their earlier independent physical-cleanup assertions and the proposed H6 operator-checkpoint harness are superseded. TC-P-02 and H7 are retired after the user's physical-duplication agreement with Storage; their IDs are not reused. Actual API acceptance remains in TC-P-01, while zero-allocation/backend-operation qualification and its special merge gate are removed. Release qualification still requires the documented real API fixtures and passing record-recovery evidence.

## Summary

| Metric | Count |
|--------|-------|
| Planned test cases | 16 (10 backend, 6 UI) |
| Critical | 8 |
| High | 7 |
| Medium | 1 |
| Low | 0 |
| Cases proposed for eventual automation | 16 |
| UI cases automated | 0 / 6 |
| Manual UI execution | Partial checks only; see console section |
| Backend PRD groups with planned cases | 4 / 4 |
| UI console cases | 6 planned; not automated, with partial manual results recorded above |
| Active backend interface changes with planned cases | 5 / 5 |
| Cases executed during drafting/revision | Partial manual UI checks; see console section |
