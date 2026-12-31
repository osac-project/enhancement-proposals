# Testplan — OSAC-2831

## Overview

- **Feature:** OSAC-2831 — OSAC CLI patch command for scriptable resource updates
- **Total test cases:** 78
- **Requirements with behavioral test cases:** 15 of 15
- **Interface changes with test cases:** 6 of 6
- **Test tiers:** Unit, Component Integration, and Deployed Integration
- **Owner:** [DEV] Fulfillment Service
- **Execution environment:** the authorized remote OSAC validation environment; local Kind execution is not part of this plan

The PRD does not assign FR/NFR identifiers. This plan uses `FR-1` through `FR-12` and `NFR-1` through `NFR-3` from the architectural context. Parameterized rows count individually in the total. Unless a case states otherwise, tests use isolated public resource fixtures and a caller who already has the target type's existing `Update` permission.

No cross-component E2E provisioning case is required because the design changes only the Fulfillment CLI and uses the existing public API; it does not alter operator reconciliation or provider provisioning.

## Test Cases

### FR-1: Public update-capable CLI resource coverage

#### TC-FR1-01: Public discovery excludes private/admin resources

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Build the patch command's reflection helper with a public-only configuration.
2. Enable the saved CLI `--private` setting and request command completion.
3. Invoke a resource type available only through the private package.

##### Expected Results

- Completion and lookup contain only `osac.public.v1` types.
- The private-only type returns `patch is not supported for <type>`.
- No private `Update` RPC is invoked.

#### TC-FR1-02: Unsupported public read-only types fail before update

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Invoke `osac patch virtualnetwork <name>` with a valid merge patch.
2. Invoke `osac patch externalippool <name>` with a valid direct patch.
3. Inspect the in-process gRPC server's call log.

##### Expected Results

- Both commands exit 1.
- Both print `patch is not supported for <type>` to stderr.
- Neither command sends `List` or `Update`.

#### TC-FR1-03: Accepted type aliases produce canonical output

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Patch the same cluster using `cluster`, `clusters`, and the full protobuf type name.
2. Capture default output for each invocation.

##### Expected Results

- All three invocations exit 0.
- All three print exactly `cluster/<id> patched`.
- The resolved ID is identical in each result.

#### TC-FR1-04: Current MaaS and Enclave surfaces are not patch targets

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-5 | Unit | [DEV] Fulfillment Service | medium | automated |

##### Steps

1. Generate patch command completion from the current public package.
2. Search the completion list for current MaaS and Enclave resource types.

##### Expected Results

- No MaaS- or Enclave-specific patch target appears.
- Help and documentation describe them as future-compatible service surfaces, not v1 acceptance targets.

### FR-2: JSON/YAML merge and JSON Patch input

#### TC-FR2-01: Merge patch accepts inline JSON

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run `osac patch computeinstance <name> --type merge -p '{"spec":{"run_strategy":"COMPUTE_INSTANCE_RUN_STRATEGY_HALTED"}}'`.

##### Expected Results

- The command exits 0.
- The update request mask is exactly `spec.run_strategy`.
- Default stdout is `computeinstance/<id> patched`.

#### TC-FR2-02: Merge patch accepts YAML from a file

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Write a one-document YAML object fragment to a temporary file.
2. Run the patch command with `--type merge --patch-file <file>`.

##### Expected Results

- The YAML object is parsed as the same JSON data model as the JSON equivalent.
- The command exits 0 and sends the expected field mask.

#### TC-FR2-03: JSON Patch accepts JSON from a file

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Write a valid RFC 6902 operation array to a `.json` file.
2. Run the patch command with `--type json --patch-file <file>`.

##### Expected Results

- All operations are applied in order.
- The derived mask contains only the changed writable fields.
- The command exits 0.

#### TC-FR2-04: JSON Patch accepts inline YAML

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Pass a YAML sequence of operation objects through `--type json -p`.

##### Expected Results

- The YAML sequence is accepted as an RFC 6902 array.
- The command exits 0 and sends one update request.

