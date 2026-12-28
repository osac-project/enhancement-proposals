# Testplan — OSAC-6781

## Overview

- **Feature:** OSAC-6781 — Add a Dedicated Secret Type for Windows User Data
- **Total test cases:** 80 (parameterized rows count individually): 67 `[DEV]`
  and 13 `[QE]`
- **PRD-aligned requirements covered:** 6 of 7 (FR-1 to FR-4, NFR-1, NFR-2;
  FR-5 is documentation-only and is a recorded gap)
- **Design-owner extensions (not PRD-approved, pending alignment):** FR-7 and
  FR-8, 2 of 2 planned; they are reported separately and are not counted as
  PRD coverage
- **Interface changes covered:** 3 of 4
- **Console trace label (not a PRD or design requirement):** UI-1, taken from the
  acceptance criteria of [OSAC-8741](https://redhat.atlassian.net/browse/OSAC-8741);
  1 `[QE]` case (TC-UI1-01, the Windows user-data Secret in the console, QE Task
  [OSAC-9680](https://redhat.atlassian.net/browse/OSAC-9680)), reported separately
  and not counted as PRD coverage
- **Implementation status:** 62 `[DEV]` cases and all 12 pytest `[QE]` cases are
  implemented (a spec on `origin/main` exercises them); the `[QE]` suite lives
  at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`, with its relocation to
  `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in
  osac-project/osac#3465; 5 `[DEV]` cases (TC-NFR2-02, two TC-FR4-01 rows
  and two TC-NFR2-01 Create rows) and the browser case TC-UI1-01 remain proposed
  (see the Status column of the index)

The PRD has no numbered requirements. The FR/NFR identifiers below are the
design-local traceability aliases defined in the design's Proposal section. The
design has no FR-6; the numbering skips from FR-5 to FR-7 and this plan keeps
the design's identifiers. All but FR-7 and FR-8 label PRD clauses (FR-2's UTF-8,
BOM and 64 KiB detail refines the PRD's "well-formed XML"). FR-7 (immutable
data) and FR-8 (Hub-backed rejection) are design-owner decisions that the PRD
does not state; they await alignment with the PRD and product owner, and this
plan does not treat them as approved.

Ownership follows the tier. The 67 `[DEV]` cases exercise Unit or Fulfillment
component-integration boundaries and are automated by the owning DEV work.
The 12 pytest `[QE]` cases (7 groups) are Secret API/CLI and tenant-isolation checks
run through the installed gateway, Keycloak tenant identities and the
release-matched `osac` CLI of a full OSAC deployment (the CI-replica
environment). They add deployed-environment evidence for behavior the DEV tiers
own in process or on Kind; they do not repeat the XML parser corpus or the
active Kind `it/` specs. Each `[QE]` group is a thin selection: the DEV case it
comes from is named in its **Source DEV case** line, and its **Deployed-only
risk** line names what only the installed stack proves.

Why these `[QE]` cases are E2E although they do not exercise the operator, AAP
or a provider: `tests/e2e/AGENTS.md` places "VMaaS/CaaS/BMaaS/storage/reference
lifecycles" at the QE deployed-E2E tier and keeps cross-component suites under
`tests/e2e/`, and `docs/testing/e2e.md` already lists deployed suites with
omitted provider work (the service-account regression row: "no provider-backed
workloads are created"). `ssh_key_registry/test_secret_registry.py` is the
precedent for an API/CLI-only Secret suite in `tests/e2e/vmaas/regression/`.
The deployed boundary here is the real gateway, Keycloak identities, tenancy,
PostgreSQL and Vault plus the release-matched CLI.

Dependency disclosure: the `[QE]` cases need a deployed full OSAC stack
(gateway, Keycloak with two tenants, Fulfillment, PostgreSQL, Vault), the private
API for shared-tenant fixtures, and the suite (implemented on osac main at
  `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`; relocation to
  `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in
  osac-project/osac#3465). The cases never reach the operator, AAP, KubeVirt
  providers or a Windows guest. The FR-3 deployed positive path is not covered
  by any case (see Gaps).

TC-UI1-01 is the one browser case. It is a Playwright journey in `osac-ui`, run
by hand against a deployed stack, and shares only the environment of the other
`[QE]` cases (see its own preconditions). It adds the console surface of IC-1:
the SPA and Go proxy wiring that no API or CLI case reaches.

All cases are planned automation. The 12 pytest `[QE]` tests are implemented on
osac main; none has been executed for this plan, so their execution status here is
Not run. TC-UI1-01 is proposed; its prototype passed 10 consecutive runs on a lab cluster, which is not a run of the merged suite. The Gaps section lists what is
not covered at the deployed tier.

Supplemental static validation, not a test tier: `uv run pytest --collect-only
tests/e2e/vmaas/regression/` and `uv run ruff check tests/e2e/` (for the
suite) and `make generate && make lint` from `proto/`. They are not
test cases and are not counted.

## Test Case Index

Canonical tier is the one tier row in the Planning Evidence Matrix that owns the
case; other specs that touch the same behavior are listed there as supplemental.
Status `implemented` means a spec on `origin/main` exercises the behavior (the
matrix names it); `proposed` means no such spec exists yet. No case was run for
this plan.

Stories: `[DEV]` cases map to the implementation Task [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712); the pytest `[QE]`
cases map to the QE Task [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) under the QE Epic
[OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800); the browser case TC-UI1-01 maps to the QE Task
[OSAC-9680](https://redhat.atlassian.net/browse/OSAC-9680) under the same Epic. Per-case Stories are created by decomposition and are
not invented here.

| ID | Owner | Scenario | IC | Priority | Canonical tier | Status |
|----|-------|----------|----|----------|----------------|--------|
| TC-FR1-01 | [DEV] | Public API exposes the dedicated type | IC-1 | critical | Unit (public server over a mocked private server) | implemented |
| TC-FR1-02 | [DEV] | CLI creates a Windows user-data Secret | IC-3 | high | Component integration (Kind) | implemented |
| TC-FR1-03 | [QE] | Installed CLI creates and reads back a Windows user-data Secret | IC-3 | high | E2E (deployed) | implemented |
| TC-FR2-01 | [DEV] | Creation rejects invalid XML forms (9 variants) | IC-1 | high | Component integration (server/database) | implemented |
| TC-FR2-02 | [DEV] | Creation accepts format-only XML (3 variants) | IC-1 | high | Component integration (server/database) | implemented |
| TC-FR2-03 | [DEV] | Creation enforces the 64 KiB limit before parsing (2 variants) | IC-1 | high | Component integration (server/database) | implemented |
| TC-FR2-04 | [DEV] | Windows XML byte and transport boundaries (7 variants) | IC-1, IC-2 | high | Component integration (server/database) | implemented |
| TC-FR2-05 | [QE] | Deployed creation rejects a zero-length `userdata` value | IC-1 | high | E2E (deployed) | implemented |
| TC-FR2-06 | [QE] | Deployed creation enforces the 64 KiB boundary (2 variants) | IC-1 | high | E2E (deployed) | implemented |
| TC-FR2-07 | [QE] | Deployed creation rejects non-UTF-8 input (2 variants) | IC-1 | high | E2E (deployed) | implemented |
| TC-NFR1-01 | [DEV] | Creation rejects prohibited directives without external access (4 variants) | IC-1 | critical | Component integration (server/database) | implemented |
| TC-NFR1-02 | [DEV] | Secret creation errors and diagnostics redact content | IC-1 | critical | Component integration (server/database) | implemented |
| TC-NFR1-03 | [QE] | Deployed rejection of a file-entity directive keeps API output content-free | IC-1 | critical | E2E (deployed) | implemented |
| TC-FR3-01 | [DEV] | Windows VM accepts the dedicated type | IC-2 | critical | Component integration (server/database) | implemented |
| TC-FR3-02 | [DEV] | VM create/update rejects OS/type mismatches (6 variants) | IC-2 | critical | Component integration (server/database) | implemented |
| TC-FR3-03 | [DEV] | Update masks and unchanged references receive the defined checks (9 variants) | IC-2 | critical | Component integration (server/database) | implemented |
| TC-FR3-04 | [DEV] | A set Secret reference cannot be replaced or removed (4 variants) | IC-2 | critical | Component integration (server/database) | implemented |
| TC-FR3-05 | [DEV] | Inline edits and switching to a typed Secret retain validation (6 variants) | IC-2 | high | Component integration (server/database) | implemented |
| TC-NFR2-01 | [DEV] | VM create/update preserves Secret access boundaries (6 variants) | IC-2 | critical | Component integration (server/database) | implemented (4 variants); proposed (Create with shared-tenant and other-tenant references) |
| TC-NFR2-02 | [DEV] | VM responses omit resolved Secret data | IC-2 | critical | Component integration (server/database) | proposed (no active in-process assertion found) |
| TC-NFR2-03 | [QE] | Deployed VM create rejects cross-project, shared and other-tenant Windows Secret references, with an unknown-ID baseline (4 variants) | IC-2 | critical | E2E (deployed) | implemented |
| TC-FR4-01 | [DEV] | Linux, unspecified OS, and bare-metal types remain exact (4 variants) | IC-2 | critical | Component integration (server/database) | implemented (2 variants: Linux, BareMetalInstance `USER_DATA`); proposed (unspecified-OS `USER_DATA` success; BareMetalInstance `WINDOWS_USER_DATA` rejection) |
| TC-FR7-01 | [DEV] | Windows user-data Secret data is immutable | IC-1 | critical | Component integration (server/database) | implemented |
| TC-FR7-02 | [QE] | Deployed update cannot change data or type; metadata update and delete work | IC-1 | critical | E2E (deployed) | implemented |
| TC-FR8-01 | [DEV] | Hub-backed Windows user-data Secret is rejected | IC-1 | high | Component integration (server/database) | implemented |
| TC-UI1-01 | [QE] | Console creates, inspects, reveals and deletes a Windows user-data Secret | IC-1 (console surface) | high | E2E (deployed browser) | proposed |

## Test Cases

### QE deployed-suite shared preconditions

These apply to every pytest `[QE]` case (`Tier / owner: E2E / [QE]`). The
browser case TC-UI1-01 shares only the **Environment** bullet; its suite,
identity and helpers are in its own preconditions.

- **Environment:** a full OSAC deployment such as the CI-replica
  single-node-OpenShift cluster from the `osac-test-env` skill, with Fulfillment,
  PostgreSQL, Vault and Keycloak from the installer profile. The `osac` CLI is
  built from the same git ref as the cluster (the `osac-run-e2e` prerequisite)
  so client/server version skew cannot cause a failure.
- **Suite:** `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py`
  (implemented and merged at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`;
  the relocation to this directory is coordinated in osac-project/osac#3465).
  Run from the osac repository root:
  `uv run pytest -n 0 tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py`.
  The module carries `pytestmark = pytest.mark.regression`
  (as `ssh_key_registry/test_secret_registry.py` does), each test docstring
  cites its TC ID, and a suite README holds a TC-to-test table (as
  `ssh_key_registry/README.md` does). CI selection is by that marker: the
  `regression` marker is part of the scheduled and manual full-tier runs of
  `e2e-vmaas-full-install.yml` (the schedule on `main` and the manual "VMaaS
  Full Install · sanity + regression" PR variant, `e2e-vmaas-full`,
  `manual_only`), while the PR default and merge queue select only `sanity`
  (`.github/e2e-policy.yml`). No CI change is needed beyond the marker. Note
  that `tests/e2e/AGENTS.md` lists the manual full-install workflow's default
  suite as `vmaas/sanity`, not `vmaas/regression`; a manual run of this suite
  must select the full tier or the `regression` marker explicitly.
- **Existing fixtures and helpers (verified in `tests/e2e/`):**
  `cli`, `jwt_cli_user`, `jwt_grpc_tenant1`, `jwt_grpc_tenant1_admin`,
  `jwt_grpc_tenant2_admin`, `private_grpc`, `default_storage_tier`,
  `default_subnet`, `default_security_group` and `default_disk_image`/
  `default_instance_type`/`vm_template` from `tests/e2e/conftest.py` and
  `tests/e2e/vmaas/conftest.py`; `GRPCClient.call`/`call_unchecked` in
  `tests/e2e/core/grpc_client.py`; `unique_name` in `tests/e2e/core/helpers.py`;
  and, from `tests/e2e/vmaas/regression/ssh_key_registry/helpers.py`, `_secrets`,
  `_created_secret_id`, `_rpc_status`, `_shared_secrets`, `_project_ids_named`,
  `_owned_project_ids_named` and the project-membership helpers
  (`_delete_owned_membership`, `_recover_owned_membership`).
- **Helper changes (proposed):**
  - Extend `_create_owned_secret` (it already takes `secret_type` and `field`)
    with an optional `project` argument that adds `--project <project>`. The
    project-2 Windows Secret is created by `jwt_cli_user` through it, the same
    identity and pattern as the existing `_create_project_secret`, which
    hard-codes `--type ssh-public-key`/`public_key` and is not reused.
  - `_cleanup_secrets` and `_secrets` look only in the CLI's default project, so
    project-2 Secrets need a project-aware cleanup (`--project`); shared-tenant
    Secrets are created and deleted through `private_grpc`
    (`Secrets/Create`/`Secrets/Delete`, found with `_shared_secrets`, as in
    `test_secret_registry.py`); tenant2 Secrets through `jwt_grpc_tenant2_admin`.
  - A runtime XML fixture builder (UTF-8 BOM, size padding, malformed, directive
    and UTF-16 byte variants). No byte-valued `grpcurl` wrapper is needed:
    `GRPCClient.call(data=...)` sends the dict as JSON and `bytes` fields are
    base64 strings, so tests base64-encode the payload.
- **Per-case discipline:** a unique resource name and a random content sentinel
  embedded in each submitted document; every created resource is deleted in a
  finalizer; after every rejected Create, `Secrets/List` with filter
  `this.metadata.name == "<name>"` returns no Secret (`SecretsGetRequest` takes
  only an `id`, so by-name lookups use List). "Content-free" means the gRPC
  message and the CLI stdout/stderr contain neither the sentinel nor any
  submitted XML.
- **Real vs omitted (all `[QE]` cases):** real gateway, authentication,
  Fulfillment public (and, where stated, private) API, PostgreSQL, Vault and
  CLI. Operator, AAP, KubeVirt providers and any guest are not exercised.

### FR-1: Expose the dedicated type through the public API and CLI

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

#### TC-FR1-01: [DEV] Public API exposes the dedicated type

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Tier / status:** canonical tier is Unit (the public server over `mockPrivateSecretsServer`, no database), implemented in `fulfillment-service/internal/servers/secrets_server_test.go` ("maps user-data Secret types to the private contract", L235-283, Create type mapping and data omission; "returns the type and exact data in Get responses", L350-389; List, L285-319). The public server is built over `mockPrivateSecretsServer`, so these specs prove the public type mapping and data redaction, not the Vault/PostgreSQL store; the store round trip is exercised by the Kind `it/` CLI spec (TC-FR1-02, supplemental here).
**Preconditions:** a tenant user (any project member) in a project with Vault as the default Secret backend; a unique Secret name per run that no existing Secret uses; and this valid XML fixture as `data["userdata"]`: `<?xml version="1.0" encoding="utf-8"?><unattend xmlns="urn:schemas-microsoft-com:unattend"><settings pass="specialize"><component name="Microsoft-Windows-Shell-Setup"><ComputerName>qe-win</ComputerName></component></settings></unattend>`.
**Steps:** 1. Create a Secret through the public API with type `WINDOWS_USER_DATA` and the fixture XML. → 2. Get the Secret through the public API.
**Expected:** Create and Get return type `WINDOWS_USER_DATA`; Get returns the submitted `userdata` bytes, while the Create response follows the existing mutating-response data-omission contract.

#### TC-FR1-02: [DEV] CLI creates a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Preconditions:** a logged-in tenant user (`osac login` done) in a project on a Kind deployment that runs the Fulfillment `it/` suite, a unique Secret name per run (shown here as `windows-answer`), and `Unattend.xml` in the working directory containing: `<?xml version="1.0" encoding="utf-8"?><unattend xmlns="urn:schemas-microsoft-com:unattend"><settings pass="specialize"><component name="Microsoft-Windows-Shell-Setup"><ComputerName>qe-win</ComputerName></component></settings></unattend>`.
**Steps:** 1. Run `osac create secret --name windows-answer --type=windows-user-data --from-file=userdata=Unattend.xml`. → 2. Get the Secret through the public API.
**Tier:** canonical tier is the Kind `it/` CLI round-trip spec (`fulfillment-service/it/it_windows_user_data_secret_test.go`), the only active test that performs both steps. The unit CLI suite only checks that `parseSecretType` maps `windows-user-data` and is listed as supplemental coverage, not as this case.
**Expected:** The command exits 0 and prints exactly `Created secret 'windows-answer' (ID: <uuid>).` on stdout (`create_secret_cmd.go`: `Infof(... "Created secret '%s' (ID: %s).\n")`), and Get returns type `WINDOWS_USER_DATA` with `data["userdata"]` byte-equal to the file.

#### TC-FR1-03: [QE] Installed CLI creates and reads back a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR1-02.
**Boundary:** the release-matched `osac` CLI, gateway and tenant JWT against the deployed Fulfillment service and Vault. Nothing is faked.
**Deployed-only risk:** the DEV Kind spec uses a source-built CLI; only this case runs the CLI binary built for the release against the installed gateway with a Keycloak tenant user.

##### Preconditions

- Shared QE preconditions. Identity: `jwt_cli_user` (tenant user).
- A fixture file starting with the UTF-8 BOM bytes `EF BB BF`, then `<?xml version="1.0" encoding="utf-8"?><unattend><settings pass="specialize"/><!--SENTINEL--></unattend>`.

##### Steps

1. Run `osac create secret --name <unique> --type=windows-user-data --from-file=userdata=<fixture>` as `jwt_cli_user`.
2. Run `osac get secrets <unique> -o json`.
3. Run `osac delete secret <unique>`, then `osac get secrets <unique> -o json`.

##### Expected Results

- Step 1 exits 0 and stdout is `Created secret '<unique>' (ID: <uuid>).` (`create_secret_cmd.go`; the `_created_secret_id` pattern extracts the UUID); stdout and stderr do not contain the sentinel.
- Step 2 exits 0 and stdout is one JSON object, not an array: `get_cmd.go` lists by name, fetches the single match with `Get` (Secret uses `UseGetForStructuredOutput`) and `renderJson` prints a lone object unwrapped. The object carries `"@type": "type.googleapis.com/osac.public.v1.Secret"`, `"type": "SECRET_TYPE_WINDOWS_USER_DATA"` (protojson with `UseProtoNames`, enum names) and `data.userdata` as standard base64 that decodes to bytes identical to the file, including the BOM. The test parses stdout as JSON rather than matching text.
- Step 3: `osac delete secret <unique>` exits 0 and prints `Deleted secret '<uuid>'.`; the following `osac get secrets <unique> -o json` exits 0 and its stdout parses to the empty JSON array `[]` (zero matches give an empty list, `renderJson` prints `[]`; the CLI does not return a not-found error). The check asserts that the parsed output equals `[]`.

### FR-2: Require nonempty UTF-8 XML at Secret creation and limit acceptance to format validation

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

##### Shared Preconditions

- A tenant identity may create Secrets in an existing project.
- Each request uses type `WINDOWS_USER_DATA` and a unique name.

#### TC-FR2-01: [DEV] Creation rejects invalid XML forms (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Canonical tier:** Component integration (server/database), the "Secret create validation" matrix row (`user_data_validation_test.go` parser table, `secret_validation_test.go`, `private_secrets_server_test.go`). The Kind `it/` truncated-document and missing-key entries are supplemental.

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

**Canonical tier:** Component integration (server/database), the "Secret create validation" matrix row (`secret_validation_test.go` size row, `private_secrets_server_test.go` exact-limit store/fetch). The Kind `it/` 64 KiB CLI round trip and 65,537-byte entry are supplemental.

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

**Canonical tier:** Component integration (server/database), the "Secret create validation" matrix row for the Secret API and helper rows; the inline-API rows run in `private_compute_instances_server_test.go` (listed as supplemental in the Compute/BMI row). The Kind `it/` BOM and UTF-16-declaration entries are supplemental.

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

#### TC-FR2-05: [QE] Deployed creation rejects a zero-length `userdata` value

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-01 (its zero-length row).
**Boundary:** validation behind the real gateway and database; the parser corpus stays DEV-owned. Nothing is faked.
**Deployed-only risk:** an empty `bytes` map value must survive the installed gateway's request encoding and still be rejected as empty; the Kind `it/` specs cover only the missing-key form.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`, unique name) with `data` = `{"userdata": ""}`.
2. Call `Secrets/List` with filter `this.metadata.name == "<name>"`.

##### Expected Results

- `InvalidArgument` whose message contains `requires a non-empty data["userdata"]`; the List is empty.

#### TC-FR2-06: [QE] Deployed creation enforces the 64 KiB boundary (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-03.
**Boundary:** the 64 KiB limit through the deployed gateway and database. Nothing is faked.
**Deployed-only risk:** a request-size limit in the installed gateway or route could reject or alter a 65,536-byte payload that the Kind `it/` specs (which round-trip 64 KiB through the CLI and reject 65,537 bytes) pass.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`) with the `{input}` row.
2. `Secrets/Get` by the returned `id` for the accepted row; `Secrets/List` by the unique name for the rejected row.

##### Expected Results

| Input | Expected Result |
|---|---|
| Well-formed `<unattend><!--` + padding + `--></unattend>` exactly 65,536 bytes | Create succeeds; Get returns the 65,536 bytes unchanged; the Secret is deleted afterwards. |
| Malformed `<unattend>` + padding with no end tag, 65,537 bytes | `InvalidArgument` whose message contains `exceeds the maximum of 65536 bytes`, not a malformed-XML message; the List is empty. |

#### TC-FR2-07: [QE] Deployed creation rejects non-UTF-8 input (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR2-04 (the raw-byte and UTF-16 Secret API rows; the UTF-8-text-declaring-UTF-16 row is covered by the Kind `it/` spec and was cut).
**Boundary:** byte-valued `Secret.data` through the real gateway. The inline `UserDataSource` string is not exercised (see Gaps).
**Deployed-only risk:** non-UTF-8 bytes (UTF-16LE with BOM, `FF 80 ...`) must pass the installed gateway's request encoding unchanged so that the server, not a transport layer, rejects them; the Kind `it/` specs send only UTF-8 text.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`) with `data.userdata` set to the base64 of the `{input}` bytes (`GRPCClient.call` sends `bytes` fields as base64 strings in JSON).
2. `Secrets/List` by the unique name.

##### Expected Results

| Input bytes | Expected Result |
|---|---|
| UTF-16LE with a `FF FE` BOM of `<?xml version="1.0" encoding="UTF-16"?><unattend/>` | `InvalidArgument` with the fixed unsupported-encoding message; no submitted bytes in the message; the List is empty. |
| Raw invalid UTF-8 `FF 80 3C 72 6F 6F 74 2F 3E` with no declaration | `InvalidArgument` with the fixed unsupported-encoding message; the List is empty. |

### NFR-1: Reject directives, perform no external resolution, and keep errors content-free

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

##### Shared Preconditions

- A controlled HTTP endpoint records any request made to it.
- A controlled temporary local file contains a second unique sentinel.
- Each Secret value contains a unique sentinel that must not appear in API
  errors or captured fulfillment-service logs.

#### TC-NFR1-01: [DEV] Creation rejects prohibited directives without external access (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Canonical tier:** Component integration (server/database), the "Secret create validation" matrix row (`user_data_validation_test.go`, local `httptest` server). The Kind `it/` bare `<!DOCTYPE unattend>` entry is supplemental.

**Preconditions:** a tenant user in a project; a `httptest.NewServer` endpoint that counts requests and a temporary local file holding a unique sentinel, referenced by the `SYSTEM` entity URIs `http://127.0.0.1:<port>/x` and `file://<temp path>`; a unique Secret name per row; Vault double with a zero-write expectation.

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

##### Preconditions

- Public Secrets server over real PostgreSQL with debug request/response body logging enabled (`secrets_validation_integration_test.go` builds the logger with `SetBodies(true)`), and a captured log buffer.
- Malformed document `<unattend><password>SENTINEL-<random></password>` (no closing root tag) in `data["userdata"]`, with a unique Secret name; the sentinel is the credential-like string `SENTINEL-<random>`.

##### Steps

1. Submit malformed Windows XML containing a unique credential-like sentinel to `Secrets/Create`.
2. Capture the gRPC status and fulfillment-service structured logs.

##### Expected Results

- The API call returns `InvalidArgument` with a rule category and no submitted
  bytes or sentinel.
- Captured logs contain the applicable safe validation reason code but no raw
  decoder error, submitted bytes, or sentinel.
- No Secret is persisted.

#### TC-NFR1-03: [QE] Deployed rejection of a file-entity directive keeps API output content-free

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV cases:** TC-NFR1-01 and TC-NFR1-02 (the DOCTYPE-only and CLI-malformed rows were cut as duplicates of the Kind `it/` specs).
**Boundary:** externally visible API output only. Zero Vault writes, parse ordering and absence of server-side file or network access are proven in process by DEV and are not claimed here. A sanitized error is not evidence of zero external access.
**Deployed-only risk:** the installed gateway and error path must not echo the submitted entity URI or document back to a tenant; the Kind `it/` directive spec submits only a bare `<!DOCTYPE unattend>`.

##### Steps

1. As `jwt_grpc_tenant1`, call `Secrets/Create` (type `SECRET_TYPE_WINDOWS_USER_DATA`, unique `metadata.name`) with `data.userdata` = `<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/hostname">]><x>SENTINEL&e;</x>`.
2. `Secrets/List` by the unique name.

##### Expected Results

- Step 1 returns `InvalidArgument` whose message contains `prohibited XML directive` and contains neither `SENTINEL` nor `file:///etc/hostname`.
- Step 2: the List is empty.

### FR-3: Windows VM references require the dedicated type and retain image-OS checks

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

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

##### Preconditions

- Group preconditions (FR-3) plus an available Linux DiskImage, a Windows
  DiskImage and a DiskImage with unspecified guest OS family.
- A `USER_DATA` and a `WINDOWS_USER_DATA` Secret in the caller's project, each
  with a valid `userdata` value, and a valid inline-data instance for the Update
  rows.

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
| Linux image with `WINDOWS_USER_DATA` | Both operations return content-free `InvalidArgument` containing `expected SECRET_TYPE_USER_DATA`; Create stores no instance and Update leaves the instance unchanged. |
| Unspecified image OS with `WINDOWS_USER_DATA` | Both operations return content-free `InvalidArgument` containing `expected SECRET_TYPE_USER_DATA`; Create stores no instance and Update leaves the instance unchanged. |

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

##### Preconditions

- A Windows DiskImage, a second valid `WINDOWS_USER_DATA` Secret in the same
  project as the replacement, and the Windows instance created in the Steps.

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

##### Preconditions

- A Windows DiskImage, a same-project `WINDOWS_USER_DATA` Secret with a valid
  `userdata` value, and, for the obsolete-image row, a DiskImage that can be
  marked obsolete after the instance is created.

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
| Same-project `WINDOWS_USER_DATA` Secret with valid `userdata` | Update succeeds after exact type/access/key/size validation: Get returns `spec.user_data_source.secret` with `id` equal to the Secret's ID and `name` equal to its name, the inline value is cleared, and the immutable Secret XML is not reparsed. The same resolver rejects a Secret whose `userdata` is missing or empty with `InvalidArgument` containing `non-empty 'userdata' entry`, and accepts a 65,536-byte value (`private_compute_instances_server_test.go` "accepts userdata of exactly the maximum size"); a 65,537-byte value is rejected with `InvalidArgument` containing `exceeds the maximum`. |

### NFR-2: Preserve project/tenant boundaries and omit resolved data

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

#### TC-NFR2-01: [DEV] VM create/update preserves Secret access boundaries (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Preconditions

- A Windows DiskImage, a tenant user whose visibility is limited to the caller's
  project, and a valid `WINDOWS_USER_DATA` Secret in each of: another project of
  the same tenant, the shared tenant, and another tenant.
- A Windows instance created with valid inline data for the Update rows.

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
| Windows Secret in another project of the same tenant | Both operations return `InvalidArgument` whose message contains `there is no secret`, with no Secret data. |
| Windows Secret in the shared tenant | Both operations return `InvalidArgument` whose message contains `there is no secret`: the ComputeInstance lookup is scoped to the instance's tenant and project (`NewScopedDAOLookupFunc`), so a shared Secret is not found. The text `shared secrets cannot be used as user_data_source.secret references` is reachable only on the unscoped path used for BareMetalInstances (`validateUserDataSecret`, `user_data_secret_validation.go`). |
| Windows Secret owned by another tenant | Both operations return `InvalidArgument` whose message contains `there is no secret` (in-process the tenancy double bypasses the reference validator; the deployed text is asserted in TC-NFR2-03: `reference validation failed ... not found`, same `InvalidArgument`, no foreign content), without revealing the foreign Secret's name or content. |

Verified against `private_compute_instances_server_test.go`: the cross-project Create table (L5533), the update-scope table (L5579-5643, including its "shared Secret" and "other tenant" entries) and the scope table (L6178-6201). No in-process spec on `origin/main` creates a ComputeInstance that references a shared-tenant or other-tenant Windows Secret, so those two Create variants are proposed; they use the same `validateAndResolveUserDataSecret` path as the implemented Update variants, and TC-NFR2-03 gives deployed evidence for them.

#### TC-NFR2-02: [DEV] VM responses omit resolved Secret data

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Preconditions:** a tenant user in a project; an available Windows DiskImage and valid instance type, network attachment and storage tier; a same-project `WINDOWS_USER_DATA` Secret whose XML contains the sentinel `xml-content-sentinel-<random>`; debug request/response body logging enabled with a captured log buffer. **Status:** proposed; on `origin/main` the sentinel-in-response check for a Windows Secret-backed instance exists only in the skipped `XIt` spec (OSAC-8472), and the active in-process specs do not assert it.

**Steps:** 1. Create, Get, and explicitly Update an unchanged typed reference on a Windows ComputeInstance using a Secret whose XML contains a unique sentinel. → 2. Serialize the public Create/Get/Update responses and captured logs.
**Expected:** Responses contain only the canonical Secret ID/name reference, and neither responses nor logs contain the resolved `userdata` bytes or sentinel.

#### TC-NFR2-03: [QE] Deployed VM create rejects cross-project, shared and other-tenant Windows Secret references, with an unknown-ID baseline (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-NFR2-01 (its Create rows; DEV's deployed spec is skipped under OSAC-8472).
**Boundary:** two real tenants and the real tenancy checks behind the public `ComputeInstances/Create`, with the reference rejected at lookup. The VM specs select a WINDOWS-family DiskImage (`windows_disk_image`, a suite-local fixture mirroring `default_disk_image` with `GUEST_OS_FAMILY_WINDOWS`), so an OS-type mismatch cannot be the rejection cause and the rows prove the access isolation of `WINDOWS_USER_DATA` Secrets; the OS/type mismatch rows stay with DEV (TC-FR3-02). Rejected requests never reach the operator, so no VM is provisioned and no guest runs.
**Deployed-only risk:** real Keycloak identities in two tenants and a real project membership decide what the caller can see. The in-process DEV tests use a tenancy double, and the Kind `it/` spec for this path is skipped (OSAC-8472), so these rejection rows are the only active deployed coverage of real cross-tenant and cross-project Secret-reference isolation.

##### Preconditions

- Shared QE preconditions, plus `default_instance_type`, `default_subnet`, `default_security_group`, `default_storage_tier` and `vm_template`.
- Project 2 of tenant1: created by `jwt_grpc_tenant1_admin` (`Projects/Create`, unique name, owner label). `tenant1_user` is made a member as in `ssh_key_registry/test_authorization.py` (`test_same_key_name_in_different_projects`): `private_grpc` `ProjectMemberships/Create` with role `PROJECT_MEMBERSHIP_ROLE_MANAGER` for `tenant1-user`, poll until `PROJECT_MEMBERSHIP_STATE_READY`, `jwt_cli_user.relogin()`, and rebuild `jwt_grpc_tenant1` from its token factory. The caller can then see both projects, so the lookup, not visibility, rejects the reference.
- Valid `WINDOWS_USER_DATA` Secrets (unique names, sentinel in the XML): in project 2, created by `jwt_cli_user` through the project-parameterized `_create_owned_secret`; in the `shared` tenant, created through `private_grpc` with `metadata.tenant` `shared`, as in `test_secret_registry.py`; in tenant2, created by `jwt_grpc_tenant2_admin`.

##### Steps

1. As `jwt_grpc_tenant1`, call `ComputeInstances/Create` in the default project with a unique `metadata.name` and this gRPC-shaped spec (the `default_network_attachment` fixture is CLI-shaped, `{"subnet": "<id>", "security_groups": ["<id>"]}`, and is not used here): `template` `{"name": "<vm_template>", "shared": true}`, `disk_image` `{"name": "<windows_disk_image>"}`, `instance_type` `{"name": "<default_instance_type>"}`, `boot_disk` `{"storage_tier": {"name": "<default_storage_tier>"}}`, `network_attachments` `[{"subnet": {"id": "<default_subnet>"}, "security_groups": [{"id": "<default_security_group>"}]}]` and `user_data_source` `{"secret": {"id": "<reference id>"}}`. The references are `ComputeInstanceTemplateReference`, `DiskImageReference` and `InstanceTypeReference` messages (id, name, project, shared, tenant); the template carries `"shared": true` while `instance_type` and `disk_image` are passed by name without the flag, exactly as the precedent `control_spec` in `ssh_key_registry/test_authorization.py` does.
2. List ComputeInstances by the unique name, and `Secrets/Get` the foreign Secret by `id` as its owner.

The baseline row uses the same caller, project, spec and arguments, with a random UUID that matches no Secret.

##### Expected Results

| Reference | Expected Result |
|---|---|
| Windows Secret in project 2 of tenant1 | `InvalidArgument` with message `there is no secret with identifier or name '<id>'` (in-handler scoped lookup, `user_data_secret_validation.go`; the Kind `it/` spec asserts `there is no secret` for this case); no sentinel, XML or project-2 name in the message; no ComputeInstance is found. |
| Windows Secret in the shared tenant | `InvalidArgument` with message `there is no secret with identifier or name '<id>'`: the lookup is scoped to the caller's tenant and project, so the shared Secret is not found (the Kind `it/` spec asserts `there is no secret`). The text `shared secrets cannot be used as user_data_source.secret references` is not produced on this path; it is reachable only through the unscoped BareMetalInstance lookup. No ComputeInstance is found. |
| Windows Secret owned by tenant2 | `InvalidArgument` with message `reference validation failed: object.spec.user_data_source.secret: Secret "<id>" not found` (the reference validator rejects before the handler lookup; `reference_validator.go` builds it from the field path and `shortName`, and the Kind `it/` spec asserts the field path); it does not contain the tenant2 Secret's name, project or content; no ComputeInstance is found. |
| Baseline: unknown Secret ID, same caller, project and arguments | `InvalidArgument` with message `reference validation failed: object.spec.user_data_source.secret: Secret "<random uuid>" not found`, the same text as the tenant2 row. The cross-project and shared rows are rejected by the in-handler lookup after the validator passes, so their text differs from the baseline by design; the check compares the status code (`InvalidArgument` for all four) and the absence of foreign names, projects and content, not the full text of those two rows. |

After every row the owner still reads its Secret unchanged. Cleanup, in a finalizer: the project-2 Secret (project-aware delete), the shared Secret (`private_grpc` `Secrets/Delete`), the tenant2 Secret, the membership (`_delete_owned_membership`) and project 2 (`Projects/Delete` by `jwt_grpc_tenant1_admin`).

### FR-4: Preserve Linux USER_DATA and BareMetalInstance behavior

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition.

#### TC-FR4-01: [DEV] Linux, unspecified OS, and bare-metal types remain exact (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Preconditions

- A tenant user in one project with: an available Linux DiskImage, an available DiskImage with unspecified guest OS family, and a ComputeInstance template; for the bare-metal rows a BareMetalInstance catalog item or template, instance type and disk image.
- A `USER_DATA` Secret (`userdata` = `#cloud-config`) and a `WINDOWS_USER_DATA` Secret (`userdata` = `<unattend/>`) in that project; unique workload names.

**Canonical tier and status:** Component integration (server/database), the "Compute/BMI reference compatibility" matrix row. Two rows are implemented: Linux with `USER_DATA` (`private_compute_instances_server_test.go` L2242, "Linux with default regular Secret") and BareMetalInstance with `USER_DATA` (`private_baremetal_instances_server_test.go` L1115, canonical `USER_DATA` Secret). The unspecified-OS `USER_DATA` success row has no dedicated spec (L6203 "rejects a WINDOWS_USER_DATA Secret without a Windows image" covers only the Linux and unspecified-OS rejection side, with `expected SECRET_TYPE_USER_DATA`), so it is proposed. The BareMetalInstance `WINDOWS_USER_DATA` rejection has no in-process spec: it is implemented only in the Kind `it/` spec "keeps BareMetalInstance user data restricted to generic USER_DATA" (it asserts `InvalidArgument`, a message containing `SECRET_TYPE_USER_DATA` and no persisted instance, which matches the expected result below, and it skips when BMaaS is disabled). In-process it is proposed: add a `WINDOWS_USER_DATA` entry to `user_data_secret_validation_test.go` ("rejects a Secret that is not explicitly typed as user data", currently `OPAQUE` only, asserting `expected SECRET_TYPE_USER_DATA`) and a BareMetalInstance create row in `private_baremetal_instances_server_test.go`. The BareMetalInstance catalog-item policy spec (`private_baremetal_instance_catalog_items_server_test.go` L544, "rejects Windows user data") is a different resource and is supplemental only.

##### Steps

1. Create the `{workload}` using the `{type}` Secret.
2. Get or list the workload by its unique name.

##### Expected Results

| Workload | Type | Expected Result |
|---|---|---|
| Linux ComputeInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| Unspecified image OS ComputeInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| BareMetalInstance | `USER_DATA` | Create succeeds and Get contains the canonical Secret reference. |
| BareMetalInstance | `WINDOWS_USER_DATA` | Create returns `InvalidArgument` whose message contains `SECRET_TYPE_USER_DATA`; no BareMetalInstance is found. |

### FR-5: Document creation, use, restrictions, and validation limits

FR-5 is documentation-only and is recorded under Requirement Coverage Gaps.

### FR-7: Make data for the new type immutable

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition. Design-owner extension, not PRD-approved (pending alignment).

#### TC-FR7-01: [DEV] Windows user-data Secret data is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Preconditions:** a private-API caller (the tenant user for the public adapter); an existing `WINDOWS_USER_DATA` Secret in a project with `data["userdata"]` = `<unattend>original</unattend>`; replacement bytes `<unattend>changed</unattend>`.
**Steps:** 1. Update `data` on the Secret with update mask `data` and the replacement bytes. → 2. Get the Secret.
**Expected:** Update returns `InvalidArgument` with message `field 'data' is immutable for secrets of type SECRET_TYPE_WINDOWS_USER_DATA` (`private_secrets_server.go`), and Get returns `<unattend>original</unattend>` unchanged.

#### TC-FR7-02: [QE] Deployed update cannot change data or type; metadata update and delete work

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Tier / owner:** E2E / [QE]. **Source DEV case:** TC-FR7-01.
**Boundary:** the public `Secrets/Update` and `Secrets/Delete` through the deployed gateway. Nothing is faked.
**Deployed-only risk:** the `data` and `type` update-mask rejection and the delete of a Vault-backed Secret, as served by the installed gateway and real Vault; no active Kind `it/` spec updates a Windows Secret, and the DEV test uses a Vault double.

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

**Story:** `[DEV]` cases: [OSAC-7712](https://redhat.atlassian.net/browse/OSAC-7712) (implementation Task); `[QE]` cases: [OSAC-7857](https://redhat.atlassian.net/browse/OSAC-7857) (QE Task under [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800)). Per-case Stories pending decomposition. Design-owner extension, not PRD-approved (pending alignment).

#### TC-FR8-01: [DEV] Hub-backed Windows user-data Secret is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- A private-API caller authorized to create Hub-backed Secrets; a Hub secret fetcher double and Vault double that fail on any call (`Times(0)`).
- Three unique Secret names; complete coordinates `{"hub_id": "hub-1", "namespace": "default", "secret_name": "windows-secret"}`; an existing `USER_DATA` Hub request with its own valid coordinates.

##### Steps

1. Through the authorized private API, create a Secret with type
   `WINDOWS_USER_DATA`, backend `HUB`, complete Hub coordinates, and empty data.
2. Get or list the attempted Secret by its unique name.
3. Submit the equivalent request with the existing `USER_DATA` type and unique
   valid Hub coordinates.

##### Expected Results

- The Windows-type Create returns deterministic `InvalidArgument` stating that
  `SECRET_TYPE_WINDOWS_USER_DATA does not support the HUB backend` (`private_secrets_server.go`), with no Hub fetch or Vault store call, and no Secret is found.
- The existing `USER_DATA` Hub request retains its pre-feature response and
  persistence behavior.

### UI-1: The console creates and manages a Windows user-data Secret

**Story:** the QE Task [OSAC-9680](https://redhat.atlassian.net/browse/OSAC-9680) under the QE Epic [OSAC-7800](https://redhat.atlassian.net/browse/OSAC-7800) owns the case. It validates the console work in [OSAC-8741](https://redhat.atlassian.net/browse/OSAC-8741) (UI Task, merged in osac PR [#2974](https://github.com/osac-project/osac/pull/2974)): "Create Secret: Add a **Windows user data** option to the secret-type dropdown ... create a `windows_user_data` secret using the API's `userdata` field." UI-1 is a trace label for that criterion, not a PRD or design requirement.

This is the console surface of the feature of this plan, OSAC-6781 (a dedicated Secret type for Windows user data): the case creates a Secret of the new type `WINDOWS_USER_DATA` (`SECRET_TYPE_WINDOWS_USER_DATA` in the API; shown as "Windows user data" in the console), checks that the console exposes it as its own type in the Create Secret type dropdown, and shows the stored Unattend.xml only on an explicit Reveal. The Create VM half of OSAC-8741 (user-data dropdown filtering by OS family) has no case here; see Gaps.

#### TC-UI1-01: [QE] Console creates, inspects, reveals and deletes a Windows user-data Secret

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 (console surface) | high | automated |

**Tier / owner:** E2E (deployed browser) / [QE]. **Source DEV case:** none; the UI unit tests of osac PR #2974 (Vitest, in-memory Connect transport) own component behavior and are not enumerated as cases here.
**Boundary:** a real Chromium browser through the deployed osac-ui SPA and Go proxy, Keycloak OIDC login, the gateway and the Fulfillment public API, PostgreSQL and Vault. Nothing is faked.
**Deployed-only risk:** the unit tests cannot show that the deployed SPA offers the `WINDOWS_USER_DATA` type, sends one Create with the `userdata` key to the real gateway, masks the stored value, reveals it byte-exact, and deletes through the proxy. A wrong option name, request shape or masking only fails against the real stack.

##### Preconditions

- Environment as in the shared QE preconditions, with osac-ui deployed and reachable at `OSAC_UI_BASE_URL`; Keycloak certificates are trusted, or `IGNORE_HTTPS_ERRORS=true` is set for a lab cluster.
- A tenant identity that the console shows as "Tenant admin" or "Tenant user" (`OSAC_TENANT_ADMIN_USERNAME` and `OSAC_TENANT_ADMIN_PASSWORD`, with `OSAC_TENANT_USER_TYPE` naming the persona the account menu must show). The Secrets screens are open to every tenant persona. A tenant admin needs the OSAC RoleBinding that grants `tenant-admin`; the Keycloak user alone shows "Tenant user".
- A unique name per run, `pw-wud-<instance>-<8 hex>`, and this single-line, non-sensitive answer file typed into the Windows user data field at 50 ms per key (real keyboard input, not a script value setter): `<?xml version="1.0" encoding="utf-8"?><unattend xmlns="urn:schemas-microsoft-com:unattend"><settings pass="specialize"><component name="Microsoft-Windows-Shell-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS"><ComputerName>qe-win</ComputerName></component></settings></unattend>`. It holds no credential or product key.
- No VM, Windows image, operator, AAP or provider is needed or touched.
- Suite (proposed; UI E2E does not run in CI, [OSAC-4847](https://redhat.atlassian.net/browse/OSAC-4847)): `osac-ui/apps/e2e-tests/src/secrets/windows_user_data.lifecycle.spec.ts`, Playwright project `secret` with teardown project `secret-delete`. Run from `osac-ui/`: `pnpm --filter @osac/playwright exec playwright test --project=secret`, in the Playwright container whose image tag matches the pinned `@playwright/test` version.

##### Steps

1. Log in as the tenant identity and open **Secrets**.
2. Search the list for the unique name and confirm no row exists (an error state does not count as absent).
3. Open **Create secret**, set the name, choose the **Windows user data** type, select **Enter value**, and type the answer file into the Windows user data field.
4. Advance to Review and confirm the type label, the value shown only as "Set" and the XML absent from the page; then **Create**.
5. On the details page read the Type, Key and the value field.
6. Select **Reveal**, read the value, then select **Hide**.
7. Return to the list through the breadcrumb and read the row.
8. Open the Secret again, **Delete** it, confirm the dialog, and search the list for the name.
9. Teardown: delete only the Secret ids this run recorded.

##### Expected Results

- Step 2 finds no row.
- Step 4 sends exactly one Create request; the response carries an object id and the browser lands on `/secrets/<id>`. The page never shows the XML before Reveal.
- Step 5 shows type "Windows user data", key `userdata` and the value masked as `********`.
- Step 6 shows a value byte-equal to the typed XML (the field is compared with `toHaveValue`), and Hide masks it again with no XML in the page text.
- Step 7 lists the Secret with the type label "Windows user data".
- Step 8 sends a delete for the recorded id only (a request for any other id is blocked and fails the test), the browser returns to `/secrets`, and the Secret is absent from the list within 60 seconds.
- Step 9 finds the Secret already absent and deletes nothing else; a leftover Secret from an interrupted run is removed by id, never by name pattern.
- Selectors use accessible roles and names. The type option's accessible name includes its description ("Windows user data Unattend.xml answer file for Windows"), and the delete dialog heading carries a "Warning alert:" prefix, so both are matched by prefix and substring, not by exact text.
- Known console bugs [OSAC-9601](https://redhat.atlassian.net/browse/OSAC-9601) and [OSAC-9622](https://redhat.atlassian.net/browse/OSAC-9622) are outside this case: it never opens the Create VM wizard and never edits a Secret. Entering the XML at full speed intermittently replaces the Secret data step with the console error page ("Unexpected error occurred", React error #185), so the case types at 50 ms per key; that console bug is not filed yet. Tracing and video are off so that secret data never reaches artifacts.

## Gaps

No Jira Stories or acceptance criteria are linked to these cases yet (pending
decomposition under OSAC-7800/7857); traceability runs through the FR/NFR and IC
identifiers only.

No person is assigned to any gap below: owners are roles. Tracking: none, except
where an issue key is shown (OSAC-8472 for the FR-3 skip, OSAC-8741 for the UI);
no key is invented.

### Requirement Coverage Gaps

- **FR-5** is a documentation deliverable, not runtime behavior. Review must
  verify `docs/guides/secrets-guide.md`,
  `docs/guides/developer/computeinstance-guide.md`, and the generated public
  proto comments cover the creation/use/security/compatibility contract.
  Owner: the documentation reviewer of the owning `[DEV]` story.
- **FR-3 deployed positive path (Windows VM accepts the dedicated type):** required
  Kind `it/` integration boundary (design, Integration Tests; `[DEV]`-owned)
  uncovered until OSAC-8472 un-skips; no deployed evidence for
  Windows VM acceptance. The only deployed spec is the skipped `XIt`; TC-NFR2-03
  is a rejection-isolation case on a Windows-family image and is not a substitute. See the
  deployed-tier gaps. Owner: the fulfillment-service `[DEV]` owner. Tracking:
  [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472).
- **FR-7 and FR-8** are design-owner extensions that the PRD does not state; their
  cases are planned but not PRD-approved until alignment with the PRD and product
  owner.

All other behavioral PRD-aligned requirements have planned test cases (`[DEV]`,
`[QE]` or both); this document does not claim the proposed ones have been
implemented and does not claim any case has been run.

### Interface Change Coverage Gaps

- **IC-4** is documentation-only. It has no behavioral test case; pre-commit
  validation and human/design review verify the files and wording.
  Owner: the documentation reviewer of the owning `[DEV]` story.

All behavioral interface changes map to planned test cases.

### Deployed-tier (`[QE]`) gaps

Each item is intentionally not covered by a `[QE]` case. A follow-up ticket
would record ownership but would not count as coverage.

- **FR-3 (a Windows VM accepts or rejects the typed Secret, TC-FR3-01 to
  TC-FR3-05):** required Kind `it/` integration boundary (design, Integration Tests; `[DEV]`-owned) uncovered until OSAC-8472 un-skips;
  no deployed evidence for Windows VM acceptance. The deployed `it/` spec, the
  `XIt` "admits canonical Windows references and isolates rejected references"
  in `fulfillment-service/it/it_windows_user_data_secret_test.go`, is skipped
  until the OpenBao JWT login race is fixed, and no deployed case is planned
  here. TC-NFR2-03 covers only rejection isolation of foreign references (on a
  Windows-family image); it is not a substitute for the positive path or for the skipped
  spec's other rows. Unresolved. Owner: the fulfillment-service `[DEV]` owner.
  Tracking: [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472) (the
  skip only).
- **FR-8 (Hub backend rejection, TC-FR8-01):** no deployed case. The behavior
  is reachable only through the private API, not by a tenant, and the DEV
  case already runs the real server and PostgreSQL in process. No deployed-only
  risk was identified. Owner: the fulfillment-service `[DEV]` owner.
- **Inline invalid UTF-8 (IC-1, TC-FR2-04 last row):** `UserDataSource.inline`
  is a protobuf `string`, so invalid UTF-8 is rejected by serialization or
  decoding before the XML validator. The deployed client tooling (`grpcurl`,
  CLI) cannot place invalid UTF-8 in a string, and a client-side rejection says
  nothing about the server. The case stays with DEV (protobuf boundary); the
  deployed byte-valued path is covered by TC-FR2-07. Owner: the
  fulfillment-service `[DEV]` owner.
- **Kind `it/` non-UTF-8 rejection (IC-1, TC-FR2-04 Secret API row):** the
  design (Integration Tests) requires the Kind `it/` suite to reject non-UTF-8
  input, but the active Kind spec sends only UTF-8 text, including the
  UTF-8-text-declaring-UTF-16 row; it has no raw invalid-byte row. Raw bytes
  are covered in process (TC-FR2-04) and by the deployed `[QE]` case
  TC-FR2-07, which does not replace the Kind `it/` row. Separate from the FR-3
  gap. Unresolved. Owner: the fulfillment-service `[DEV]` owner: add a Kind
  `it/` raw-byte row, or align the design with the UTF-8-only spec.
- **BareMetalInstance (FR-4):** the rejection of `WINDOWS_USER_DATA` for a
  BareMetalInstance is covered only by the active Kind `it/` spec "keeps
  BareMetalInstance user data restricted to generic USER_DATA" in
  `fulfillment-service/it/it_windows_user_data_secret_test.go` (skipped when
  BMaaS is disabled); no in-process BareMetalInstance spec asserts it, and the
  in-process row is proposed (see TC-FR4-01). A deployed case would need a bare-metal catalog item, instance type
  and inventory for a check that ends at admission. Linux `USER_DATA` behavior
  is exercised in the deployed stack by the existing
  `tests/e2e/vmaas/sanity/test_compute_instance_user_data.py`; this feature
  adds no case to it. Owner: the fulfillment-service `[DEV]` owner.
- **Cut `[QE]` rows:** the former TC-FR1-04 (public API round trip and generic
  `USER_DATA` control), the missing-key, truncated-document and
  duplicate-attribute rows of TC-FR2-05, the UTF-8-declaring-UTF-16 row of
  TC-FR2-07, and the DOCTYPE-only and CLI-malformed rows of TC-NFR1-03. The
  active Kind `it/` specs in `fulfillment-service/it/it_windows_user_data_secret_test.go`
  cover only: the CLI round trip (64 KiB with UTF-8 BOM, public Get, describe,
  delete), the CLI malformed-XML case, and a 4-entry creation table (missing
  `userdata` key, 65,537 bytes, UTF-16 declaration, bare `<!DOCTYPE unattend>`).
  Of the cut rows, the missing-key, UTF-16-declaration, DOCTYPE-only and
  CLI-malformed rows (and truncated-document, via the CLI malformed case) match
  an active spec. The public-API round trip and the generic `USER_DATA`
  control are not in any active spec (the generic control exists only in the
  skipped `XIt` spec), and no duplicate-attribute entry exists in `it/`; those
  rows are covered by `[DEV]` in-process tests only. No deployed-only risk
  beyond TC-FR1-03 and the remaining rows was named for the cut rows. Generic
  `USER_DATA` regression stays with the DEV tests and the existing deployed Linux
  sanity suite. Owner: the `[QE]` suite author.
- **UI:** one browser case, TC-UI1-01, covers the Create Secret half of
  [OSAC-8741](https://redhat.atlassian.net/browse/OSAC-8741) (create by
  keyboard-typed entry, details, reveal, list label, delete). Not covered: the Create VM
  user-data dropdown filtering by OS family and clearing of an incompatible
  selection (OSAC-8741 acceptance criterion 1), which only osac PR
  [#2974](https://github.com/osac-project/osac/pull/2974)'s unit tests exercise;
  paste and file upload as input methods; client-side validation messages;
  Secret Edit;
  and the Create-time XML rejection messages. The UI E2E tier is manual and not
  run in CI ([OSAC-4847](https://redhat.atlassian.net/browse/OSAC-4847)), so
  TC-UI1-01 is evidence only when a run log is attached. Unresolved. Owner: the
  UI owner. Tracking: OSAC-9680 owns TC-UI1-01; OSAC-8741 (closed) delivered the
  console work; known console bugs OSAC-9601 and OSAC-9622.

## Planning Evidence Matrix

Owners: `[DEV]` rows are Unit or component-integration work; `[QE]` rows are
deployed E2E. Existing paths below were checked against `origin/main`
(`f1bf9567e`) of the osac repository; paths marked proposed do not exist yet.
Each test case has exactly one canonical tier row (its ID is under
"canonical"); other specs that touch the same behavior are listed as
"supplemental" and are not counted. Supplemental static validation is not a
test tier and carries no test case.

| Behavior / owner | Requirement / IC / test cases | Tier and proved boundary | Suite / location | Command, working directory, prerequisites | Real, simulated, and omitted dependencies | Execution status | Gap or follow-up |
|---|---|---|---|---|---|---|---|
| Supplemental static validation: shared enum contract (`proto`) [DEV] | FR-1 / IC-1 / no test case (build check only) | Supplemental static generation and lint, not a test tier; private source produces public and Go API values | `proto/private/osac/private/v1/secret_type.proto` and generated outputs | `make generate && make lint` from `proto/`; CleanAPI/Buf toolchain installed | Real generators; no runtime service or persistence | Implemented in OSAC-7712; not re-run for this plan | None |
| Secret create validation (`fulfillment-service`) [DEV] | FR-2, NFR-1 / IC-1 / canonical: TC-FR2-01, TC-FR2-02, TC-FR2-03, TC-FR2-04 (Secret API and helper rows), TC-NFR1-01, TC-NFR1-02. Supplemental: the Kind `it/` rows in the public workflow row | Component integration (server/database); request validation occurs before Vault/database commit | `internal/servers/secret_validation_test.go`, `private_secrets_server_test.go`, `user_data_validation_test.go`, `secrets_validation_integration_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; a container runtime (`podman`, else `docker`) to start the PostgreSQL test container (`internal/database/database_container.go`, used by `servers_suite_test.go`) | In-process real server validation and real PostgreSQL where suite fixtures apply; Vault double `vault.NewMockSecretStore` (`private_secrets_server_test.go`) and a local `httptest.NewServer` recording requests (`user_data_validation_test.go`); no deployed API | Implemented; not re-run for this plan | Inline invalid-UTF-8 row stays DEV (see Gaps) |
| Secret create/lifecycle/backend (`fulfillment-service`) [DEV] | FR-1, FR-7, FR-8 / IC-1 / canonical: TC-FR1-01 (public type mapping, data omission, Get/List type), TC-FR7-01, TC-FR8-01 | Unit for TC-FR1-01 (public server over a mocked private server); Component integration (server/database) for TC-FR7-01 and TC-FR8-01; public adapter type mapping and redaction, update-mask and private Hub admission boundary | `internal/servers/secrets_server_test.go` (TC-FR1-01: L235-283, L285-319, L350-389), `private_secrets_server_test.go` (TC-FR7-01, TC-FR8-01) | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; a container runtime (`podman`, else `docker`) to start the PostgreSQL test container (`internal/database/database_container.go`, used by `servers_suite_test.go`) | In-process servers; TC-FR1-01 runs the public server over `mockPrivateSecretsServer` (no real store, so the persisted round trip is supplemental via the Kind `it/` CLI spec); the private specs use real test PostgreSQL with doubles `vault.NewMockSecretStore`, `NewMockHubSecretFetcher` and `auth.NewMockTenancyLogic` | Implemented; not re-run for this plan | FR-8 has no deployed case (see Gaps) |
| Compute/BMI reference compatibility (`fulfillment-service`) [DEV] | FR-3, NFR-2, FR-4 / IC-2 / canonical: TC-FR3-01 to TC-FR3-05, TC-NFR2-01, TC-NFR2-02, TC-FR4-01. Supplemental: the inline-API rows of TC-FR2-04 (`private_compute_instances_server_test.go` L5645-5725) and the BareMetalInstance catalog-item policy spec (`private_baremetal_instance_catalog_items_server_test.go` L544) | Component integration (server/database); create/update exact type and access, mask selection, unchanged-reference checks, immutability, canonicalization, and no-persistence boundary | `internal/servers/user_data_secret_validation_test.go`, `private_compute_instances_server_test.go`, `private_baremetal_instances_server_test.go`; proposed additions: a `WINDOWS_USER_DATA` entry in `user_data_secret_validation_test.go` and a BareMetalInstance create row in `private_baremetal_instances_server_test.go` (TC-FR4-01), a Windows Secret-backed response/log sentinel assertion (TC-NFR2-02), and Create rows for shared-tenant and other-tenant references (TC-NFR2-01) | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; a container runtime (`podman`, else `docker`) to start the PostgreSQL test container (`internal/database/database_container.go`, used by `servers_suite_test.go`) | In-process private servers and real test PostgreSQL; doubles are the suite-level gomock `auth.NewMockTenancyLogic` (total visibility) and `auth.NewMockAttributionLogic` (`servers_suite_test.go`), a restricted-visibility `auth.NewMockTenancyLogic` (`user_data_secret_validation_test.go`) and `vault.NewMockSecretStore` (`private_baremetal_instances_server_test.go`); `private_compute_instances_server_test.go` adds no other double and creates its Secrets through the real `secretsDao`; no operator/AAP/provider | Implemented except the proposed rows named in the index Status column (TC-NFR2-01 two Create rows, TC-NFR2-02, TC-FR4-01 two rows); not re-run for this plan | The proposed rows are DEV follow-ups |
| Public Update adapter (`fulfillment-service`) [DEV] | FR-3, NFR-2 / IC-2 / supplemental to TC-FR3-03 (exact-source success) and TC-FR3-04 (source clear); no canonical case | Component integration (server/database); public adapter forwards typed refs and preserves immutable-source rejection | `internal/servers/compute_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/`; a container runtime (`podman`, else `docker`) to start the PostgreSQL test container (`internal/database/database_container.go`, used by `servers_suite_test.go`) | In-process public/private adapters and real PostgreSQL; suite-level `auth.NewMockTenancyLogic`/`auth.NewMockAttributionLogic` plus local foreign- and project-visibility `auth.NewMockTenancyLogic` instances; no other double; no deployed service or provider | Implemented; not re-run for this plan | None |
| CLI token/help (`fulfillment-service`) [DEV] | FR-1 / IC-3 / supplemental parser check (`parseSecretType` entry `windows-user-data`), not a case | Unit; Cobra flag registration and the `--type`/`--from-file` parsers | `internal/cmd/cli/create/secret/create_secret_cmd_test.go` | `go test ./internal/cmd/cli/create/secret` from `fulfillment-service/` | Real parser functions and temp files on the filesystem; no gRPC client, double or fake (no request is built or sent) | Implemented; not re-run for this plan | None |
| Public Secret/VM workflow on Kind (`fulfillment-service`) [DEV] | FR-1, FR-2, FR-4 / IC-1, IC-3 / canonical: TC-FR1-02 (CLI create plus public Get). Supplemental, not counted: TC-FR2-01 (truncated-document and missing-key entries), TC-FR2-03 (64 KiB CLI round trip; 65,537-byte reject), TC-FR2-04 (UTF-8 BOM through the CLI; UTF-16 declaration), TC-NFR1-01 (bare `<!DOCTYPE unattend>`), TC-FR4-01 (BareMetalInstance spec, skipped when BMaaS is disabled; the only spec for the BareMetalInstance `WINDOWS_USER_DATA` rejection). The Windows ComputeInstance admission cases (TC-FR3-01, TC-FR3-02 Create rows, TC-NFR2-01 Create rows, TC-NFR2-02) have no active spec here: the `XIt` is skipped under OSAC-8472 | Component integration (Kind); deployed public/private APIs, auth, storage, reference validation, and CLI | `fulfillment-service/it/it_windows_user_data_secret_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` from repository root; compatible Kind cluster and installer prerequisites | Deployed Fulfillment, Keycloak/auth, PostgreSQL, and Vault in Kind; fixture DiskImages; operator, AAP, KubeVirt and provider omitted | Two CLI specs, the 4-entry Secret creation table and the BareMetalInstance spec are active; the ComputeInstance admission spec is skipped (`XIt`) | FR-3 deployed positive path uncovered until [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472) un-skips; no deployed evidence for Windows VM acceptance |
| Secret CLI round trip in the installed stack [QE] | FR-1 / IC-3 / canonical: TC-FR1-03 | E2E; release-matched CLI, gateway, tenant JWT, Fulfillment, PostgreSQL and Vault of a full deployment | Implemented at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` (relocation to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in osac-project/osac#3465) | Run: `uv run pytest -n 0 tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` from the osac repository root (after the relocation coordinated in osac-project/osac#3465); deployed full OSAC (CI-replica SNO), CLI built from the cluster's ref | Real gateway, Keycloak identities, Fulfillment public API, PostgreSQL, Vault, `osac` CLI; operator/AAP/providers not exercised | Implemented; Not run for this plan | Runs under the `regression` marker in scheduled and manual full-tier runs only (see preconditions) |
| Secret creation rejection in the installed stack [QE] | FR-2, NFR-1 / IC-1 / canonical: TC-FR2-05, TC-FR2-06, TC-FR2-07, TC-NFR1-03 | E2E; rejected input through the deployed gateway leaves no Secret and no content in API output | Implemented at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` (relocation to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in osac-project/osac#3465) plus a proposed XML fixture builder | Run: same command as above | Real as above; parser corpus, Vault write count, parse order and server-side file/network access not asserted (DEV in-process) | Implemented; Not run for this plan | Inline invalid UTF-8 stays DEV (see Gaps) |
| Secret update and delete in the installed stack [QE] | FR-7 / IC-1 / canonical: TC-FR7-02 | E2E; deployed `Secrets/Update`/`Delete` | Implemented at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` (relocation to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in osac-project/osac#3465) | Run: same command as above | Real as above | Implemented; Not run for this plan | None |
| Tenant/project isolation of Windows Secret references [QE] | NFR-2 / IC-2 / canonical: TC-NFR2-03 (rejection isolation only; not a substitute for the FR-3 positive path) | E2E; real two-tenant public `ComputeInstances/Create` rejects a foreign reference at lookup | Implemented at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` (relocation to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in osac-project/osac#3465); reuses `jwt_grpc_tenant1`, `jwt_grpc_tenant1_admin`, `jwt_grpc_tenant2_admin`, `private_grpc`, `ssh_key_registry/helpers.py` (`_create_owned_secret` extended with a project argument) | Run: same command as above; project 2 needs a membership for `tenant1-user`; a shared-tenant Secret needs private API access | Real tenants, gateway and Fulfillment; a WINDOWS-family `windows_disk_image` (suite-local, mirroring `default_disk_image`) so an OS-type mismatch cannot mask the reference rejection; rejected requests never reach the operator | Implemented; Not run for this plan | The skipped DEV `XIt`, [OSAC-8472](https://redhat.atlassian.net/browse/OSAC-8472), leaves FR-3 acceptance without deployed evidence |
| Secret lifecycle through the console [QE] | UI-1 (trace label, OSAC-8741) / IC-1 console surface / canonical: TC-UI1-01 | E2E (deployed browser); real browser, osac-ui SPA and Go proxy, Keycloak OIDC login, gateway, Fulfillment public API, PostgreSQL and Vault | Proposed at `osac-ui/apps/e2e-tests/src/secrets/windows_user_data.lifecycle.spec.ts` with page helpers in `osac-ui/libs/test-utils/src/secrets.page.ts` and locators in `osac-ui/libs/locators/secrets.ts` | From `osac-ui/`: `pnpm --filter @osac/playwright exec playwright test --project=secret` in the `mcr.microsoft.com/playwright` container matching the pinned Playwright version, with `OSAC_UI_BASE_URL`, `OSAC_TENANT_ADMIN_USERNAME` and `OSAC_TENANT_ADMIN_PASSWORD` set; a deployed full OSAC with osac-ui and a tenant identity holding the tenant-admin RoleBinding | Real browser, SPA, Go proxy, Keycloak, gateway, Fulfillment, PostgreSQL, Vault; operator, AAP, providers, VMs and Windows images not exercised; no request is faked | Proposed; the prototype of the suite passed 10 consecutive runs in the container against a lab single-node cluster (median 37 s wall clock per run), not merged | Manual tier, not run in CI (OSAC-4847); Create VM filtering is not covered (see Gaps) |
| Linux user-data regression in the deployed stack (existing) | FR-4 / IC-2 / supplemental existing coverage outside the case matrix (no TC ID, no `[QE]` owner, not counted in the totals) | E2E; existing deployed Linux `USER_DATA` Secret to ComputeInstance journey | `tests/e2e/vmaas/sanity/test_compute_instance_user_data.py` | `uv run pytest -n 0 tests/e2e/vmaas/sanity/test_compute_instance_user_data.py` from the repository root; deployed VMaaS prerequisites | Real Fulfillment, operator, AAP, KubeVirt and guest per `docs/testing/e2e.md` | Existing suite; supplemental, not a planned case; not run for this plan | None |
| User/API documentation (`docs`, `proto`) | FR-5 / IC-4 / gap only | Documentation/static review | `docs/guides/secrets-guide.md`, `docs/guides/developer/computeinstance-guide.md`, proto comments | Applicable pre-commit checks from repository root; human review required | No runtime boundary; not claimed as behavioral coverage | Not applicable | Documentation review only |

Test doubles do not establish the real dependency's behavior: the `[DEV]`
rows above prove validation logic against doubles for Vault, tenancy, the Hub
fetcher and HTTP, while the real Vault, tenancy and gateway behavior is exercised
only by the Kind `it/` specs and the `[QE]` rows.

Update cases extend the existing private-server suite; use the existing
public adapter for a focused successful typed-reference update and a rejected
source clear. Reuse existing shared-resolver key/size cases and inline-update
fixtures rather than duplicating the XML corpus or every mask/type/access
combination.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 80 |
| `[DEV]` | 67 |
| `[QE]` | 13 |
| Critical | 44 |
| High | 36 |
| Medium | 0 |
| Low | 0 |
| Planned automation | 80 |
| Implemented (spec on `origin/main`) | 74 |
| Proposed (no spec yet) | 6 |
| Planned automation executed for this plan | 0 |
| Manual | 0 |
| PRD-aligned requirements with test cases | 6 / 7 (FR-5 documentation-only gap) |
| Design-owner extensions with test cases (FR-7, FR-8; not PRD-approved, pending alignment) | 2 / 2 |
| Console trace label with test cases (UI-1; from OSAC-8741, not a PRD or design requirement) | 1 / 1 |
| Interface changes with test cases | 3 / 4 |
| Required Kind `it/` integration boundary uncovered | FR-3 positive path (until OSAC-8472 un-skips) |

---

## Provenance

Authored: revise @ design 0.15.0 - 760cf64, workspace ibengal/OSAC-7713 @ 7454d812c (157 behind origin/main, dirty)
Phases: revise, revise

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"7454d812c (dirty)","source_repo_branch":"ibengal/OSAC-7713","commits_behind_main":157,"commits_ahead_main":2,"main_ref":"main","phases":["revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":true} -->
