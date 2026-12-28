---
title: windows-user-data-secret-type
authors:
  - ibengal@redhat.com
creation-date: 2026-11-10
last-updated: 2026-12-27
tracking-link: https://redhat.atlassian.net/browse/OSAC-6781
prd:
  - prd.md
see-also:
  - /enhancements/OSAC-4705-windows-vm-unattend-xml
replaces:
  - N/A
superseded-by:
  - N/A
---

# Dedicated Secret Type for Windows User Data

## Summary

This design adds a `WINDOWS_USER_DATA` Secret type, validates its
`userdata` value as safe, well-formed UTF-8 XML at creation, and requires it for
Windows ComputeInstance Secret references. The CLI exposes the type while the
existing VM delivery path continues to pass the same bytes to
`Unattend.xml`. See [PRD](prd.md) for detailed requirements.

## Motivation

The Secret API currently classifies both Linux cloud-init and Windows answer
files as `USER_DATA`. Consequently, callers cannot distinguish their intended
use, and a Windows VM detects malformed XML only after the Secret has already
been created.

The existing fulfillment-service already has the required XML parser, Secret
reference access checks, Vault retrieval, and Windows delivery path. Extending
those boundaries avoids a second storage or provisioning mechanism and keeps
the type distinction at the API boundary where it can be enforced.

The target milestone is OSAC 0.5. The PRD is the canonical behavioral contract
for the dedicated Secret type.

### Goals

- Extend the existing Secret enum without changing the Secret or
  ComputeInstance object shapes.
- Validate Windows XML as UTF-8 before Secret data is stored and keep
  validation errors free of submitted content.
- Enforce `WINDOWS_USER_DATA` for Windows ComputeInstances while retaining
  `USER_DATA` for Linux ComputeInstances and BareMetalInstances.
- Reuse the existing `userdata` storage key and Windows `Unattend.xml`
  delivery path.
- Keep the API, CLI, and user documentation synchronized in one delivery.

### Non-Goals

- Migrate or retag existing `USER_DATA` Secrets.
- Validate Microsoft Unattend schemas, settings, passes, components, editions,
  credentials, product keys, or guest-customization success.
- Generate or edit Windows answer files.
- Change the operator CRD, AAP variables, KubeVirt Secret copy, or first-boot
  workflow.

## Proposal

Add `SECRET_TYPE_WINDOWS_USER_DATA` to `secret_type.proto`. It uses the
existing `data["userdata"]` contract, but
Secret creation additionally requires safe, well-formed UTF-8 XML. Its data and type
are immutable. `SECRET_BACKEND_HUB` is rejected for this type before
persistence because Hub Secrets have no creation-time data to validate.
[User] [Codebase: proto/private/osac/private/v1/secret_type.proto]

For ComputeInstances, fulfillment-service resolves the selected DiskImage
before validating a referenced user-data Secret. A Windows image requires
`WINDOWS_USER_DATA`; a Linux or unspecified image requires `USER_DATA`.
BareMetalInstance continues to require `USER_DATA`. Create and updates that
select the user-data source enforce the same OS-specific type requirement.
The update selection rules are defined below. [User]

For traceability, this document assigns stable aliases to the requirements in
the PRD and to feature-owner decisions. All but FR-7 and FR-8 label PRD clauses
(FR-2's UTF-8, BOM and 64 KiB detail refines the PRD's "well-formed XML").
FR-7 (immutable data) and FR-8 (Hub-backed rejection) are design-owner
decisions that the PRD does not state; they are pending alignment with the PRD
and the product owner and are not approved by this document. The identifiers
have no FR-6; the numbering skips from FR-5 to FR-7.