#### TC-FR2-05: File extensions do not choose patch semantics

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Save a JSON Patch array in a file named `patch.yaml`.
2. Run the command with `--type json --patch-file patch.yaml`.
3. Save a merge-patch object in a file named `patch.json`.
4. Run the command with `--type merge --patch-file patch.json`.

##### Expected Results

- Both commands parse according to `--type`, not the file extension.
- Both exit 0 and produce the expected masks.

#### TC-FR2-06: Invalid YAML documents are rejected (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit each invalid YAML document through `--patch-file`.

##### Expected Results

| Input | Expected Result |
|---|---|
| Two YAML documents | Exit 1; error names multiple documents; no lookup or update occurs. |
| Duplicate mapping key | Exit 1; error names the duplicate key; no update occurs. |
| YAML alias or unsupported tag | Exit 1; error names the unsupported YAML feature; no update occurs. |

### FR-3: Direct object + explicit update-mask mode

#### TC-FR3-01: Direct mode applies an inline object and mask

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run `osac patch computeinstance <name> --object '{"spec":{"run_strategy":"COMPUTE_INSTANCE_RUN_STRATEGY_HALTED"}}' --update-mask spec.run_strategy`.

##### Expected Results

- The command exits 0.
- The request contains exactly the supplied object fragment and mask.
- The request sets `lock=true` and carries the read version.

#### TC-FR3-02: Direct mode reads object and mask from files and sends the normalized mask

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Write an object fragment to one file and a mask array to another.
2. Run the command with `--object-file` and `--update-mask-file`.

##### Expected Results

- Both files are parsed successfully.
- The command exits 0 and sends the selected mask paths after validation, sorting, and exact-duplicate removal.

#### TC-FR3-03: Mask files accept arrays and comma-separated strings

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Run the same direct patch with a JSON/YAML mask array.
2. Repeat with a single comma-separated mask string.

##### Expected Results

- Both forms produce the same sorted, deduplicated mask.
- Both commands exit 0.

#### TC-FR3-04: Direct-mode source counts are rejected (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit each invalid direct-mode source combination through `osac patch`.

##### Expected Results

| Input | Expected Result |
|---|---|
| `--object` with no mask source | Exit 1; error identifies the missing mask source; no `List` or `Update` is sent. |
| `--update-mask` with no object source | Exit 1; error identifies the missing object source; no `List` or `Update` is sent. |
| Both `--object` and `--object-file` | Exit 1; error identifies duplicate object sources; no `List` or `Update` is sent. |
| Both `--update-mask` and `--update-mask-file` | Exit 1; error identifies duplicate mask sources; no `List` or `Update` is sent. |

#### TC-FR3-05: Direct and convenience modes are mutually exclusive

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Supply both `--object`/`--update-mask` and `--patch`.
2. Supply `--object` and `--type merge`.

##### Expected Results

- Both commands exit 1.
- Both explain that direct and convenience input cannot be combined.
- No target resolution or update occurs.

#### TC-FR3-06: Invalid explicit mask paths are rejected (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit each invalid mask with a valid object fragment.

##### Expected Results

| Mask | Expected Result |
|---|---|
| `*` | Exit 1; wildcard masks are unsupported; no update occurs. |
| `spec.additional_disks.0` | Exit 1; list indices are unsupported; no update occurs. |
| `status.state` | Exit 1; output-only fields are rejected; no update occurs. |

### FR-4: Existing identity, scope, and target resolution

#### TC-FR4-01: A unique name resolves within tenant/project scope

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Create two same-named resources in different tenants or projects.
2. Patch the target using the caller's effective tenant/project context and its name.

##### Expected Results

- Exactly one visible object is selected.
- The command exits 0.
- The other tenant/project object is unchanged.

#### TC-FR4-02: A stable ID resolves without name lookup ambiguity

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Patch the target by its stable OSAC ID.

##### Expected Results

- The command selects the object with that ID.
- The command exits 0.
- Output uses the canonical singular type and the supplied ID.

#### TC-FR4-03: A missing target fails before patch application

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Patch a nonexistent name within the caller's scope.

##### Expected Results

