# Testplan — OSAC-6781

## Overview

- **Feature:** OSAC-6781 — Add a Dedicated Secret Type for Windows User Data
- **Total test cases:** 67 (parameterized rows count individually)
- **Requirements covered:** 8 of 9
- **Interface changes covered:** 3 of 4

The PRD has no numbered requirements. The FR/NFR identifiers below are the
design-local traceability aliases defined in the design's Proposal section;
they label the PRD clauses and direct feature-owner decisions without adding
requirements.

All planned test cases are owned by `[DEV]` work because they exercise Unit or
Fulfillment component-integration boundaries. No `[QE]` case is required
because this feature does not change a deployed cross-component journey.

## Test Case Index

| ID | Scenario | IC | Priority |
|----|----------|----|----------|
| TC-FR1-01 | Public API exposes and stores the dedicated type | IC-1 | critical |
| TC-FR1-02 | CLI creates a Windows user-data Secret | IC-3 | high |
| TC-FR2-01 | Creation rejects invalid XML forms (9 variants) | IC-1 | high |
| TC-FR2-02 | Creation accepts format-only XML (3 variants) | IC-1 | high |
| TC-FR2-03 | Creation enforces the 64 KiB limit before parsing (2 variants) | IC-1 | high |
| TC-FR2-04 | Windows XML byte and transport boundaries (7 variants) | IC-1, IC-2 | high |
| TC-NFR1-01 | Creation rejects prohibited directives without external access (4 variants) | IC-1 | critical |
| TC-NFR1-02 | Secret creation errors and diagnostics redact content | IC-1 | critical |
| TC-FR3-01 | Windows VM accepts the dedicated type | IC-2 | critical |
| TC-FR3-02 | VM create/update rejects OS/type mismatches (6 variants) | IC-2 | critical |
| TC-FR3-03 | Update masks and unchanged references receive the defined checks (9 variants) | IC-2 | critical |
| TC-FR3-04 | A set Secret reference cannot be replaced or removed (4 variants) | IC-2 | critical |
| TC-FR3-05 | Inline edits and switching to a typed Secret retain validation (6 variants) | IC-2 | high |
| TC-NFR2-01 | VM create/update preserves Secret access boundaries (6 variants) | IC-2 | critical |
| TC-NFR2-02 | VM responses omit resolved Secret data | IC-2 | critical |
| TC-FR4-01 | Linux, unspecified OS, and bare-metal types remain exact (4 variants) | IC-2 | critical |
| TC-FR7-01 | Windows user-data Secret data is immutable | IC-1 | critical |
| TC-FR8-01 | Hub-backed Windows user-data Secret is rejected | IC-1 | high |

## Test Cases

### FR-1: Expose the dedicated type through the public API and CLI

#### TC-FR1-01: Public API exposes and stores the dedicated type

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Create a Secret through the public API with type `WINDOWS_USER_DATA` and valid `data["userdata"]` XML. → 2. Get the Secret through the public API.
**Expected:** Create and Get return type `WINDOWS_USER_DATA`; Get returns the submitted `userdata` bytes, while the Create response follows the existing mutating-response data-omission contract.

#### TC-FR1-02: CLI creates a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Steps:** 1. Run `osac create secret --name windows-answer --type=windows-user-data --from-file=userdata=Unattend.xml` with a valid XML file. → 2. Get the Secret through the public API.
**Expected:** The command prints the created name and ID, and Get returns type `WINDOWS_USER_DATA` with `data["userdata"]` byte-equal to the file.

### FR-2: Require nonempty UTF-8 XML at Secret creation and limit acceptance to format validation

##### Shared Preconditions

- A tenant identity may create Secrets in an existing project.
- Each request uses type `WINDOWS_USER_DATA` and a unique name.

#### TC-FR2-01: Creation rejects invalid XML forms (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Steps

1. Call public `Secrets/Create` using the `{input}` row.
2. Get or list the attempted Secret by its unique name.

##### Expected Results