| ID | Requirement |
|---|---|
| FR-1 | Expose the dedicated type through the public API and CLI. |
| FR-2 | Require a nonempty, well-formed UTF-8 XML 1.0 document at Secret creation. An encoding declaration, if present, must identify UTF-8. UTF-8 BOMs are accepted and preserved; no transcoding occurs. Acceptance is format-only and does not imply a usable Windows answer file. |
| NFR-1 | Reject DTD/directive input, perform no external resource resolution, and return content-free validation errors. |
| FR-3 | Windows VM references require the dedicated type while retaining image-OS compatibility checks. |
| NFR-2 | Preserve project and tenant access boundaries and never expose resolved Secret data in VM responses or diagnostics. |
| FR-4 | Preserve Linux `USER_DATA` and BareMetalInstance behavior. |
| FR-5 | Document creation, use, restrictions, and validation limits. |
| FR-7 | Make data for the new type immutable. [User] |
| FR-8 | Reject the new type for Hub-backed Secrets. [User] |

### Workflow Description

```mermaid
sequenceDiagram
    actor Tenant as Tenant Admin or Tenant User
    participant Client as osac CLI or API client
    participant API as Fulfillment Secrets API
    participant Vault as Vault Secret store
    participant VM as Fulfillment ComputeInstances API
    participant AAP as Existing operator/AAP path

    Tenant->>Client: Select Windows user data and provide UTF-8 userdata XML
    Client->>API: Secrets/Create(WINDOWS_USER_DATA, userdata)
    API->>API: Validate nonempty UTF-8 XML and reject directives
    API->>Vault: Store unchanged bytes
    API-->>Tenant: Secret metadata
    Tenant->>VM: Create Windows VM with Secret reference
    VM->>VM: Resolve image, access, exact type, key, and size
    VM-->>Tenant: ComputeInstance with canonical Secret reference only
    VM->>AAP: Existing userdata payload
    AAP->>AAP: Copy bytes to Unattend.xml
```

The diagram shows that XML validation occurs before storage. VM admission
relies on the immutable type and data established at Secret creation while
enforcing access, OS/type compatibility, the required key, and size.
Fulfillment returns only the canonical Secret reference on the VM; the
operator and AAP contracts do not gain a new field or learn the Secret type.

Starting state: the tenant has a project, permission to create Secrets and
ComputeInstances in that project, and a Windows DiskImage.

1. The Tenant Admin or Tenant User creates a Secret through gRPC/REST or the
   `osac` CLI, selecting Windows user data and supplying a nonempty `userdata`
   value.
2. `Secrets/Create` rejects missing or empty data, `userdata` larger than
   64 KiB, malformed XML (including duplicate attributes), XML with more than
   one root, non-whitespace text outside the root, and any XML directive.
   Errors identify the violated rule but never echo bytes from the value.
3. The service stores the exact bytes in Vault and persists the Secret metadata
   through the existing transaction path.
4. `ComputeInstances/Create` resolves the DiskImage, then resolves the Secret
   within the VM's tenant and project. It requires the exact OS-specific type,
   the `userdata` key and the existing 64 KiB limit.
5. The existing provisioning path sends the bytes to AAP, which copies them to
   `Unattend.xml`. No downstream contract changes.

### API Extensions

The existing `Secrets` and `ComputeInstances` services change behavior; no new
RPC, message, field, CRD, webhook, or finalizer is introduced.

```protobuf
enum SecretType {
  // Existing values 0-7 remain unchanged.
  // Windows first-boot user data. Requires nonempty, well-formed UTF-8 XML
  // in data["userdata"]. An encoding declaration, if present, must identify
  // UTF-8. DTD declarations are not allowed.
  SECRET_TYPE_WINDOWS_USER_DATA = 8;
}
```

The private proto remains the source of truth. CleanAPI regenerates the public
proto and Buf regenerates the shared Go bindings. Generated files are not
edited manually. [Codebase: proto/AGENTS.md]

#### Interface Changes

##### IC-1: Secret API type and lifecycle

**Requirements:** FR-1, FR-2, NFR-1, FR-7, FR-8