- The command exits 1.
- The error says the target was not found.
- No `Update` RPC is sent.

#### TC-FR4-04: An ambiguous target fails before patch application

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Create two visible objects whose name or ID reference matches ambiguously.
2. Patch the ambiguous reference.

##### Expected Results

- The command exits 1.
- The error instructs the user to use the ID.
- No `Update` RPC is sent.

#### TC-FR4-05: Tenant and project filters are preserved

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Deployed Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Log in as a caller with access to only one tenant/project.
2. Attempt to patch an object outside that scope.

##### Expected Results

- The object is not visible during lookup.
- The command exits 1 with a not-found error.
- No cross-tenant update occurs.

### FR-5: Exact default output

#### TC-FR5-01: An accepted change prints one exact line

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a patch that changes a writable field.

##### Expected Results

- stdout is exactly `computeinstance/<id> patched\n`.
- stderr is empty when no warning occurs.
- Exit code is 0.

#### TC-FR5-02: A valid no-op prints the no-change line

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit an authorized patch whose selected state already matches.

##### Expected Results

- stdout is exactly `computeinstance/<id> patched (no change)\n`.
- The response object and version are unchanged.
- Exit code is 0.

#### TC-FR5-03: Default output is unstyled and contains no extra text

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Force color output and run a successful patch.
2. Capture stdout and stderr separately.

##### Expected Results

- stdout contains no ANSI escape sequences.
- stdout contains no quotes, periods, help text, warnings, or confirmation beyond the required line.
- Exit code is 0.

#### TC-FR5-04: Deployed CLI preserves the exact output and exit contract (parameterized)

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Deployed Integration | [DEV] Fulfillment Service | critical | automated |

##### Preconditions

- The authorized remote OSAC validation environment is available.
- Fulfillment, PostgreSQL, Keycloak, and the current CLI checkout are deployed.
- One eligible ComputeInstance fixture with a known writable field is available.
- The caller has `ComputeInstances.Update` permission.

##### Steps

1. Run the deployed `it/` suite with the real CLI binary.
2. Capture stdout, stderr, and exit code for each scenario.
3. Read the object after the changed and no-op runs.

##### Expected Results

| Scenario | Expected stdout | Expected stderr | Exit code | Object state |
|---|---|---|---:|---|
| Changed patch | `computeinstance/<id> patched\n` | Empty when no warning occurs | 0 | Writable field contains the requested value |
| Authorized no-op | `computeinstance/<id> patched (no change)\n` | Empty when no warning occurs | 0 | Writable field remains unchanged |
| Deterministic malformed input | Empty | Actionable parse error naming the offending input | 1 | Unchanged |

##### Execution Evidence

- **Suite:** `fulfillment-service/it/`
- **Proposed runner:** the component’s documented deployed installer integration target
- **Status:** Planned; not run

### FR-6: Explicit output modes

#### TC-FR6-01: `--output name` prints only the canonical reference

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a successful patch with `--output name`.

##### Expected Results

- stdout is exactly `computeinstance/<id>\n`.
- No confirmation text or warning appears on stdout.
- Exit code is 0.

#### TC-FR6-02: `--output json` prints one parseable object

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a successful patch with `--output json`.
2. Parse stdout as JSON.

##### Expected Results

- stdout contains exactly one JSON object and one trailing newline.
- The object uses the same representation as `osac get -o json`.
- stdout contains no ANSI styling or confirmation text.

#### TC-FR6-03: `--output yaml` prints one document

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a successful patch with `--output yaml`.
2. Parse stdout as YAML.

##### Expected Results

- stdout contains exactly one YAML document.
- The object uses the same representation as `osac get -o yaml`.
- stdout contains no ANSI styling or confirmation text.

#### TC-FR6-04: Unsupported output formats fail before lookup

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a patch with `--output table`.

##### Expected Results

- The command exits 1.
- The error names the unsupported output format.
- No `List` or `Update` RPC is sent.

#### TC-FR6-05: Explicit modes do not mix success text into structured output

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Run successful patches with `--output name`, `--output json`, and `--output yaml`.
2. Inspect stdout for the words `patched`, `no change`, warnings, or errors.

