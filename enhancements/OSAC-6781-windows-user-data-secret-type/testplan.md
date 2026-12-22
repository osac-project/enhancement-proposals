# Testplan — OSAC-6781

## Overview

- **Feature:** OSAC-6781 — Add a Dedicated Secret Type for Windows User Data
- **Total test cases:** 85 (parameterized rows count individually): 67 `[DEV]`
  and 18 `[QE]`
- **Requirements covered:** 8 of 9
- **Interface changes covered:** 3 of 4

The PRD has no numbered requirements. The FR/NFR identifiers below are the
design-local traceability aliases defined in the design's Proposal section;
they label the PRD clauses and direct feature-owner decisions without adding
requirements.

Ownership follows the tier. The 67 `[DEV]` cases exercise Unit or Fulfillment
component-integration boundaries and are automated by the owning DEV work.
The 18 `[QE]` cases (8 groups) are Secret API/CLI and tenant-isolation checks
run through the installed gateway, Keycloak tenant identities and the
release-matched `osac` CLI of a full OSAC deployment (the CI-replica
environment). They add deployed-environment evidence for behavior the DEV tiers
own in process or on Kind; they do not repeat the XML parser corpus. Each `[QE]`
group is a thin selection: the DEV case it comes from is named in its
**Source DEV case** line.

All cases are planned automation. No `[QE]` test is implemented or has been
run: its suite is proposed and its execution status is Not run. The deployed
cases do not exercise operator, AAP or provider provisioning or a guest; the
Gaps section lists what is not covered at the deployed tier.

## Test Case Index

| ID | Owner | Scenario | IC | Priority |
|----|-------|----------|----|----------|
| TC-FR1-01 | [DEV] | Public API exposes and stores the dedicated type | IC-1 | critical |
| TC-FR1-02 | [DEV] | CLI creates a Windows user-data Secret | IC-3 | high |
| TC-FR1-03 | [QE] | Installed CLI creates and reads back a Windows user-data Secret | IC-3 | high |
| TC-FR1-04 | [QE] | Public API contract against the deployed service | IC-1 | critical |
| TC-FR2-01 | [DEV] | Creation rejects invalid XML forms (9 variants) | IC-1 | high |
| TC-FR2-02 | [DEV] | Creation accepts format-only XML (3 variants) | IC-1 | high |
| TC-FR2-03 | [DEV] | Creation enforces the 64 KiB limit before parsing (2 variants) | IC-1 | high |
| TC-FR2-04 | [DEV] | Windows XML byte and transport boundaries (7 variants) | IC-1, IC-2 | high |
| TC-FR2-05 | [QE] | Deployed creation rejects malformed XML (4 variants) | IC-1 | high |
| TC-FR2-06 | [QE] | Deployed creation enforces the 64 KiB boundary (2 variants) | IC-1 | high |
| TC-FR2-07 | [QE] | Deployed creation rejects non-UTF-8 input (3 variants) | IC-1 | high |
| TC-NFR1-01 | [DEV] | Creation rejects prohibited directives without external access (4 variants) | IC-1 | critical |
| TC-NFR1-02 | [DEV] | Secret creation errors and diagnostics redact content | IC-1 | critical |
| TC-NFR1-03 | [QE] | Deployed rejection of directives keeps API and CLI output content-free (3 variants) | IC-1, IC-3 | critical |
| TC-FR3-01 | [DEV] | Windows VM accepts the dedicated type | IC-2 | critical |
| TC-FR3-02 | [DEV] | VM create/update rejects OS/type mismatches (6 variants) | IC-2 | critical |
| TC-FR3-03 | [DEV] | Update masks and unchanged references receive the defined checks (9 variants) | IC-2 | critical |
| TC-FR3-04 | [DEV] | A set Secret reference cannot be replaced or removed (4 variants) | IC-2 | critical |
| TC-FR3-05 | [DEV] | Inline edits and switching to a typed Secret retain validation (6 variants) | IC-2 | high |
| TC-NFR2-01 | [DEV] | VM create/update preserves Secret access boundaries (6 variants) | IC-2 | critical |
| TC-NFR2-02 | [DEV] | VM responses omit resolved Secret data | IC-2 | critical |
| TC-NFR2-03 | [QE] | Deployed VM create rejects cross-project, shared and other-tenant Windows Secret references (3 variants) | IC-2 | critical |
| TC-FR4-01 | [DEV] | Linux, unspecified OS, and bare-metal types remain exact (4 variants) | IC-2 | critical |
| TC-FR7-01 | [DEV] | Windows user-data Secret data is immutable | IC-1 | critical |
| TC-FR7-02 | [QE] | Deployed update cannot change data or type; metadata update and delete work | IC-1 | critical |
| TC-FR8-01 | [DEV] | Hub-backed Windows user-data Secret is rejected | IC-1 | high |