`Secrets/Create` accepts enum value `WINDOWS_USER_DATA` only when
`data["userdata"]` is nonempty, at most 64 KiB, valid UTF-8, and well-formed
according to XML 1.0 for the supported UTF-8 profile. Namespace declaration
and prefix-binding constraints are not validated.
An XML declaration may omit `encoding`; if present, its value must identify
UTF-8, compared case-insensitively. A UTF-8 BOM is accepted. Other encodings
and invalid UTF-8 byte sequences are rejected without transcoding. Accepted
bytes, including a UTF-8 BOM, are stored unchanged. `Secret.data` values are
protobuf bytes, so raw invalid UTF-8 and UTF-16 bytes reach server validation.
Inline Windows user data is a protobuf `string`; invalid UTF-8 is rejected by
protobuf serialization or decoding before the XML validator. UTF-8 text that
declares `UTF-16` is transport-valid and reaches the validator on both API
paths. Generic Linux `USER_DATA` remains unaffected. The server also rejects
`WINDOWS_USER_DATA` with the private `HUB` backend using
`InvalidArgument` before database or Vault writes. `Secrets/Update` rejects
updates to `data` for the type using `InvalidArgument`, matching `USER_DATA`
immutability.

##### IC-2: ComputeInstance user-data compatibility

**Requirements:** NFR-1, FR-3, NFR-2, FR-4

`ComputeInstances/Create` and updates that select `spec.user_data_source`
require `WINDOWS_USER_DATA` for a Windows image and `USER_DATA` for Linux or
unspecified images. Selection includes parent/child mask paths and an omitted
mask (full replacement); an explicit empty mask selects no fields. A mismatch returns
`InvalidArgument` naming the reference field and expected type without Secret
content. Same-project, tenant-local, non-shared lookup and canonical reference
behavior remain unchanged. BareMetalInstance remains `USER_DATA`-only.

##### IC-3: CLI Secret type

**Requirements:** FR-1, FR-2

`osac create secret` accepts `--type=windows-user-data`. Help includes the
required-key example:

```shell
osac create secret --name windows-answer \
  --type=windows-user-data \
  --from-file=userdata=Unattend.xml
```

The server remains authoritative for XML validation; CLI errors wrap and
preserve the gRPC status without printing the file content.

##### IC-4: User documentation and API comments

**Requirements:** FR-2, NFR-1, FR-3, NFR-2, FR-4, FR-5

The Secret and ComputeInstance guides document the CLI/API workflows,
`userdata` key, the 64 KiB creation limit, UTF-8-only XML and security checks, project and
OS restrictions, update validation, and the fact that well-formed XML is not
Microsoft schema validation.
The public proto comment records the required key and format contract.

### Implementation Details/Notes/Constraints

#### Secret validation and storage

`validateSecretData` adds a `WINDOWS_USER_DATA` branch using the existing
`userdata` key. After the nonempty check, it rejects values larger than
65,536 bytes before calling `isPureXMLNoDTD`. It uses the same maximum as the
existing user-data Secret reference check. This creation check applies only to
the new type; generic `USER_DATA` creation is unchanged. [User]

The validator enforces XML 1.0 well-formedness for UTF-8 input, including
syntax constraints that Go's `encoding/xml.Decoder` does not enforce by itself.
It does not claim conformance to Namespaces in XML 1.0: it does not require
prefixes to be bound, validate namespace declarations, or reject distinct
attribute names solely because they expand to the same name. Such input is
accepted when it is otherwise well-formed according to XML 1.0. This is
document-syntax validation only; it does not validate Microsoft Unattend
schemas, elements, attributes, settings, or other Windows-specific semantics.
DTDs and other directives are rejected as additional security restrictions
even when the document would otherwise be well-formed.

XML validation returns a structured internal reason rather than requiring
callers to match error strings: `malformed_syntax`, `invalid_utf8`,
`unsupported_encoding`, `duplicate_attribute`, `no_root`, `multiple_roots`,
`text_outside_root`, or `directive_prohibited`; the surrounding Secret
validation adds `missing_or_empty` and `size_exceeded`. The public mapper
groups these into fixed messages for missing/empty value, the 64 KiB size
limit, unsupported encoding, malformed document, or prohibited directive.
For each `xml.StartElement`, the validator rejects a repeated lexical XML
attribute name as written, as required by XML 1.0, and maps
`duplicate_attribute` to the fixed malformed-document public error. It does
not compare namespace-expanded attribute names. Supplementary XML 1.0 checks
include requiring whitespace between attributes and requiring a
processing-instruction target to follow XML Name syntax. Valid processing
instructions and a valid XML declaration remain accepted.