##### Expected Results

- None of the explicit outputs contains confirmation text.
- Each output remains parseable in its selected format.
- Exit code is 0.

### FR-7: Exit-code contract

#### TC-FR7-01: Accepted changes exit 0

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a valid authorized patch that changes one field.

##### Expected Results

- Exit code is 0.
- stdout is the default success line or selected explicit output.
- stderr is empty unless the server returns warnings.

#### TC-FR7-02: Valid authorized no-ops exit 0

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a valid authorized no-op patch.

##### Expected Results

- Exit code is 0.
- Default stdout reports `patched (no change)`.

#### TC-FR7-03: Malformed input exits 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit invalid JSON, invalid YAML, and an invalid JSON Patch operation shape.

##### Expected Results

- Each command exits 1.
- Each error identifies the parsing failure.
- No update request is sent.

#### TC-FR7-04: Server validation failures exit 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a syntactically valid patch that violates a resource validation rule.

##### Expected Results

- The server returns `InvalidArgument`.
- The command exits 1.
- No partial update is persisted.

#### TC-FR7-05: Failed JSON Patch `test` operations exit 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3, IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a JSON Patch whose first operation succeeds and whose `test` operation fails.

##### Expected Results

- The command exits 1.
- The error identifies the failed operation and path.
- No `Update` RPC is sent.

#### TC-FR7-06: Authorization failures exit 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-4 | Deployed Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a valid patch as a caller without the target type's `Update` permission.

##### Expected Results

- The server returns `PermissionDenied`.
- The command exits 1.
- No resource state changes.

#### TC-FR7-07: Connection and timeout failures exit 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Point the CLI at an unreachable server.
2. Repeat with a server that delays beyond the configured timeout.

##### Expected Results

- Both commands exit 1.
- Both print actionable connection/timeout errors to stderr.
- The CLI does not report an assumed success.

#### TC-FR7-08: Unsupported resources exit 1

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1, IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Invoke patch on a public read-only resource type.

##### Expected Results

- Exit code is 1.
- stderr contains `patch is not supported for <type>`.
- No update RPC is sent.

### FR-8: stdout/stderr discipline

#### TC-FR8-01: Warnings are written to stderr

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a valid patch for which the server returns one or more warnings.

##### Expected Results

- Warnings appear on stderr in stable `Warning: <text>` lines.
- stdout contains only the selected output mode.
- Exit code remains 0.

#### TC-FR8-02: Errors are written to stderr

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Trigger malformed-input, unsupported-type, and authorization failures.

##### Expected Results

- Each error appears on stderr.
- stdout remains empty.
- Each command exits 1.

#### TC-FR8-03: Warnings alone do not change exit status

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Submit an accepted update that returns warnings but no error.

##### Expected Results

- Exit code is 0.
- Warnings are present on stderr.
- stdout contains the success output.

#### TC-FR8-04: Structured stdout remains clean

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Return warnings and run each explicit output mode.
2. Parse each stdout document.

##### Expected Results

- Warnings do not appear in stdout.
- JSON and YAML documents parse successfully.
- `name` output remains one canonical reference.

### FR-9: Safe patch semantics

#### TC-FR9-01: Omitted merge-patch fields remain unchanged

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a merge patch that changes one field in a nested object.
2. Read the stored object.

##### Expected Results

- The selected field changes.
- Every omitted sibling field remains unchanged.
- The derived mask contains only the changed path.

#### TC-FR9-02: Repeated fields replace the entire list

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a merge patch that supplies a shorter array.
2. Inspect the update request and stored object.

##### Expected Results

- The stored repeated field equals the supplied array exactly.
- The mask selects the whole repeated field.
- No old list element remains appended.

#### TC-FR9-03: Permitted null clears a field

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Submit a merge patch containing `null` for a field documented as clearable.

##### Expected Results

- The field is cleared in the proposed object.
- The mask selects that field.
- The server accepts the merged object and exits 0.

#### TC-FR9-04: Disallowed null clears are rejected

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit `null` for a field that OSAC does not permit to clear.