## Test Cases

### QE deployed-suite shared preconditions

These apply to every `[QE]` case (`Tier / owner: E2E / [QE]`).

- **Environment:** a full OSAC deployment such as the CI-replica
  single-node-OpenShift cluster from the `osac-test-env` skill, with Fulfillment,
  PostgreSQL, Vault and Keycloak from the installer profile. The `osac` CLI is
  built from the same git ref as the cluster (the `osac-run-e2e` prerequisite)
  so client/server version skew cannot cause a failure.
- **Proposed suite:** `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`
  (proposed; it does not exist yet). Run from the osac repository root:
  `uv run pytest -n 0 tests/e2e/vmaas/regression/test_windows_user_data_secret.py`
  (proposed command). The `vmaas/regression` tier is not selected by the PR job
  or the default manual VMaaS full-install workflow (`vmaas/sanity`), so CI
  selection is an unresolved prerequisite (see Gaps).
- **Existing fixtures and helpers, reused (verified in `tests/e2e/`):**
  `cli`, `jwt_cli_user`, `jwt_grpc_tenant1`, `jwt_grpc_tenant1_admin`,
  `jwt_grpc_tenant2_admin`, `private_grpc` and `default_disk_image`/
  `default_instance_type`/`default_network_attachment`/`vm_template` from
  `tests/e2e/conftest.py` and `tests/e2e/vmaas/conftest.py`;
  `GRPCClient.call`/`call_unchecked` in `tests/e2e/core/grpc_client.py`;
  `unique_name` in `tests/e2e/core/helpers.py`; and the Secret and cleanup
  helpers in `tests/e2e/vmaas/regression/ssh_key_registry/helpers.py`
  (`_secrets`, `_create_owned_secret`, `_cleanup_secrets`, `_rpc_status`). The
  existing `_create_project_secret` hard-codes `--type ssh-public-key` and the
  `public_key` field, so it cannot create a Windows Secret and is not reused.
- **New, proposed helpers (do not exist yet):** a project-scoped Windows
  Secret creation helper (type-parameterized, modeled on
  `_create_project_secret`), a runtime XML fixture builder
  (UTF-8 BOM, size padding, malformed, directive and UTF-16 byte variants) and
  a wrapper that sends `Secrets/Create` with byte-valued `data` through
  `grpcurl` (values are base64 in the JSON request).
- **Per-case discipline:** a unique resource name and a random content sentinel
  embedded in each submitted document; every created resource is deleted in a
  finalizer; after every rejected Create, `Secrets/Get` by name or `Secrets/List`
  with filter `this.metadata.name == "<name>"` returns no Secret. "Content-free"
  means the gRPC message and the CLI stdout/stderr contain neither the sentinel
  nor any submitted XML.
- **Real vs omitted (all `[QE]` cases):** real gateway, authentication,
  Fulfillment public (and, where stated, private) API, PostgreSQL, Vault and
  CLI. Operator, AAP, KubeVirt providers and any guest are not exercised.

### FR-1: Expose the dedicated type through the public API and CLI

#### TC-FR1-01: [DEV] Public API exposes and stores the dedicated type

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Preconditions:** a tenant user in a project, a unique Secret name per run, and this valid XML fixture as `data["userdata"]`: `<?xml version="1.0" encoding="utf-8"?><unattend xmlns="urn:schemas-microsoft-com:unattend"><settings pass="specialize"><component name="Microsoft-Windows-Shell-Setup"><ComputerName>qe-win</ComputerName></component></settings></unattend>`.
**Steps:** 1. Create a Secret through the public API with type `WINDOWS_USER_DATA` and the fixture XML. → 2. Get the Secret through the public API.
**Expected:** Create and Get return type `WINDOWS_USER_DATA`; Get returns the submitted `userdata` bytes, while the Create response follows the existing mutating-response data-omission contract.

#### TC-FR1-02: [DEV] CLI creates a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Preconditions:** a logged-in tenant user in a project, a unique Secret name per run (shown here as `windows-answer`), and `Unattend.xml` containing: `<?xml version="1.0" encoding="utf-8"?><unattend xmlns="urn:schemas-microsoft-com:unattend"><settings pass="specialize"><component name="Microsoft-Windows-Shell-Setup"><ComputerName>qe-win</ComputerName></component></settings></unattend>`.
**Steps:** 1. Run `osac create secret --name windows-answer --type=windows-user-data --from-file=userdata=Unattend.xml`. → 2. Get the Secret through the public API.
**Expected:** The command prints the created name and ID, and Get returns type `WINDOWS_USER_DATA` with `data["userdata"]` byte-equal to the file.