The shared Windows XML validator accepts UTF-8 bytes only. An XML declaration
may omit its `encoding` pseudo-attribute; when present, the value must identify
`UTF-8`, compared case-insensitively. A UTF-8 BOM is accepted and preserved.
The helper reports a payload-free reason such as `invalid_utf8` or
`unsupported_encoding`; it does not transcode or normalize accepted data.
Secret Create maps these validation failures to a fixed, content-free
`InvalidArgument` before persistence. Since inline Windows user data is a
protobuf `string`, invalid UTF-8 bytes fail during protobuf serialization or
decoding and do not reach this helper. The API contract does not prescribe the
validator's error text or a particular status for that transport failure. A
transport-valid UTF-8 string declaring `UTF-16` does reach the helper and is
rejected with the fixed unsupported-encoding `InvalidArgument`, both for
Secret Create and inline Windows validation. Generic Linux `USER_DATA`
creation is unchanged.
[User]

Structured diagnostics may include only the safe reason code and resource
context, never the raw decoder error or XML input. Go's streaming
`encoding/xml.Decoder` performs no network or file lookup and the existing
validator rejects every `xml.Directive`, multiple roots, text outside the root,
and documents without a root. [User] [Codebase:
fulfillment-service/internal/servers/user_data_validation.go]

`validateSecretCreate` checks the prohibited
`WINDOWS_USER_DATA`/`SECRET_BACKEND_HUB` combination before
`validateHubSecretCreate`. This ordering produces one deterministic
`InvalidArgument` and prevents the Hub path from bypassing typed-data
validation. No behavior changes for `USER_DATA` Hub Secrets. [User]

`validateSecretUpdate` treats `WINDOWS_USER_DATA` like `USER_DATA` and rejects
every selected `data` update. The enum value is already covered by the existing
immutable `type` rule. Since validation runs before Vault storage and data is
immutable afterward, malformed content cannot enter through an update.

#### ComputeInstance validation order

`prepareCreate` moves Secret-reference validation to immediately after
`validateDiskImage`. The resolved DiskImage determines the expected type passed
to the shared Secret resolver. The resolver retains current reference lookup,
shared-tenant rejection, Vault fetch, `userdata` check, 64 KiB bound, and
canonicalization. BareMetalInstance passes `USER_DATA` explicitly so adding the
enum cannot broaden its accepted input. [Codebase:
fulfillment-service/internal/servers/user_data_secret_validation.go]

`validateWindowsUserData` continues parsing inline Windows user data at
ComputeInstance admission because inline data has no Secret-creation
validation boundary. It uses the same XML 1.0 UTF-8 profile as Secret
creation. Updates that select `spec.user_data_source` under the rules below
apply the same inline XML validation rules, including rejection of empty
inline XML. A referenced `WINDOWS_USER_DATA` value is not parsed again:
its content was validated before storage, and both its type and data are
immutable through the API. For Linux and unspecified images, inline data and
`USER_DATA` behavior are unchanged.

`spec.disk_image` remains immutable after instance creation. An update that
selects and changes the image reference returns `InvalidArgument`, even when
`spec.user_data_source` is not selected. If the update mask does not select
the image, a different image reference in the request body is ignored and the
stored image remains unchanged. Omitting the user-data source from the mask
therefore cannot bypass the OS-specific Secret type rule by switching images.
[Codebase: fulfillment-service/internal/servers/private_compute_instances_server.go,
`validateComputeTemplateImmutability`]

User-data update validation uses the effective candidate after applying the
update mask to the stored ComputeInstance. The source is selected when the
mask contains `spec.user_data_source`, a child path such as
`spec.user_data_source.secret`, or the parent `spec`. An omitted mask means
full-object replacement and also selects the source. An explicit, non-nil
mask with no paths selects no fields and makes no changes. A mask that does
not select the source leaves it untouched, even if the request body supplies
a different source; it triggers no user-data lookup, canonicalization, or XML
validation. [User] [Codebase:
fulfillment-service/internal/servers/generic_server.go]