| Input | Expected Result |
|---|---|
| Missing `userdata` key | Create returns `InvalidArgument` stating that `data["userdata"]` is required and nonempty; no Secret is found. |
| Zero-length `userdata` | Create returns the same required/nonempty `InvalidArgument`; no Secret is found. |
| Whitespace-only `userdata` | Create returns `InvalidArgument` stating that a well-formed XML document with one root is required; no Secret is found. |
| Truncated/malformed XML | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |
| Attributes without separating whitespace, e.g. `<unattend a="1"b="2"/>` | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |
| Malformed processing-instruction target, e.g. `<?a/b data?><unattend/>` | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |
| Duplicate attributes in one start tag, e.g. `<unattend x="1" x="2"/>` | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |
| Two root elements | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |
| Non-whitespace text outside the root | Create returns the fixed malformed-document `InvalidArgument`; no Secret is found. |

#### TC-FR2-02: Creation accepts format-only XML (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Steps

1. Create a Windows user-data Secret for each XML value below.
2. Get each Secret.

##### Expected Results

| XML value | Expected result |
|---|---|
| `<?xml version="1.0"?><?setup mode?><custom-root/>` | Create succeeds and Get returns the submitted bytes unchanged. The declaration and processing instruction are accepted, and the arbitrary root demonstrates format-only validation. |
| `<unbound:custom-root unbound:setting="value"/>` | Create succeeds and Get returns the submitted bytes unchanged. XML 1.0 name syntax is checked, but prefix binding is not. |
| `<custom-root xmlns:a="urn:example" xmlns:b="urn:example" a:setting="one" b:setting="two"/>` | Create succeeds and Get returns the submitted bytes unchanged. The two attribute names are distinct under XML 1.0; expanded-name uniqueness from Namespaces in XML is not checked. |

#### TC-FR2-03: Creation enforces the 64 KiB limit before parsing (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Steps

1. Call public `Secrets/Create` using the `{input}` row.
2. Get or list the attempted Secret by its unique name.

##### Expected Results

| Input | Expected Result |
|---|---|
| Well-formed XML in `userdata` exactly 65,536 bytes long | Create succeeds; Get returns the submitted bytes unchanged. |
| Malformed XML in `userdata` 65,537 bytes long | Create returns the fixed, content-free size-limit `InvalidArgument`, showing the length check ran before XML parsing; no Secret is found. |

#### TC-FR2-04: Windows XML byte and transport boundaries (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | high | automated |

##### Steps

1. For rows marked Secret API, call public `Secrets/Create`; for rows marked
   inline API, submit a transport-valid protobuf string to the existing
   Windows `ComputeInstances/Create` validation path.
2. For raw-byte rows, call the shared XML helper and public Secret API. For the
   invalid inline string row, test protobuf serialization/decoding separately.
3. Get successful Secrets. For rejected Secret API requests, look up the
   unique Secret name and inspect Vault write calls.

##### Expected Results

| Path | Input | Expected result |
|---|---|---|
| Secret API and inline API | Valid UTF-8 XML without an XML declaration | Both Create paths succeed; Secret Get returns the exact submitted bytes. |
| Secret API and inline API | Valid UTF-8 XML with `encoding="utf-8"` | Both paths succeed; Secret Get returns the exact submitted bytes. Encoding-name comparison is case-insensitive. |
| Secret API and inline API | Valid UTF-8 XML with a UTF-8 BOM | Both paths succeed; Secret Get returns the original bytes including the BOM. |
| Secret API and inline API | UTF-8 text with an XML declaration specifying `UTF-16` | The transport accepts the string; both paths reach the XML validator and return the fixed, content-free unsupported-encoding `InvalidArgument`. No Secret or ComputeInstance is persisted; Secret creation performs zero Vault writes. |
| Shared helper and Secret API | Actual UTF-16 bytes with a UTF-16 BOM and declaration | The helper rejects the bytes without exposing them or parser details; Secret Create returns a fixed, content-free `InvalidArgument`. No Secret is found and Secret creation performs zero Vault writes. Do not submit these bytes through the inline string field. |
| Shared helper and Secret API | Raw invalid UTF-8 byte sequence without an encoding declaration | The helper rejects the bytes without exposing them or parser details; Secret Create returns a fixed, content-free `InvalidArgument`. No Secret is found and Secret creation performs zero Vault writes. Do not submit these bytes through the inline string field. |
| Inline protobuf transport | Invalid UTF-8 bytes in `UserDataSource.inline` | Protobuf serialization or decoding rejects the value before XML validation. Do not require the validator's custom error or prescribe a particular API status. No ComputeInstance is persisted. |