#### TC-FR1-03: [QE] Installed CLI creates and reads back a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR1-02.
**Boundary:** the release-matched `osac` CLI, gateway and tenant JWT against the deployed Fulfillment service and Vault. Nothing is faked.

##### Preconditions

- Shared QE preconditions. Identity: `jwt_cli_user` (tenant user).
- A fixture file starting with the UTF-8 BOM bytes `EF BB BF`, then `<?xml version="1.0" encoding="utf-8"?><unattend><settings pass="specialize"/><!--SENTINEL--></unattend>`.

##### Steps

1. Run `osac create secret --name <unique> --type=windows-user-data --from-file=userdata=<fixture>` as `jwt_cli_user`.
2. Run `osac get secrets <unique> -o json`.
3. Run `osac delete secret <unique>`, then `osac get secrets <unique> -o json`.

##### Expected Results

- Step 1 exits 0 and stdout contains the name and a UUID (the `_created_secret_id` pattern); stdout and stderr do not contain the sentinel.
- Step 2 reports type `SECRET_TYPE_WINDOWS_USER_DATA` (or the CLI's rendering of it) and `data.userdata` base64-decodes to bytes identical to the file, including the BOM.
- Step 3: delete exits 0 and the following `osac get secrets <unique> -o json` exits 0 and prints an empty JSON array (`[]`), because the CLI lists by name before fetching; the check asserts the Secret is absent from the output, not a not-found error.

#### TC-FR1-04: [QE] Public API contract against the deployed service

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR1-01.
**Boundary:** deployed public gateway and Fulfillment with real Vault persistence. Nothing is faked.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` with type `SECRET_TYPE_WINDOWS_USER_DATA` and `data.userdata` = base64 of `<unattend>SENTINEL</unattend>`.
2. Call `Secrets/Get` with the returned `id`.
3. Positive control: call `Secrets/Create` with type `SECRET_TYPE_USER_DATA` and `data.userdata` = base64 of `#cloud-config\nruncmd: [true]\n` (not XML), then `Secrets/Get`.
4. Delete both Secrets.

##### Expected Results

- Step 1 succeeds; the response has a non-empty `id`, the unique name and type `SECRET_TYPE_WINDOWS_USER_DATA`, and carries no `data` (the existing mutating-response omission contract).
- Step 2 returns type `SECRET_TYPE_WINDOWS_USER_DATA` and `data.userdata` equal to the submitted bytes.
- Step 3: both calls succeed and Get returns the exact non-XML bytes, so generic user data is not subjected to the XML check.
- Step 4: both deletes succeed.

### FR-2: Require nonempty UTF-8 XML at Secret creation and limit acceptance to format validation

##### Shared Preconditions

- A tenant identity may create Secrets in an existing project.
- Each request uses type `WINDOWS_USER_DATA` and a unique name.

#### TC-FR2-01: [DEV] Creation rejects invalid XML forms (parameterized)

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

#### TC-FR2-02: [DEV] Creation accepts format-only XML (parameterized)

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

#### TC-FR2-03: [DEV] Creation enforces the 64 KiB limit before parsing (parameterized)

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

#### TC-FR2-04: [DEV] Windows XML byte and transport boundaries (parameterized)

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

#### TC-FR2-05: [QE] Deployed creation rejects malformed XML (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-01 (4 of its 9 rows).
**Boundary:** validation behind the real gateway and database; the parser corpus stays DEV-owned. Nothing is faked.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`, unique name) with the `{input}` row.
2. Call `Secrets/List` with filter `this.metadata.name == "<name>"`.

##### Expected Results

| Input | Expected Result |
|---|---|
| `data` has key `other` and no `userdata` | gRPC `InvalidArgument` whose message contains `requires a non-empty data["userdata"]`; the List is empty. |
| `userdata` is zero-length | `InvalidArgument` with the same required/non-empty message; the List is empty. |
| Truncated document `<unattend><settings>SENTINEL` | `InvalidArgument` whose message contains `not well-formed XML`; the message does not contain the sentinel; the List is empty. |
| Duplicate attribute `<unattend x="1" x="2">SENTINEL</unattend>` | `InvalidArgument` whose message contains `not well-formed XML`; no sentinel; the List is empty. |

#### TC-FR2-06: [QE] Deployed creation enforces the 64 KiB boundary (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-03.
**Boundary:** the 64 KiB limit through the deployed gateway and database. Nothing is faked.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`) with the `{input}` row.
2. `Secrets/Get` or `Secrets/List` by the unique name.

##### Expected Results

| Input | Expected Result |
|---|---|
| Well-formed `<unattend><!--` + padding + `--></unattend>` exactly 65,536 bytes | Create succeeds; Get returns the 65,536 bytes unchanged; the Secret is deleted afterwards. |
| Malformed `<unattend>` + padding with no end tag, 65,537 bytes | `InvalidArgument` whose message contains `exceeds the maximum of 65536 bytes`, not a malformed-XML message; the List is empty. |