Do not gate validation on a nonempty request value. A selected but omitted
source clears the candidate value and must still undergo immutability checks.
Once a Secret reference is set, replacing it, removing it, or switching to
inline data returns `InvalidArgument` without changing the stored object;
reject these changes before resolving a proposed replacement. An unchanged
Secret reference receives the same DiskImage-specific type, tenant/project
access, non-shared-reference, key, and size checks as creation. Inline content
may change or switch to a Secret, with the corresponding XML or full
Secret-reference validation. Resolve the image through the existing
update-safe lookup so an image becoming obsolete does not block inline edits.
[User]

#### Persistence and downstream delivery

No database schema change is required. The existing Secret record stores the enum
value and backend metadata, while Vault stores the same `userdata` bytes. No
new table, index, retention rule, CRD field, operator branch, AAP parameter, or
Kubernetes Secret key is introduced.

#### Scalability and performance

Secret XML is parsed once at Secret creation, after a 64 KiB size check bounds
that parser's work. Inline Windows user data remains parsed at ComputeInstance
admission under its existing behavior. There are no additional database queries
beyond reordering the existing DiskImage and Secret lookups, no new background
work, and no data-retention change.

### Security Considerations

The parser uses only Go's standard streaming XML decoder; it does not resolve
external entities, network URLs, or local files. Rejecting directives prevents
DTD/entity declarations from entering this Secret type. Validation messages
and structured logs contain the Secret reference and rule category but never
the XML bytes, parser token text, credentials, or product keys.

Authentication and authorization do not change. The public Secret and
ComputeInstance servers retain existing tenant attribution and OPA policy
enforcement. Reference resolution remains same-tenant and same-project and
rejects the shared tenant. VM responses contain only the canonical Secret
reference, not resolved data.

### Failure Handling and Recovery

- Missing, empty, malformed (including duplicate attributes), multi-root,
  out-of-root text, or directive-bearing XML returns `InvalidArgument` before
  Vault or database writes. The caller corrects the file and retries; retries
  are safe because no object was created.
- Secret Create rejects invalid UTF-8 bytes and non-UTF-8 encoding declarations
  with a fixed, content-free `InvalidArgument` before persistence. UTF-8 inline
  text declaring another encoding reaches the XML validator and receives the
  same fixed error. Invalid UTF-8 in the inline protobuf `string` is rejected
  at serialization or decoding before service validation; no particular API
  status or XML-validator message is promised for that transport failure.
  Callers must provide UTF-8; the service does not transcode files.
- A `WINDOWS_USER_DATA` value over 65,536 bytes returns a fixed, content-free
  `InvalidArgument` before XML parsing or persistence. The caller reduces the
  file size and retries.
- `WINDOWS_USER_DATA` with Hub coordinates returns `InvalidArgument` before
  persistence. The caller must use the ordinary Vault-backed path; there is no
  fallback that skips validation.
- A Windows/Linux/BareMetal type mismatch returns `InvalidArgument` before the
  workload object is stored. The caller selects or creates a Secret of the
  required type and retries.
- Secret lookup, Vault fetch, or database failures retain the existing sanitized
  `Internal` behavior and transaction rollback. Retrying the create request is
  safe under the existing name/idempotency behavior.
- Operator, AAP, or guest failures occur after admission and are unchanged by
  this proposal. Existing reconciliation and recovery procedures apply because
  the downstream payload and contracts are unchanged.

### RBAC / Tenancy

No RBAC or tenancy changes are required. This proposal creates no new object
kind or permission and reuses the existing Secret and ComputeInstance policies.
The resolver continues to require the Secret in the ComputeInstance project,
rejects shared-tenant references, and does not expose values through workload
responses.

### Observability and Monitoring