##### Expected Results

- The command exits 1 before update.
- The error identifies the non-clearable field.
- No update RPC is sent.

#### TC-FR9-05: Unknown, immutable, and server-owned fields are rejected

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit patches targeting an unknown field, immutable `metadata.name`, and `status`.

##### Expected Results

- Each command exits 1 before update.
- Each error identifies the protected field.
- No update RPC is sent.

#### TC-FR9-06: A later failed operation prevents all updates

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a JSON Patch whose first operation changes a field and whose final operation fails.

##### Expected Results

- The command exits 1.
- No update request is sent.
- The original object remains unchanged.

### FR-10: Targeted update-mask behavior

#### TC-FR10-01: Derived masks contain only changed writable paths

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Apply a merge patch and a JSON Patch that change two writable fields.
2. Inspect each update request.

##### Expected Results

- Each mask contains exactly the two changed canonical paths.
- Paths are sorted and deduplicated.
- Protected and unchanged fields are absent.

#### TC-FR10-02: Each command sends exactly one update request

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run direct, merge, and JSON Patch modes against an in-process server.
2. Count `List` and `Update` calls.

##### Expected Results

- Each mode performs one target-resolution read/list operation.
- Each mode performs exactly one `Update` request.
- No retry or second update occurs on success.

#### TC-FR10-03: Updates use the read version and reject concurrent changes

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Start a patch and pause it after target resolution and version read.
2. Update the same resource with a second authorized client, advancing the stored version.
3. Release the paused patch and inspect its single update request.

##### Expected Results

- The request object carries the version from the resolved object.
- `lock` is true.
- The server returns `Aborted`.
- The CLI exits 1 and does not retry.
- The second client’s update remains intact.

#### TC-FR10-04: Unsafe translations never fall back to full-object update

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a patch whose intended change cannot be represented by a safe explicit mask.

##### Expected Results

- The command exits 1.
- The error explains that the update cannot be represented safely.
- No omitted mask, `*`, or whole-object update is sent.

### FR-11: Valid no-op semantics

#### TC-FR11-01: Authorized no-op still submits the update

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit an authorized patch whose selected state already matches.
2. Inspect the in-process server call log.

##### Expected Results

- Exactly one `Update` request is sent.
- `lock` is true and the mask is explicit.
- Default output is `patched (no change)` and exit code is 0.

#### TC-FR11-02: Unauthorized no-op fails

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-4 | Deployed Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a no-op patch as a caller without `Update` permission.

##### Expected Results

- The server rejects the update.
- The command exits 1.
- Default output does not report a successful no-op.

#### TC-FR11-03: Failed `test` prevents no-op success

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-3, IC-4 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a JSON Patch containing a failed `test` even though the write operations would be no-ops.

##### Expected Results

- The command exits 1.
- No update request is sent.
- No success or no-change output is printed.

#### TC-FR11-04: No-op classification requires an unchanged version

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Return an object equal to the proposal but with an advanced version.
2. Return an equal object with the original version.

##### Expected Results

- The advanced-version response is not classified as a valid no-op and fails closed.
- The equal object with the original version prints `patched (no change)`.
- Both outcomes produce deterministic stdout and exit codes.

### FR-12: Accepted desired state, not reconciliation

#### TC-FR12-01: Success output does not claim reconciliation

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-4, IC-5 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Submit an accepted patch while the resource status remains provisioning.

##### Expected Results

- Exit code is 0.
- Output says only that the object was patched.
- No output claims infrastructure reconciliation is complete.

#### TC-FR12-02: Output-only status remains unchanged

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit a patch that supplies a `status` value incidentally.
2. Read the stored object through an authorized client.

##### Expected Results

- The command exits 0 only if writable fields are valid.
- Stored status remains equal to the server's prior status.
- No fabricated status value is persisted.

### NFR-1: Non-interactive, CLI-only behavior

#### TC-NFR1-01: Patch never opens an editor

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a successful patch with `EDITOR` and `VISUAL` set to a command that would fail if invoked.

##### Expected Results

- Neither environment variable is executed.
- The command exits 0 without interactive input.