#### TC-FR2-07: [QE] Deployed creation rejects non-UTF-8 input (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-04 (the Secret API rows).
**Boundary:** byte-valued `Secret.data` through the real gateway. The inline `UserDataSource` string is not exercised (see Gaps).

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`) with `data.userdata` set to the base64 of the `{input}` bytes.
2. `Secrets/List` by the unique name.

##### Expected Results

| Input bytes | Expected Result |
|---|---|
| UTF-8 text `<?xml version="1.0" encoding="UTF-16"?><unattend/>` | `InvalidArgument` whose message contains `unsupported encoding`; the List is empty. |
| The same document encoded as UTF-16LE with a `FF FE` BOM | `InvalidArgument` with the fixed unsupported-encoding message; no submitted bytes in the message; the List is empty. |
| Raw invalid UTF-8 `FF 80 3C 72 6F 6F 74 2F 3E` with no declaration | `InvalidArgument` with the fixed unsupported-encoding message; the List is empty. |

### NFR-1: Reject directives, perform no external resolution, and keep errors content-free

##### Shared Preconditions

- A controlled HTTP endpoint records any request made to it.
- A controlled temporary local file contains a second unique sentinel.
- Each Secret value contains a unique sentinel that must not appear in API
  errors or captured fulfillment-service logs.

#### TC-NFR1-01: [DEV] Creation rejects prohibited directives without external access (parameterized)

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

#### TC-NFR1-02: [DEV] Secret creation errors and diagnostics redact content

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

#### TC-NFR1-03: [QE] Deployed rejection of directives keeps API and CLI output content-free (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-3 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV cases:** TC-NFR1-01 and TC-NFR1-02.
**Boundary:** externally visible API and CLI output only. Zero Vault writes, parse ordering and absence of server-side file or network access are proven in process by DEV and are not claimed here. A sanitized error is not evidence of zero external access.

##### Steps

1. For the first two rows, call `Secrets/Create` as `jwt_grpc_tenant1`; for the third, run `osac create secret --type=windows-user-data --from-file=userdata=<file>` as `jwt_cli_user`.
2. `Secrets/List` by the unique name.

##### Expected Results

| Input | Expected Result |
|---|---|
| `<!DOCTYPE unattend><unattend>SENTINEL</unattend>` | `InvalidArgument` whose message contains `prohibited XML directive`; no sentinel; the List is empty. |
| `<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/hostname">]><x>&e;</x>` | The same `InvalidArgument`; the message contains neither the sentinel nor `file:///etc/hostname`; the List is empty. |
| CLI file `<root>SENTINEL` (malformed) | Non-zero exit; combined stdout and stderr contain `not well-formed XML` and not the sentinel; the List is empty. |

### FR-3: Windows VM references require the dedicated type and retain image-OS checks

##### Shared Preconditions

- The tenant project contains Windows and Linux DiskImages and valid Secrets of
  both user-data types.

#### TC-FR3-01: [DEV] Windows VM accepts the dedicated type

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Preconditions:** a tenant user in a project; an available Windows DiskImage (guest OS family Windows); a `WINDOWS_USER_DATA` Secret with unique name created from the TC-FR1-01 fixture XML in the same project; a valid instance type, network attachment and storage tier.
**Steps:** 1. Create a ComputeInstance selecting the Windows DiskImage and the Secret by name. → 2. Get the ComputeInstance.
**Expected:** Create succeeds; Get contains the canonical Secret ID and name and retains the Windows DiskImage reference.

#### TC-FR3-02: [DEV] VM create/update rejects OS/type mismatches (parameterized)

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

#### TC-FR3-03: [DEV] Update masks and unchanged references receive the defined checks (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Shared Preconditions

- Create a supported Windows instance with a valid `WINDOWS_USER_DATA` Secret.
- Reuse the existing PostgreSQL-backed server fixtures and controlled Secret
  resolver/store. Snapshot the persisted spec before each independent row.

##### Steps

1. Update using the mask and body in the row. Use a complete valid spec for a
   parent `spec` mask and a complete valid object for an omitted mask.
2. Get the instance and compare its persisted state with the snapshot.
3. For rows that do not select the source, verify no user-data Secret lookup,
   store fetch, or XML validation occurs. For selected references, run the
   normal resolver/type/access/key/size checks and return only canonical refs.

##### Expected Results