### NFR-1: Reject directives, perform no external resolution, and keep errors content-free

##### Shared Preconditions

- A controlled HTTP endpoint records any request made to it.
- A controlled temporary local file contains a second unique sentinel.
- Each Secret value contains a unique sentinel that must not appear in API
  errors or captured fulfillment-service logs.

#### TC-NFR1-01: Creation rejects prohibited directives without external access (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

##### Steps

1. Call public `Secrets/Create` with `{directive input}`.
2. Inspect the gRPC status and controlled HTTP endpoint request count.

##### Expected Results

| Directive input | Expected Result |
|---|---|
| Internal DTD declaration | Create returns `InvalidArgument` naming prohibited DTD/directive input; the sentinel is absent and the HTTP request count remains zero. |
| `SYSTEM` external entity pointing at the controlled endpoint | Create returns the same content-free `InvalidArgument`; the HTTP request count remains zero. |
| `SYSTEM` external entity pointing at the controlled local file | Create returns the same content-free `InvalidArgument`; neither the file sentinel nor file contents appear in the response or logs, and no Secret is found. |
| Other XML directive token | Create returns the same content-free `InvalidArgument`; the HTTP request count remains zero. |

#### TC-NFR1-02: Secret creation errors and diagnostics redact content

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

##### Steps

1. Submit malformed Windows XML containing a unique credential-like sentinel to `Secrets/Create`.
2. Capture the gRPC status and fulfillment-service structured logs.

##### Expected Results

- The API call returns `InvalidArgument` with a rule category and no submitted
  bytes or sentinel.
- Captured logs contain the applicable safe validation reason code but no raw
  decoder error, submitted bytes, or sentinel.
- No Secret is persisted.

### FR-3: Windows VM references require the dedicated type and retain image-OS checks

##### Shared Preconditions

- The tenant project contains Windows and Linux DiskImages and valid Secrets of
  both user-data types.

#### TC-FR3-01: Windows VM accepts the dedicated type

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Create a ComputeInstance selecting a Windows DiskImage and a valid `WINDOWS_USER_DATA` Secret by name. → 2. Get the ComputeInstance.
**Expected:** Create succeeds; Get contains the canonical Secret ID and name and retains the Windows DiskImage reference.

#### TC-FR3-02: VM create/update rejects OS/type mismatches (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Steps

1. For each image/type row, exercise both Create and Update. For Update,
   first create a valid instance using inline data, then select
   `spec.user_data_source` to switch to the listed Secret type.
2. On rejected Create, look up the attempted unique name. On rejected Update,
   compare the persisted instance with its pre-update snapshot.

##### Expected Results

Each table row runs once for Create and once for Update: six cases total.

| Image/type | Expected Result |
|---|---|
| Windows image with `USER_DATA` | Both operations return content-free `InvalidArgument` naming the Secret field and expected type `WINDOWS_USER_DATA`; Create stores no instance and Update leaves the instance unchanged. |
| Linux image with `WINDOWS_USER_DATA` | Both operations return content-free `InvalidArgument` expecting `USER_DATA`; Create stores no instance and Update leaves the instance unchanged. |
| Unspecified image OS with `WINDOWS_USER_DATA` | Both operations return content-free `InvalidArgument` expecting `USER_DATA`; Create stores no instance and Update leaves the instance unchanged. |

#### TC-FR3-03: Update masks and unchanged references receive the defined checks (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Shared Preconditions

- Create a supported Windows instance with a valid `WINDOWS_USER_DATA` Secret.
- Reuse the existing PostgreSQL-backed server fixtures and controlled Secret
  resolver/store. Snapshot the persisted spec before each independent row.

##### Steps

1. Update using the mask and body in the row. Use a complete valid spec for a
   parent `spec` mask and a complete valid object for a private nil-mask update.
2. Get the instance and compare its persisted state with the snapshot.
3. For rows that do not select the source, verify the handler skips user-data
   resolution, store fetch, and XML validation. Generic reference validation
   still applies before the handler; use valid references for success cases.
   Selected references receive the normal type/access/key/size checks.

##### Expected Results