#### TC-NFR1-02: Patch has no UI dependency

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Run the command with no browser or UI service available.

##### Expected Results

- The command completes entirely through the CLI and public gRPC API.
- No UI process is started.

#### TC-NFR1-03: Patch does not modify Kubernetes directly

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run a successful patch against a server with no Kubernetes client credentials.

##### Expected Results

- The update succeeds through the public Fulfillment API.
- The CLI performs no direct Kubernetes API call.

### NFR-2: Compatibility and safety

#### TC-NFR2-01: Public-only discovery is enforced

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Component Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Log in with `--private`.
2. List patch completion and invoke a private-only type.

##### Expected Results

- Completion contains no private types.
- The private-only invocation exits 1 with `patch is not supported`.
- No private RPC is sent.

#### TC-NFR2-02: Existing `osac edit` behavior remains unchanged

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Run the existing `edit` command tests after adding the patch command.

##### Expected Results

- `edit` still opens the configured editor.
- Existing edit parsing, update, warning, and watch-suggestion behavior passes.
- Patch registration introduces no edit regression.

#### TC-NFR2-03: Strict protojson validation is preserved

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-2, IC-3 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Submit unknown fields, duplicate alternate spellings, and conflicting oneof members.

##### Expected Results

- Each input exits 1 before update.
- Each error identifies the invalid field or conflict.
- No partially decoded object is sent.

#### TC-NFR2-04: Tenant/project isolation is preserved

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-1 | Deployed Integration | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run patches for two callers with different tenant/project visibility.
2. Inspect both objects after each update.

##### Expected Results

- Each caller can patch only an object in their visible scope.
- The other caller's object remains unchanged.
- No public patch path bypasses existing OPA or tenancy checks.

#### TC-NFR2-05: Patch-engine conformance gate passes

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-6 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Run the pinned patch-engine suite against RFC 6902 Appendix A, RFC 7396 Appendix A, the community JSON Patch corpus, and OSAC edge cases.
2. Repeat with a dependency upgrade.

##### Expected Results

- All required conformance cases pass or are explicitly documented as non-applicable.
- Literal array nulls, pointer escapes, numeric equality, failed `test`, and copy limits behave as specified.
- CI fails if the engine regresses.

### NFR-3: Help and documentation

#### TC-NFR3-01: Help documents all modes and flags

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-5 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Run `osac patch --help`.

##### Expected Results

- Help documents direct, merge, and JSON Patch modes.
- Help lists inline/file input, output modes, limits, and flag exclusivity.
- Help does not mention unsupported strategic merge or dry-run modes as available.

#### TC-NFR3-02: Help documents stream and exit behavior

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-5 | Unit | [DEV] Fulfillment Service | critical | automated |

##### Steps

1. Inspect help and the user guide.

##### Expected Results

- Both state that errors and warnings go to stderr.
- Both state exit 0 for changed or valid no-op and exit 1 for ordinary failures.
- Both state that warnings alone do not change exit status.

#### TC-NFR3-03: Documentation explains non-reconciliation semantics

| Interface Change | Tier | Owner | Priority | Automation |
|---|---|---|---|---|
| IC-5 | Unit | [DEV] Fulfillment Service | high | automated |

##### Steps

1. Inspect command help and the CLI user guide.

##### Expected Results

- Both define `patched` as API acceptance.
- Both explicitly state that infrastructure reconciliation may still be in progress.
- Examples use valid resource types and field paths.

## Test Case Index