| Mask and request | Expected Result |
|---|---|
| Metadata-only mask; body omits source | Requested metadata changes; the stored source and rest of the spec are unchanged; no user-data validation occurs. |
| Metadata-only mask; body also supplies a different Secret | Only selected metadata changes; the supplied source is ignored; no user-data validation occurs. |
| Explicit non-nil empty mask; body supplies a different source | No persisted field changes and no user-data validation occurs. |
| Exact source mask; same Secret by ID | Update succeeds after normal reference validation and retains canonical ID/name. |
| Exact source mask; same Secret by name | Update succeeds after normal reference validation and retains canonical ID/name. |
| Child mask `spec.user_data_source.secret`; same reference | Update succeeds after normal reference validation; source identity and other spec fields are unchanged. |
| Parent mask `spec`; complete unchanged valid spec | Update succeeds after normal reference validation and preserves the canonical source. |
| Omitted mask; complete object with unchanged valid source and changed mutable metadata | Full replacement succeeds after normal reference validation and preserves the canonical source. |
| Exact source mask; same reference after the referenced Secret is deleted | Update returns content-free `InvalidArgument` for the missing Secret; the persisted instance is unchanged. An unchanged reference does not skip lookup. |

#### TC-FR3-04: [DEV] A set Secret reference cannot be replaced or removed (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Steps

1. Create a supported Windows instance with a valid typed Secret and snapshot
   its persisted spec.
2. Submit each independent replacement/removal request below.
3. Get the instance and inspect the controlled resolver calls.

##### Expected Results

| Request | Expected Result |
|---|---|
| Exact source mask; different valid typed Secret | Immutable-field `InvalidArgument` before replacement lookup; persisted source/spec unchanged. |
| Exact source mask; source omitted | Immutable-field `InvalidArgument`; persisted source/spec unchanged. A missing value must not skip this check. |
| Exact source mask; valid inline XML | Immutable-field `InvalidArgument`; persisted source/spec unchanged. |
| Omitted mask; complete object with only its source removed | Immutable-field `InvalidArgument`; persisted source/spec unchanged. |

#### TC-FR3-05: [DEV] Inline edits and switching to a typed Secret retain validation (parameterized)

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

#### TC-NFR2-01: [DEV] VM create/update preserves Secret access boundaries (parameterized)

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
| Windows Secret in the shared tenant | Both operations return `InvalidArgument` stating shared Secrets cannot be used. |
| Windows Secret owned by another tenant | Both operations return a sanitized not-found/denied `InvalidArgument` without revealing the foreign Secret. |

#### TC-NFR2-02: [DEV] VM responses omit resolved Secret data

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Create, Get, and explicitly Update an unchanged typed reference on a Windows ComputeInstance using a Secret whose XML contains a unique sentinel. → 2. Serialize the public Create/Get/Update responses and captured logs.
**Expected:** Responses contain only the canonical Secret ID/name reference, and neither responses nor logs contain the resolved `userdata` bytes or sentinel.

#### TC-NFR2-03: [QE] Deployed VM create rejects cross-project, shared and other-tenant Windows Secret references (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-NFR2-01 (its Create rows; DEV's deployed spec is skipped under OSAC-8472).
**Boundary:** two real tenants and the real tenancy checks behind the public `ComputeInstances/Create`, with the reference rejected at lookup. The `default_disk_image` is a Linux image, and the reference lookup (scope, shared-tenant) runs before the OS-specific type check, so these rows prove the access isolation of `WINDOWS_USER_DATA` Secrets; the OS/type mismatch rows stay with DEV (TC-FR3-02). Rejected requests never reach the operator, so no VM is provisioned and no guest runs.

##### Preconditions

- Shared QE preconditions, plus `default_instance_type`, `default_network_attachment`, `default_storage_tier` and `vm_template`.
- Valid `WINDOWS_USER_DATA` Secrets (unique names, sentinel in the XML): in a second project of tenant1 (created by `jwt_grpc_tenant1_admin` through the proposed project-scoped Windows Secret helper); in the `shared` tenant (created through `private_grpc` with `metadata.tenant` `shared`, as in `test_secret_registry.py`); in tenant2 (created by `jwt_grpc_tenant2_admin`).

##### Steps

1. As `jwt_grpc_tenant1`, call `ComputeInstances/Create` in the default project with `spec.template` = `vm_template`, `spec.disk_image` = `default_disk_image`, `spec.instance_type` = `default_instance_type`, `spec.boot_disk.storage_tier` = `default_storage_tier`, `spec.network_attachments` = `default_network_attachment`, and `spec.user_data_source.secret.id` set to the `{reference}` Secret ID.
2. List ComputeInstances by the unique name, and `Secrets/Get` the foreign Secret as its owner.

##### Expected Results