No new observability changes. Existing monitoring mechanisms apply. Expected
validation failures are returned as sanitized `InvalidArgument` responses;
unexpected storage and lookup failures continue through existing structured
logs and request metrics without logging Secret content.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| A client submits `USER_DATA` for a Windows VM. | Reject the request with an exact-type error identifying `WINDOWS_USER_DATA` as the required type. |
| Accepting both types in the shared resolver accidentally enables Windows data for bare metal or Linux. | Pass one explicit expected type from each caller and test the full Linux/Windows/BareMetal matrix. |
| Parser errors expose XML fragments. | Return typed safe reason codes, map them to fixed public categories without string matching, and include sentinel secret text in redaction tests for API errors and captured logs. |
| Reordering VM validation changes which invalid field is reported first. | Move only user-data reference validation, retain all checks before persistence, and assert no rejected request persists a ComputeInstance. |

### Drawbacks

The dedicated enum increases API, CLI, documentation, and compatibility
matrix surface for content that still uses the same storage key and delivery
path. Windows user-data Secrets must use the dedicated `WINDOWS_USER_DATA`
type. That cost is justified because accepting generic `USER_DATA` would
preserve the ambiguity and bypass the creation-time XML contract.

## Alternatives (Not Implemented)

### Keep `USER_DATA` and infer Windows content from the selected image

This avoids a new enum, but a Secret has no image context
at creation, so it cannot enforce XML then or distinguish Linux content in
lists. It is rejected because it does not meet the dedicated-type requirement.

### Accept both `USER_DATA` and `WINDOWS_USER_DATA` for Windows VMs

Accepting both types preserves an unvalidated path indefinitely. It is rejected
because Windows VM Secret references must satisfy the dedicated type contract.
[User]

### Permit Hub-backed Windows user-data Secrets

The service could defer validation until VM creation after fetching Hub data.
This weakens the creation-time guarantee and makes Secret validity dependent on
later Hub availability. It is rejected because Hub creation requires empty
data and therefore contradicts this type's contract. [User]

### Make Windows Secret data mutable and validate every update

This offers rotation in place, but differs from existing `USER_DATA` semantics
and allows a referenced answer file to change after VM admission. It is
rejected in favor of matching current user-data immutability. [User]

### Add a new field or downstream payload for Windows XML

A separate ComputeInstance field, CRD field, or AAP variable would make the
distinction visible downstream, but no downstream component needs it: the
existing path already copies `userdata` to `Unattend.xml`. It is rejected to
avoid redundant contracts.

## Test Plan

The companion [testplan](testplan.md) defines requirement- and
interface-anchored cases. Unit and component-integration coverage belongs to
the owning `[DEV]` work. Seven `[QE]` case groups (12 parameter-expanded
cases) add deployed-environment evidence for the Secret API and CLI and for
tenant isolation of Windows Secret references, through the installed gateway
and `osac` CLI of a full OSAC deployment. They do not exercise operator, AAP or
provider provisioning, which this change does not alter.

### Unit Tests

- Proto generation/lint confirms the enum appears in private, public, and Go
  bindings without changing existing values.
- Fulfillment server tests cover required data, the 64 KiB acceptance boundary
  and over-limit rejection before XML parsing, XML 1.0 syntax validation,
  acceptance of unbound prefixes and distinct names with duplicate expanded
  names, valid and invalid XML classes, raw invalid UTF-8 and UTF-16 BOM bytes
  through the helper and Secret API, invalid inline UTF-8 at the protobuf
  serialization/decoding boundary, and UTF-8 text declaring UTF-16 through
  both API paths, alongside accepted UTF-8 bytes and BOM handling,
  malformed processing-instruction target rejection, acceptance of valid
  processing instructions and XML declarations, directive rejection,
  content-safe errors, Hub rejection, immutability, and the
  Linux/Windows/BareMetal exact-type matrix.
- Existing PostgreSQL-backed server suites cover type/access checks on Create
  and inline-to-Secret updates; exact, parent, child, omitted, and empty masks;
  source-not-selected requests; unchanged typed-reference revalidation;
  immutable-reference replacement/removal; inline edits and empty/invalid
  inline rejection; canonical references; and no-persistence on rejection.
  Reuse the existing public adapter for a focused typed-reference update and
  rejected source clear, without adding a deployed update matrix.