| TC ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-FR1-01 | Public discovery excludes private/admin resources | IC-1 | critical |
| TC-FR1-02 | Unsupported public read-only types fail before update | IC-1 | critical |
| TC-FR1-03 | Accepted type aliases produce canonical output | IC-1, IC-4 | critical |
| TC-FR1-04 | Current MaaS and Enclave surfaces are not patch targets | IC-1, IC-5 | medium |
| TC-FR2-01 | Merge patch accepts inline JSON | IC-3 | critical |
| TC-FR2-02 | Merge patch accepts YAML from a file | IC-3 | critical |
| TC-FR2-03 | JSON Patch accepts JSON from a file | IC-3 | critical |
| TC-FR2-04 | JSON Patch accepts inline YAML | IC-3 | high |
| TC-FR2-05 | File extensions do not choose patch semantics | IC-3 | high |
| TC-FR2-06 | Invalid YAML documents are rejected | IC-3 | critical |
| TC-FR3-01 | Direct mode applies an inline object and mask | IC-2 | critical |
| TC-FR3-02 | Direct mode reads object and mask from files and sends the normalized mask | IC-2 | critical |
| TC-FR3-03 | Mask files accept arrays and comma-separated strings | IC-2 | high |
| TC-FR3-04 | Direct-mode source counts are rejected | IC-2 | critical |
| TC-FR3-05 | Direct and convenience modes are mutually exclusive | IC-2, IC-3 | critical |
| TC-FR3-06 | Invalid explicit mask paths are rejected | IC-2 | critical |
| TC-FR4-01 | A unique name resolves within tenant/project scope | IC-1 | critical |
| TC-FR4-02 | A stable ID resolves without name lookup ambiguity | IC-1 | critical |
| TC-FR4-03 | A missing target fails before patch application | IC-1 | critical |
| TC-FR4-04 | An ambiguous target fails before patch application | IC-1 | critical |
| TC-FR4-05 | Tenant and project filters are preserved | IC-1 | critical |
| TC-FR5-01 | An accepted change prints one exact line | IC-4 | critical |
| TC-FR5-02 | A valid no-op prints the no-change line | IC-4 | critical |
| TC-FR5-03 | Default output is unstyled and contains no extra text | IC-4 | high |
| TC-FR5-04 | Deployed CLI preserves the exact output and exit contract | IC-4 | critical |
| TC-FR6-01 | `--output name` prints only the canonical reference | IC-4 | critical |
| TC-FR6-02 | `--output json` prints one parseable object | IC-4 | critical |
| TC-FR6-03 | `--output yaml` prints one document | IC-4 | critical |
| TC-FR6-04 | Unsupported output formats fail before lookup | IC-4 | critical |
| TC-FR6-05 | Explicit modes do not mix success text into structured output | IC-4 | high |
| TC-FR7-01 | Accepted changes exit 0 | IC-4 | critical |
| TC-FR7-02 | Valid authorized no-ops exit 0 | IC-4 | critical |
| TC-FR7-03 | Malformed input exits 1 | IC-4 | critical |
| TC-FR7-04 | Server validation failures exit 1 | IC-4 | critical |
| TC-FR7-05 | Failed JSON Patch `test` operations exit 1 | IC-3, IC-4 | critical |
| TC-FR7-06 | Authorization failures exit 1 | IC-1, IC-4 | critical |
| TC-FR7-07 | Connection and timeout failures exit 1 | IC-4 | high |
| TC-FR7-08 | Unsupported resources exit 1 | IC-1, IC-4 | critical |
| TC-FR8-01 | Warnings are written to stderr | IC-4 | critical |
| TC-FR8-02 | Errors are written to stderr | IC-4 | critical |
| TC-FR8-03 | Warnings alone do not change exit status | IC-4 | high |
| TC-FR8-04 | Structured stdout remains clean | IC-4 | critical |
| TC-FR9-01 | Omitted merge-patch fields remain unchanged | IC-3 | critical |
| TC-FR9-02 | Repeated fields replace the entire list | IC-3 | critical |
| TC-FR9-03 | Permitted null clears a field | IC-3 | high |
| TC-FR9-04 | Disallowed null clears are rejected | IC-3 | critical |
| TC-FR9-05 | Unknown, immutable, and server-owned fields are rejected | IC-2, IC-3 | critical |
| TC-FR9-06 | A later failed operation prevents all updates | IC-3 | critical |
| TC-FR10-01 | Derived masks contain only changed writable paths | IC-3 | critical |
| TC-FR10-02 | Each command sends exactly one update request | IC-2, IC-3 | critical |
| TC-FR10-03 | Updates use the read version and reject concurrent changes | IC-2, IC-3 | critical |
| TC-FR10-04 | Unsafe translations never fall back to full-object update | IC-2, IC-3 | critical |
| TC-FR11-01 | Authorized no-op still submits the update | IC-2, IC-4 | critical |
| TC-FR11-02 | Unauthorized no-op fails | IC-2, IC-4 | critical |
| TC-FR11-03 | Failed `test` prevents no-op success | IC-3, IC-4 | critical |
| TC-FR11-04 | No-op classification requires an unchanged version | IC-4 | critical |
| TC-FR12-01 | Success output does not claim reconciliation | IC-4, IC-5 | high |
| TC-FR12-02 | Output-only status remains unchanged | IC-2, IC-3 | critical |
| TC-NFR1-01 | Patch never opens an editor | IC-1 | critical |
| TC-NFR1-02 | Patch has no UI dependency | IC-1 | high |
| TC-NFR1-03 | Patch does not modify Kubernetes directly | IC-1 | critical |
| TC-NFR2-01 | Public-only discovery is enforced | IC-1 | critical |
| TC-NFR2-02 | Existing `osac edit` behavior remains unchanged | IC-1 | high |
| TC-NFR2-03 | Strict protojson validation is preserved | IC-2, IC-3 | critical |
| TC-NFR2-04 | Tenant/project isolation is preserved | IC-1 | critical |
| TC-NFR2-05 | Patch-engine conformance gate passes | IC-6 | critical |
| TC-NFR3-01 | Help documents all modes and flags | IC-5 | high |
| TC-NFR3-02 | Help documents stream and exit behavior | IC-5 | critical |
| TC-NFR3-03 | Documentation explains non-reconciliation semantics | IC-5 | high |