| Reference | Expected Result |
|---|---|
| Windows Secret in another project of tenant1 | `InvalidArgument` carrying the reference-lookup rejection (the scope-denial reason or `there is no secret with identifier or name '<id>'`), not a secret-type mismatch message; the message contains no sentinel or XML; no ComputeInstance is found. Because the image is Linux, a type-mismatch `InvalidArgument` would also be returned if the lookup wrongly succeeded, so the access-specific message is what proves isolation. |
| Windows Secret in the shared tenant | `InvalidArgument` whose message contains `shared secrets cannot be used as user_data_source.secret references`; no ComputeInstance is found. |
| Windows Secret owned by tenant2 | `InvalidArgument` stating there is no such secret, without revealing the foreign Secret's name, project or content; no ComputeInstance is found. |

After every row the owner still reads its Secret unchanged, and all created Secrets and projects are deleted.

### FR-4: Preserve Linux USER_DATA and BareMetalInstance behavior

#### TC-FR4-01: [DEV] Linux, unspecified OS, and bare-metal types remain exact (parameterized)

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

#### TC-FR7-01: [DEV] Windows user-data Secret data is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Update `data` on an existing `WINDOWS_USER_DATA` Secret with an update mask selecting `data`. → 2. Get the Secret.
**Expected:** Update returns `InvalidArgument` stating `data` is immutable for `WINDOWS_USER_DATA`, and Get returns the original bytes.

#### TC-FR7-02: [QE] Deployed update cannot change data or type; metadata update and delete work

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR7-01.
**Boundary:** the public `Secrets/Update` and `Secrets/Delete` through the deployed gateway. Nothing is faked.

##### Steps

1. As `jwt_grpc_tenant1`, create a `WINDOWS_USER_DATA` Secret and keep its original bytes.
2. Call `Secrets/Update` with update mask `data` and different valid XML.
3. Call `Secrets/Update` with update mask `type` and type `SECRET_TYPE_USER_DATA`.
4. `Secrets/Get`.
5. Call `Secrets/Update` with update mask `metadata.labels` and one label, then `Secrets/Get`.
6. `Secrets/Delete`, then `Secrets/Get`.

##### Expected Results

- Steps 2 and 3 each return `InvalidArgument` whose message contains `immutable`; no sentinel.
- Step 4 returns the original type and bytes.
- Step 5 succeeds and Get shows the label with type and bytes unchanged.
- Step 6 succeeds and the following Get returns `NotFound`.

### FR-8: Reject the new type for Hub-backed Secrets

#### TC-FR8-01: [DEV] Hub-backed Windows user-data Secret is rejected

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

All behavioral requirements have planned automated test cases (`[DEV]`,
`[QE]` or both); this document does not claim those tests have been
implemented or executed.

### Interface Change Coverage Gaps

- **IC-4** is documentation-only. It has no behavioral test case; pre-commit
  validation and human/design review verify the files and wording.

All behavioral interface changes map to planned test cases.

### Deployed-tier (`[QE]`) gaps

Each item is intentionally not covered by a `[QE]` case. A follow-up ticket
would record ownership but would not count as coverage.

- **FR-8 (Hub backend rejection, TC-FR8-01):** no deployed case. The behavior
  is reachable only through the private API, not by a tenant, and the DEV
  case already runs the real server and PostgreSQL in process. No deployed-only
  risk was identified. No owner or ticket exists.
- **Inline invalid UTF-8 (IC-1, TC-FR2-04 last row):** `UserDataSource.inline`
  is a protobuf `string`, so invalid UTF-8 is rejected by serialization or
  decoding before the XML validator. The deployed client tooling (`grpcurl`,
  CLI) cannot place invalid UTF-8 in a string, and a client-side rejection says
  nothing about the server. The case stays with DEV (protobuf boundary); the
  deployed byte-valued path is covered by TC-FR2-07. No owner or ticket exists.
- **BareMetalInstance (FR-4):** the rejection of `WINDOWS_USER_DATA` for a
  BareMetalInstance is covered by the active DEV `it/` spec "keeps
  BareMetalInstance user data restricted to generic USER_DATA" in
  `fulfillment-service/it/it_windows_user_data_secret_test.go` and by unit
  tests. A deployed case would need a bare-metal catalog item, instance type
  and inventory for a check that ends at admission. No owner or ticket exists.
  Linux `USER_DATA` behavior is exercised in the deployed stack by the existing
  `tests/e2e/vmaas/sanity/test_compute_instance_user_data.py`; this feature
  adds no case to it.
- **DEV deployed Windows ComputeInstance admission spec:** the `XIt` spec in
  `it_windows_user_data_secret_test.go` is skipped until the OpenBao JWT login
  race is fixed ([OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472)).
  TC-NFR2-03 gives the access-isolation rows deployed evidence meanwhile; it
  does not replace the skipped spec's other rows.