| Mask and request | Expected Result |
|---|---|
| Metadata-only mask; body omits source | Requested metadata changes; the stored source and rest of the spec are unchanged; no handler user-data validation occurs. |
| Metadata-only mask; body also supplies a different Secret | Only selected metadata changes; the supplied source is ignored; no handler user-data validation occurs. |
| Explicit non-nil empty mask; body supplies a different source | No persisted field changes and no handler user-data validation occurs. |
| Exact source mask; same Secret by ID | Update succeeds after normal reference validation and retains canonical ID/name. |
| Exact source mask; same Secret by name | Update succeeds after normal reference validation and retains canonical ID/name. |
| Child mask `spec.user_data_source.secret`; same reference | Update succeeds after normal reference validation; source identity and other spec fields are unchanged. |
| Parent mask `spec`; complete unchanged valid spec | Update succeeds after normal reference validation and preserves the canonical source. |
| Private nil mask; complete object with unchanged valid source and changed mutable metadata | Full replacement succeeds after normal reference validation and preserves the canonical source. |
| Public omitted mask; populated source and mutable metadata | Inferred mask selects the supplied fields; the unchanged source receives normal validation. |
| Empty or unrelated spec mask; body supplies a missing Secret reference | Generic reference validation returns content-free `InvalidArgument`; persisted spec remains unchanged. |
| Exact source mask; same reference after the referenced Secret is deleted | Update returns content-free `InvalidArgument` for the missing Secret; the persisted instance is unchanged. An unchanged reference does not skip lookup. |

#### TC-FR3-04: A set Secret reference cannot be replaced or removed (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Steps

1. Create a supported Windows instance with a valid typed Secret and snapshot
   its persisted spec.
2. Submit each independent replacement/removal request below.
3. Get the instance and inspect the controlled handler resolver calls. Earlier
   generic reference or schema validation may reject the request before the
   handler; immutability diagnostics are required only when that check is reached.

##### Expected Results

| Request | Expected Result |
|---|---|
| Exact source mask; different valid typed Secret | `InvalidArgument`; the handler rejects immutability before its own Secret lookup; persisted source/spec unchanged. |
| Exact source mask; source omitted | `InvalidArgument`; persisted source/spec unchanged. A missing value must not skip this check. |
| Exact source mask; valid inline XML | Immutable-field `InvalidArgument`; persisted source/spec unchanged. |
| Private nil mask; complete object with only its source removed | `InvalidArgument`; persisted source/spec unchanged. |

#### TC-FR3-05: Inline edits and switching to a typed Secret retain validation (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

##### Steps

1. Create a Windows instance with valid inline XML and snapshot its spec.
2. Update with an exact `spec.user_data_source` mask using the row's input.
3. Get the instance. Accepted edits change only the selected source; rejected
   edits leave the persisted spec unchanged. Errors and responses omit Secret
   bytes and sentinel values.

##### Expected Results

| Selected source/input | Expected Result |
|---|---|
| Different valid UTF-8 XML inline value | Update succeeds and Get returns that inline value. |
| Malformed XML inline value | Fixed, content-free malformed-document `InvalidArgument`; spec unchanged. |
| Explicit empty inline string | Fixed, content-free no-root/malformed-document `InvalidArgument`; spec unchanged. |
| UTF-8 inline XML declaring `UTF-16` | Fixed, content-free unsupported-encoding `InvalidArgument`; spec unchanged. |
| Different valid inline XML after the image becomes obsolete | Update succeeds through the update-safe image lookup; selected source changes. |
| Same-project `WINDOWS_USER_DATA` Secret with valid `userdata` | Update succeeds after exact type/access/key/size validation, stores the canonical reference, and does not reparse immutable Secret XML. Reuse shared resolver tests for missing/empty keys and the 65,536-byte boundary. |

### NFR-2: Preserve project/tenant boundaries and omit resolved data

#### TC-NFR2-01: VM create/update preserves Secret access boundaries (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Steps

1. For each reference row, as a tenant user exercise Create and an Update
   switching from valid inline Windows data to that reference with an exact
   source mask. Reuse the same access fixtures for both operations.
2. On rejected Create, look up the attempted unique name. On rejected Update,
   compare the persisted spec with its pre-update snapshot.

Each table row runs once per operation: six cases total. Both return the
row's content-free error; Create stores no instance, and Update leaves the
instance unchanged.

##### Expected Results