- CLI Ginkgo tests cover `windows-user-data`, help text, and the required-key
  example.

### Integration Tests

- Extend the deployed Fulfillment `it/` suite to create and retrieve a valid
  Windows-type Secret through the public API and CLI; accept UTF-8 XML and a
  64 KiB XML value, and reject non-UTF-8, oversized, and malformed input;
  create a Windows ComputeInstance using the reference; reject `USER_DATA`
  references for Windows images, cross-project references, and shared
  references; and prove rejected creates do not persist.
- The suite runs real public/private Fulfillment APIs, authentication,
  PostgreSQL, and Vault in Kind. DiskImage and VM dependencies use existing
  Fulfillment fixtures; operator, AAP, KubeVirt, and a Windows guest are omitted
  because their input contract is unchanged.

### E2E Tests

- The `[QE]` cases run through a deployed OSAC stack: the release-matched `osac`
  CLI, gateway, tenant identities, Fulfillment, PostgreSQL and Vault. Each names
  a deployed-only risk that the in-process and Kind `it/` tiers cannot show, and
  none repeats an active Kind `it/` spec.
- They check a byte-exact CLI round trip, rejection of zero-length, oversized,
  non-UTF-8 and file-entity directive input with no persisted Secret and no
  content in API output, immutability, and rejection of cross-project, shared
  and other-tenant Windows Secret references against an unknown-ID baseline.