## Validation Index

| Validation area | Design section | Test requirements |
|---|---|---|
| Public-only discovery and eligibility | High-Level Design, Guard Rails | FR-1, FR-4, NFR-2 |
| Input parsing and patch semantics | Implementation | FR-2, FR-9 |
| Direct object + mask mode | API and Access Changes, Implementation | FR-3, FR-10 |
| Target resolution and tenancy | High-Level Design, Security | FR-4, NFR-2 |
| Output and exit contract | API and Access Changes, Implementation | FR-5, FR-6, FR-7, FR-8, FR-12 |
| Mask derivation and update safety | Implementation, Guard Rails | FR-9, FR-10, FR-11 |
| Documentation and help | API and Access Changes | NFR-3 |
| Patch-engine conformance | Implementation, Validation Strategy | NFR-2 |

## Qualification Gates

| Gate | Requirement | Interface | Evidence | Owner |
|---|---|---|---|---|
| G1 | FR-2, FR-9 | IC-3 | Parser and patch-engine unit suite passes RFC and OSAC edge cases. | [DEV] Fulfillment Service |
| G2 | FR-4, NFR-2 | IC-1 | Deployed integration proves name/ID resolution and tenant/project isolation. | [DEV] Fulfillment Service |
| G3 | FR-3, FR-10 | IC-2 | Component integration proves explicit masks, one update request, and lock behavior. | [DEV] Fulfillment Service |
| G4 | FR-5, FR-6, FR-7, FR-8 | IC-4 | Exact stdout/stderr and exit-code assertions pass for all output modes. | [DEV] Fulfillment Service |
| G5 | NFR-2 | IC-6 | Pinned patch-engine conformance gate passes in CI. | [DEV] Fulfillment Service |
| G6 | NFR-3 | IC-5 | Help and documentation checks pass. | [DEV] Fulfillment Service |

## Requirement Coverage Gaps

None. Every FR and NFR has at least one behavioral test case.

## Interface Coverage Gaps

None. Every interface change is exercised by at least one test case.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 78 |
| Critical | 64 |
| High | 13 |
| Medium | 1 |
| Automated | 78 |
| Manual | 0 |
| Unit | 51 |
| Component Integration | 20 |
| Deployed Integration | 7 |
| E2E | 0 |

All validation commands must run in the authorized remote OSAC environment. No local Kind execution is authorized by this plan.