- **UI:** no UI cases. The GUI test plan is waiting for team input; the UI work
  is tracked in [OSAC-8741](https://redhat.atlassian.net/browse/OSAC-8741) and
  osac PR [#2974](https://github.com/osac-project/osac/pull/2974). Unresolved:
  no UI coverage is claimed.
- **CI selection of the `[QE]` suite (unresolved):** `vmaas/regression` is not
  in the PR job or in the default manual VMaaS full-install selection
  (`vmaas/sanity`). Until a caller selects it, the suite runs only by manual
  dispatch of that directory. No owner or ticket exists.

## Planning Evidence Matrix

Owners: `[DEV]` rows are Unit or component-integration work; `[QE]` rows are
deployed E2E. Existing paths below were checked in the osac repository;
paths marked proposed do not exist yet.

| Behavior / owner | Requirement / IC / test cases | Tier and proved boundary | Suite / location | Command, working directory, prerequisites | Real, simulated, and omitted dependencies | Execution status | Gap or follow-up |
|---|---|---|---|---|---|---|---|
| Supplemental static validation: shared enum contract (`proto`) [DEV] | FR-1 / IC-1 / none (build check, not a test case; TC-FR1-01 is covered by the public workflow row below) | Supplemental static generation and lint, not a test tier; private source produces public and Go API values | `proto/private/osac/private/v1/secret_type.proto` and generated outputs | `make generate && make lint` from `proto/`; CleanAPI/Buf toolchain installed | Real generators; no runtime service or persistence | Planned; implemented in OSAC-7712; not re-run for this plan | None |
| Secret create validation (`fulfillment-service`) [DEV] | FR-2, NFR-1 / IC-1 / TC-FR2-01, TC-FR2-02, TC-FR2-03, TC-FR2-04, TC-NFR1-01, TC-NFR1-02 | Component integration (server/database); request validation occurs before Vault/database commit | `internal/servers/secret_validation_test.go`, `private_secrets_server_test.go`, `user_data_validation_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; test PostgreSQL available through suite setup | In-process real server validation and real PostgreSQL where suite fixtures apply; Vault and external HTTP endpoint controlled; no deployed API | Planned; implemented; not re-run for this plan | Inline invalid-UTF-8 row stays DEV (see Gaps) |
| Secret lifecycle/backend (`fulfillment-service`) [DEV] | FR-7, FR-8 / IC-1 / TC-FR7-01, TC-FR8-01 | Component integration (server/database); update-mask and private Hub admission boundary | `internal/servers/private_secrets_server_test.go`, `secrets_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process servers and real test PostgreSQL; Hub fetcher/Vault controlled | Planned; implemented; not re-run for this plan | FR-8 has no deployed case (see Gaps) |
| Compute/BMI reference compatibility (`fulfillment-service`) [DEV] | FR-2, FR-3, NFR-2, FR-4 / IC-2 / TC-FR2-04, TC-FR3-01, TC-FR3-02, TC-FR3-03, TC-FR3-04, TC-FR3-05, TC-NFR2-01, TC-NFR2-02, TC-FR4-01 | Component integration (server/database); Windows inline UTF-8 validation, create/update exact type and access, mask selection, unchanged-reference checks, immutability, canonicalization, and no-persistence boundary | `internal/servers/user_data_secret_validation_test.go`, `private_compute_instances_server_test.go`, `private_baremetal_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process private servers and real test PostgreSQL; tenancy, Vault, and resource dependencies controlled; no operator/AAP/provider | Planned; implemented; not re-run for this plan | None |
| Public Update adapter (`fulfillment-service`) [DEV] | FR-3, NFR-2 / IC-2 / TC-FR3-03 (exact-source success), TC-FR3-04 (source clear) | Component integration (server/database); public adapter forwards typed refs and preserves immutable-source rejection | `internal/servers/compute_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process public/private adapters and real PostgreSQL; identity/tenancy/Vault controlled; no deployed service or provider | Planned; implemented; not re-run for this plan | None |
| CLI token/help (`fulfillment-service`) [DEV] | FR-1, FR-2 / IC-3 / TC-FR1-02 | Unit; Cobra parser, help, and request construction | `internal/cmd/cli/create/secret/create_secret_cmd_test.go` | `go test ./internal/cmd/cli/create/secret` from `fulfillment-service/` | Real command/parser/filesystem; gRPC client controlled or omitted per case | Planned; implemented; not re-run for this plan | None |
| Public Secret/VM workflow (`fulfillment-service`) [DEV] | FR-1, FR-2, FR-3, NFR-2, FR-4 / IC-1, IC-2, IC-3 / TC-FR1-01, TC-FR1-02, TC-FR2-01, TC-FR2-03, TC-FR2-04, TC-FR3-01, TC-FR3-02 (Create rows), TC-NFR2-01 (Create rows), TC-NFR2-02 (Create/Get) | Component integration; Kind-deployed public/private APIs, auth, storage, reference validation, and CLI | `fulfillment-service/it/it_windows_user_data_secret_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` from repository root; compatible Kind cluster and installer prerequisites | Deployed Fulfillment, Keycloak/auth, PostgreSQL, and Vault in Kind; fixture DiskImages; operator, AAP, KubeVirt and provider omitted | Planned; the Secret and BareMetalInstance specs are active, the ComputeInstance admission spec is skipped (`XIt`) | [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472) |
| Secret CLI and public API in the installed stack [QE] | FR-1 / IC-1, IC-3 / TC-FR1-03, TC-FR1-04 | E2E; release-matched CLI, gateway, tenant JWT, Fulfillment, PostgreSQL and Vault of a full deployment | Proposed `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` | Proposed: `uv run pytest -n 0 tests/e2e/vmaas/regression/test_windows_user_data_secret.py` from the osac repository root; deployed full OSAC (CI-replica SNO), CLI built from the cluster's ref | Real gateway, Keycloak identities, Fulfillment public API, PostgreSQL, Vault, `osac` CLI; operator/AAP/providers not exercised | Planned; Not run (suite not implemented) | CI selection unresolved (see Gaps) |
| Secret creation rejection in the installed stack [QE] | FR-2, NFR-1 / IC-1, IC-3 / TC-FR2-05, TC-FR2-06, TC-FR2-07, TC-NFR1-03 | E2E; rejected input through the deployed gateway leaves no Secret and no content in API or CLI output | Proposed `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` plus a proposed XML fixture builder and byte-valued `Secrets/Create` wrapper | Proposed: same command as above; also `uv run pytest --collect-only tests/e2e/vmaas/regression/` and `uv run ruff check tests/e2e/` from the repository root | Real as above; parser corpus, Vault write count, parse order and server-side file/network access not asserted (DEV in-process) | Planned; Not run | Inline invalid UTF-8 stays DEV (see Gaps) |
| Secret update and delete in the installed stack [QE] | FR-7 / IC-1 / TC-FR7-02 | E2E; deployed `Secrets/Update`/`Delete` | Proposed `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` | Proposed: same command as above | Real as above | Planned; Not run | None |
| Tenant/project isolation of Windows Secret references [QE] | NFR-2 / IC-2 / TC-NFR2-03 | E2E; real two-tenant public `ComputeInstances/Create` rejects a foreign reference at lookup | Proposed `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`; reuses `jwt_grpc_tenant1`, `jwt_grpc_tenant2_admin`, `private_grpc`, `ssh_key_registry/helpers.py` | Proposed: same command as above; a second project and a shared-tenant Secret need private API access | Real tenants, gateway and Fulfillment; Linux `default_disk_image` used because lookup precedes the OS type check; rejected requests never reach the operator | Planned; Not run | DEV spec skipped, [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472) |
| Linux user-data regression in the deployed stack (existing) | FR-4 / IC-2 | E2E; existing deployed Linux `USER_DATA` Secret to ComputeInstance journey | `tests/e2e/vmaas/sanity/test_compute_instance_user_data.py` | `uv run pytest -n 0 tests/e2e/vmaas/sanity/test_compute_instance_user_data.py` from the repository root; deployed VMaaS prerequisites | Real Fulfillment, operator, AAP, KubeVirt and guest per `docs/testing/e2e.md` | Existing suite; no new case; not run for this plan | None |
| User/API documentation (`docs`, `proto`) | FR-5 / IC-4 / gap only | Documentation/static review | `docs/guides/secrets-guide.md`, `docs/guides/developer/computeinstance-guide.md`, proto comments | Applicable pre-commit checks from repository root; human review required | No runtime boundary; not claimed as behavioral coverage | Not applicable | Documentation review only |

Update cases extend the existing private-server suite; use the existing
public adapter for a focused successful typed-reference update and a rejected
source clear. Reuse existing shared-resolver key/size cases and inline-update
fixtures rather than duplicating the XML corpus or every mask/type/access
combination.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 85 |
| `[DEV]` | 67 |
| `[QE]` | 18 |
| Critical | 46 |
| High | 39 |
| Medium | 0 |
| Low | 0 |
| Automated | 85 |
| Manual | 0 |
| Requirements with test cases | 8 / 9 |
| Interface changes with test cases | 3 / 4 |

---

## Provenance

Authored: revise @ design 0.15.0 - 760cf64, workspace ibengal/OSAC-7713 @ 7454d812c (157 behind origin/main, dirty)
Phases: revise, revise

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"7454d812c (dirty)","source_repo_branch":"ibengal/OSAC-7713","commits_behind_main":157,"commits_ahead_main":2,"main_ref":"main","phases":["revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":true} -->