- The suite is implemented and merged in osac at
  `tests/e2e/vmaas/regression/test_windows_user_data_secret.py`; its relocation
  to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py`
  is coordinated in osac-project/osac#3465, and this document uses the relocated
  path. It carries `pytestmark = pytest.mark.regression`. In `e2e-vmaas-full-install.yml`
  the scheduled run on `main` and the manual "VMaaS Full Install · sanity +
  regression" PR variant (`e2e-vmaas-full`) select that marker; the PR default
  and the merge queue select only `sanity`. The workflow's dispatch form offers
  `vmaas/sanity`, `vmaas/serial` and `vmaas` suites plus a marker input, so a
  manual run of this suite must select the full variant or pass the
  `regression` marker explicitly. That selection is configured: the scheduled
  `main` run and the `e2e-vmaas-full` variant execute these regression cases.

FR-3
deployed admission remains `[DEV]`-owned and its Kind `it/` spec is skipped under
OSAC-8472, so no deployed evidence covers Windows VM acceptance. The testplan's
Gaps section records what the deployed tier does not cover.

### Planning Evidence Matrix

| Component / behavior | Requirements / ICs | Tier and boundary | Planned suite or file | Command and working directory | Real / simulated boundary |
|---|---|---|---|---|---|
| Proto enum and generated public/Go contract | FR-1 / IC-1 | Static contract validation | `proto/private/osac/private/v1/secret_type.proto` plus generated outputs | `make generate && make lint` from `proto/` | Real CleanAPI and Buf generators; no service runtime |
| Secret XML, Hub, and immutability rules | FR-2, NFR-1, FR-7, FR-8 / IC-1 | Unit/server integration | `internal/servers/secret_validation_test.go`, `private_secrets_server_test.go`, `user_data_validation_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process servers and real test PostgreSQL where suite fixtures apply; Vault double `vault.NewMockSecretStore`, Hub double `NewMockHubSecretFetcher` and a local `httptest` server for the no-external-access check |
| OS/type/access and update-mask validation | FR-3, NFR-2, FR-4 / IC-2 | Unit/server integration | `internal/servers/user_data_secret_validation_test.go`, `private_compute_instances_server_test.go`, `compute_instances_server_test.go`, `private_baremetal_instances_server_test.go` | `ginkgo run --timeout 10m internal/servers` from `fulfillment-service/` | In-process servers, real test PostgreSQL; doubles are the suite-level `auth.NewMockTenancyLogic` and `auth.NewMockAttributionLogic`, plus `vault.NewMockSecretStore` in the bare-metal tests (Secrets elsewhere come from the real DAO); no operator/AAP |
| CLI parser and help | FR-1 / IC-3 (supplemental parser check, not a case) | Unit | `internal/cmd/cli/create/secret/create_secret_cmd_test.go` | `go test ./internal/cmd/cli/create/secret` from `fulfillment-service/` | Real flag registration and parser functions with temp files; no gRPC client, double or fake |
| Public API/CLI workflow (active: CLI round trip, CLI malformed case, 4-entry creation table, BareMetalInstance spec; ComputeInstance admission spec skipped under OSAC-8472) | FR-1, FR-2, FR-4, NFR-1 / IC-1, IC-3 | Component integration | `it/it_windows_user_data_secret_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` from repository root | Deployed Fulfillment, auth, PostgreSQL, Vault; fixture DiskImages; operator/AAP/provider omitted |
| Secret API/CLI and Windows Secret reference isolation in the installed stack (`[QE]`) | FR-1, FR-2, NFR-1, FR-7, NFR-2 / IC-1, IC-2, IC-3 / TC-FR1-03, TC-FR2-05, TC-FR2-06, TC-FR2-07, TC-NFR1-03, TC-FR7-02, TC-NFR2-03 | E2E | Implemented at `tests/e2e/vmaas/regression/test_windows_user_data_secret.py` (relocation to `tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` coordinated in osac-project/osac#3465) | Run: `uv run pytest -n 0 tests/e2e/vmaas/regression/windows_user_data_secret/test_windows_user_data_secret.py` from the repository root (after the relocation); deployed full OSAC | Real gateway, tenants, Fulfillment, PostgreSQL, Vault, `osac` CLI; operator/AAP/provider not exercised; implemented, not run for this plan |
| Documentation | FR-5 / IC-4 | Documentation review | `docs/guides/secrets-guide.md`, `docs/guides/developer/computeinstance-guide.md`, proto comments | Pre-commit and reviewer inspection | No behavioral runtime boundary |

Test doubles do not establish the real dependency's behavior; real Vault,
tenancy and gateway behavior is exercised only by the Kind `it/` and `[QE]`
rows.

## Graduation Criteria

Not applicable. This feature has no staged maturity or graduation process. It
is delivered as part of OSAC 0.5 after its implementation, documentation, and
planned validation are complete.

## Upgrade / Downgrade Strategy

OSAC does not support in-place upgrades or downgrades. Deploy the generated API,
fulfillment-service, and clients together with support for `WINDOWS_USER_DATA`.
[User]

## Version Skew Strategy

Client/server version skew is unsupported for this feature. The API,
fulfillment-service, and clients must all support `WINDOWS_USER_DATA`.
The osac-operator and AAP contracts do not change; both receive the same
`userdata` bytes as before.

## Support Procedures

- Detect validation failures from the client's sanitized `InvalidArgument`
  message and existing fulfillment-service request logs; inspect the Secret
  type, backend, project, and reference, never its value.
- For a Windows VM type mismatch, select a `WINDOWS_USER_DATA` Secret. If the
  server reports an unknown enum, verify that the deployed API, service, and
  clients all support the dedicated type.
- Confirm the referenced Secret is tenant-local, in the VM project, of the
  OS-specific type, contains `userdata`, and is within 64 KiB when VM creation
  fails.

## Infrastructure Needed

The `[DEV]` work needs the existing proto generation, Fulfillment Kind
integration and documentation validation infrastructure. The `[QE]` cases need a
full OSAC deployment with a second tenant and private API access (provided by
`tests/e2e/conftest.py`) and the `regression` marker on the suite; no other CI
change is needed.

---

## Provenance

Authored: revise @ design 0.15.0 - 760cf64, workspace ibengal/OSAC-7713 @ 7454d812c (157 behind origin/main, dirty)
Final: respond @ design 0.15.0 - 760cf64, workspace ibengal/OSAC-7713 @ 7454d812c (159 behind origin/main, dirty)

> Context changed between revise and respond.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"7454d812c (dirty)","source_repo_branch":"ibengal/OSAC-7713","commits_behind_main":159,"commits_ahead_main":2,"main_ref":"main","phases":["revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