| Reference | Expected Result |
|---|---|
| Windows Secret in another project of the same tenant | Both operations return `InvalidArgument` without Secret data. |
| Windows Secret in the shared tenant | Both operations return a sanitized `InvalidArgument` without Secret data; a scoped not-found/denied error is also valid. |
| Windows Secret owned by another tenant | Both operations return a sanitized not-found/denied `InvalidArgument` without revealing the foreign Secret. |

#### TC-NFR2-02: VM responses omit resolved Secret data

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Create, Get, and explicitly Update an unchanged typed reference on a Windows ComputeInstance using a Secret whose XML contains a unique sentinel. → 2. Serialize the public Create/Get/Update responses and captured logs.
**Expected:** Responses contain only the canonical Secret ID/name reference, and neither responses nor logs contain the resolved `userdata` bytes or sentinel.

### FR-4: Preserve Linux USER_DATA and BareMetalInstance behavior

#### TC-FR4-01: Linux, unspecified OS, and bare-metal types remain exact (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Steps

1. Create the `{workload}` using the `{type}` Secret.
2. Get or list the workload by its unique name.

##### Expected Results

| Workload | Type | Expected Result |
|---|---|---|
| Linux ComputeInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| Unspecified image OS ComputeInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| BareMetalInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| BareMetalInstance | `WINDOWS_USER_DATA` | Create returns `InvalidArgument` expecting `USER_DATA`; no BareMetalInstance is found. |

### FR-5: Document creation, use, restrictions, and validation limits

FR-5 is documentation-only and is recorded under Requirement Coverage Gaps.

### FR-7: Make data for the new type immutable

#### TC-FR7-01: Windows user-data Secret data is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Update `data` on an existing `WINDOWS_USER_DATA` Secret with an update mask selecting `data`. → 2. Get the Secret.
**Expected:** Update returns `InvalidArgument` stating `data` is immutable for `WINDOWS_USER_DATA`, and Get returns the original bytes.

### FR-8: Reject the new type for Hub-backed Secrets

#### TC-FR8-01: Hub-backed Windows user-data Secret is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Steps

1. Through the authorized private API, create a Secret with type
   `WINDOWS_USER_DATA`, backend `HUB`, complete Hub coordinates, and empty data.
2. Get or list the attempted Secret by its unique name.
3. Submit the equivalent request with the existing `USER_DATA` type and unique
   valid Hub coordinates.

##### Expected Results

- The Windows-type Create returns deterministic `InvalidArgument` stating that
  `WINDOWS_USER_DATA` cannot use the Hub backend, and no Secret is found.
- The existing `USER_DATA` Hub request retains its pre-feature response and
  persistence behavior.

## Gaps

### Requirement Coverage Gaps

- **FR-5** is a documentation deliverable, not runtime behavior. Review must
  verify `docs/guides/secrets-guide.md`,
  `docs/guides/developer/computeinstance-guide.md`, and the generated public
  proto comments cover the creation/use/security/compatibility contract.

All behavioral requirements have planned automated test cases; this document
does not claim those tests have been implemented or executed.

### Interface Change Coverage Gaps

- **IC-4** is documentation-only. It has no behavioral test case; pre-commit
  validation and human/design review verify the files and wording.

All behavioral interface changes map to planned test cases.

## Planning Evidence Matrix

| Behavior / owner | Requirement / IC / test cases | Required tier and proved boundary | Existing or proposed location | Command, working directory, prerequisites | Real, simulated, and omitted dependencies |
|---|---|---|---|---|---|
| Shared enum contract (`proto`) | FR-1 / IC-1 / TC-FR1-01 | Static generation and lint; private source produces public and Go API values | `proto/private/osac/private/v1/secret_type.proto` and generated outputs | `make generate && make lint` from `proto/`; CleanAPI/Buf toolchain installed | Real generators; no runtime service or persistence |
| Secret create validation (`fulfillment-service`) | FR-2, NFR-1 / IC-1 / TC-FR2-01, TC-FR2-02, TC-FR2-03, TC-FR2-04, TC-NFR1-01, TC-NFR1-02 | Unit/server integration; request validation occurs before Vault/database commit | Extend `internal/servers/secret_validation_test.go`, `private_secrets_server_test.go`, and `user_data_validation_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; test PostgreSQL available through suite setup | In-process real server validation and real PostgreSQL where suite fixtures apply; Vault and external HTTP endpoint controlled; no deployed API |
| Secret lifecycle/backend (`fulfillment-service`) | FR-7, FR-8 / IC-1 / TC-FR7-01, TC-FR8-01 | Unit/server integration; update-mask and private Hub admission boundary | Extend `internal/servers/private_secrets_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process servers and real test PostgreSQL; Hub fetcher/Vault controlled |
| Compute/BMI reference compatibility (`fulfillment-service`) | FR-2, FR-3, NFR-2, FR-4 / IC-2 / TC-FR2-04, TC-FR3-01, TC-FR3-02, TC-FR3-03, TC-FR3-04, TC-FR3-05, TC-NFR2-01, TC-NFR2-02, TC-FR4-01 | Unit/server integration; Windows inline UTF-8 validation, create/update exact type and access, mask selection, unchanged-reference checks, immutability, canonicalization, and no-persistence boundary | Extend `internal/servers/user_data_secret_validation_test.go`, `private_compute_instances_server_test.go`, and `private_baremetal_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | Existing in-process private servers and real test PostgreSQL; tenancy, Vault, and resource dependencies controlled; reuse shared resolver key/size tables; no new harness or operator/AAP/provider |
| Public Update adapter (`fulfillment-service`, `[DEV]`) | FR-3, NFR-2 / IC-2 / TC-FR3-03 (exact-source success), TC-FR3-04 (source clear) | Component integration (server/database); public adapter forwards typed refs and preserves immutable-source rejection | Extend `internal/servers/compute_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; existing test PostgreSQL setup | Existing in-process public/private adapters and real PostgreSQL; controlled identity/tenancy/Vault; no deployed service or provider |
| CLI token/help (`fulfillment-service`) | FR-1, FR-2 / IC-3 / TC-FR1-02 | Unit; Cobra parser, help, and request construction | Extend `internal/cmd/cli/create/secret/create_secret_cmd_test.go` | `go test ./internal/cmd/cli/create/secret` from `fulfillment-service/` | Real command/parser/filesystem; gRPC client controlled or omitted per case |
| Public Secret/VM workflow (`fulfillment-service`) | FR-1, FR-2, FR-3, NFR-2 / IC-1, IC-2, IC-3 / TC-FR1-01, TC-FR1-02, TC-FR2-01, TC-FR2-03, TC-FR2-04, TC-FR3-01, TC-FR3-02 (Create rows), TC-NFR2-01 (Create rows), TC-NFR2-02 (Create/Get) | Component integration; deployed public/private APIs, auth, storage, reference validation, and CLI | Proposed `fulfillment-service/it/it_windows_user_data_secret_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` from repository root; compatible Kind cluster and installer prerequisites | Deployed Fulfillment, Keycloak/auth, PostgreSQL, and Vault; fixture DiskImages/network/storage; operator, AAP, KubeVirt, provider, and Windows guest omitted |
| User/API documentation (`docs`, `proto`) | FR-5 / IC-4 / gap only | Documentation/static review | `docs/guides/secrets-guide.md`, `docs/guides/developer/computeinstance-guide.md`, proto comments | Applicable pre-commit checks from repository root; human review required | No runtime boundary; not claimed as behavioral coverage |

Update cases extend the existing private-server suite; use the existing
public adapter for a focused successful typed-reference update and a rejected
source clear. Reuse existing shared-resolver key/size cases and inline-update
fixtures rather than duplicating the XML corpus or every mask/type/access
combination. No deployed update matrix or new fixture framework is required.

No new provider-backed E2E row is required: the feature changes
Fulfillment admission, while operator/AAP payloads and
`userdata`-to-`Unattend.xml` delivery remain unchanged. Existing Windows
delivery coverage continues to own that downstream boundary.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 67 |
| Critical | 38 |
| High | 29 |
| Medium | 0 |
| Low | 0 |
| Automated | 67 |
| Manual | 0 |
| Requirements with test cases | 8 / 9 |
| Interface changes with test cases | 3 / 4 |

---

## Provenance

Authored: revise @ design 0.15.0 - 760cf64, workspace ibengal/OSAC-7713 @ 7454d812c (157 behind origin/main, dirty)
Phases: revise, revise

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"7454d812c (dirty)","source_repo_branch":"ibengal/OSAC-7713","commits_behind_main":157,"commits_ahead_main":2,"main_ref":"main","phases":["revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":true} -->
