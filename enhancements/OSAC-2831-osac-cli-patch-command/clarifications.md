# Clarification Log — OSAC-2831

## Status

- Rounds completed: 1
- Open gaps: 0
- Exit criteria met: Yes

## Round 1 — Scope, input contract, and user experience

### R1.Q1: Initial release scope

The Definition of Done requires `osac patch` to work for every resource type exposed by the OSAC CLI, but also identifies `osac patch baremetalinstance` with merge patch as the minimum. For the first release, should the PRD require full coverage across all CLI resource types, or define a phased scope starting with a specific resource set?

#### Answer

The Feature must cover **all resource types exposed by the OSAC CLI**, not only bare-metal instances.

#### Impact

The PRD’s first-release scope is full CLI resource coverage. Bare-metal instance patching remains a critical use case and acceptance example, but it is not the complete release boundary. Resources lacking a sufficient existing update capability must be identified as dependencies and resolved so the user-facing “all exposed resource types” requirement remains true.

#### Decision (D1)

`osac patch` must support every resource type exposed by the OSAC CLI in the first release.

---

### R1.Q2: Supported patch document formats

The Feature says merge patches accept a JSON/YAML fragment and gives `patch.yaml` as a file example. It also requires JSON Patch. Should both inline and file input accept JSON and YAML for merge patches, and should JSON Patch be accepted only as JSON or also support a YAML list representation?

#### Answer

Support both JSON and YAML. This applies to both patch types and to both inline input and file input, unless a later review identifies a concrete OSAC-specific blocker.

#### Impact

The PRD should require JSON and YAML parsing for both merge-patch objects and JSON Patch operation lists, through both inline and file input. The file extension must not independently determine patch semantics; `--type` and the parsed document structure define the patch type.

#### Decision (D2)

Both `merge` and `json` patch input must support JSON and YAML for inline and file input.

---

### R1.Q3: Field semantics and constraints

For merge patches, should list or repeated fields follow RFC 7396 replacement semantics, while strategic merge remains out of scope? Should the command reject fields or operations that the target resource's existing update semantics do not permit, rather than partially applying a patch?

#### Answer

Follow Chai’s recommendation:

- Omitted merge-patch fields remain unchanged.
- Arrays/repeated fields follow RFC 7396: the supplied list replaces the existing list, and an empty list clears it.
- `null` removes a field only where OSAC explicitly permits clearing that field.
- Strategic merge patch is out of scope for v1.
- Reject the entire patch if any operation fails or attempts to change an unknown, immutable, server-owned, or otherwise unsupported field.
- Never partially apply a patch.
- Derive a targeted `update_mask`, use the version read by the command, and submit one update request.
- If the public update API cannot represent an allowed change without overwriting unrelated fields, reject the command rather than falling back to a full-object update.

#### Impact

The PRD will define predictable, all-or-nothing semantics across every resource type. The design work must map user-visible fields to safe public API update-mask paths and preserve validation, optimistic locking, tenant isolation, and authorization.

#### Decision (D3)

Use RFC 7396 and RFC 6902 semantics; exclude strategic patch from v1; reject the whole patch on any invalid or unsupported operation; and use targeted, safe update paths.

---

### R1.Q4: Success output and scripting contract

The requirement says the command is non-interactive and exits correctly, but does not define what users should expect on success or common failures. What output should successful patch execution produce, and which distinct failure conditions should have documented non-zero exit behavior?

#### Answer

`osac patch` v1 is non-interactive and CLI-only. Dry-run is out of scope.

Resolve a name or ID using existing OSAC lookup rules and the user’s effective tenant/project scope. Fail if the target is missing or ambiguous. For text output, use the canonical singular resource type and the resolved stable OSAC ID.

By default, print exactly one line:

```text
<canonical-singular-type>/<id> patched
```

For a valid no-op, print exactly:

```text
<canonical-singular-type>/<id> patched (no change)
```

End each line with one newline. Do not add quotes, a trailing period, color, or extra output.

- `--output name` prints only `<canonical-singular-type>/<id>`.
- `--output json` prints one JSON object.
- `--output yaml` prints one YAML document containing one resource.
- JSON and YAML use the same single-resource representation as `osac get`.
- No confirmation text appears in explicit output modes.
- Reject unsupported output formats before attempting an update.
- Exit `0` for an accepted change or valid no-op.
- Exit `1` for ordinary failures, including malformed input, validation failure, failed JSON Patch `test`, missing or ambiguous target, authentication failure, authorization failure, configuration error, connection failure, timeout, or other API/command error.
- Warnings and errors go to stderr.
- Warnings alone do not change the exit status.
- Do not use exit codes `2`–`7` for patch v1.
- Document the `0`/`1` contract in patch help and documentation.
- Track reconciliation of the CLI-wide exit-code documentation or implementation separately.
- `patched` means the API accepted the desired state, not that infrastructure reconciliation completed.

`patched (no change)` must be reported only after validating the patch, including any JSON Patch `test` operations, and confirming through an authorized path that the requested state is already in effect. A successful RPC or read match alone is not enough to report no-op success.

Explicit global redirection of logs to stdout is outside the clean-stdout guarantee.

#### Impact

Scripts can rely on a simple `0`/non-`0` result, clean stdout, structured output modes, and actionable stderr diagnostics. This matches kubectl’s common patch behavior and current OSAC CLI behavior while avoiding a patch-only exception that would use exit codes `2`–`7` before those codes are implemented consistently across the CLI.

#### Required command-level tests

- assert exact stdout and stderr separately;
- assert exact exit code;
- cover a changed patch;
- cover a valid authorized no-op;
- cover an unauthorized attempted no-op as a failure;
- cover a failed JSON Patch `test`;
- cover unsupported output format with no update attempted;
- cover missing target;
- cover ambiguous target;
- cover authentication failure;
- cover authorization failure;
- assert that name, ID, and accepted aliases for the same resource produce the same canonical output;
- assert confirmation-output modes do not mix success text into JSON or YAML;
- assert infrastructure reconciliation is not implied as complete.

#### Decision (D6)

`osac patch` v1 uses the output, exit-code, error-stream, and no-op behavior specified above. Exit code is `0` for an accepted change or valid no-op and `1` for ordinary failures; codes `2`–`7` are not introduced for this command in v1.

---

### R1.Q5: Interface and delivery boundary

Should this capability be CLI-only, with users patching through their existing OSAC CLI authentication context and no new UI surface? Should implementation depend on existing resource update capabilities, or does this Feature include backend API changes?

#### Answer

This capability is **CLI-only**.

It should reuse the existing OSAC CLI authentication and tenant/project selection context. Users must have whatever permissions the existing public API already requires for updating the selected resource. No new UI surface is part of this Feature.

#### Impact

The PRD scope is the OSAC CLI user experience. The CLI must use the public fulfillment read/update path and existing authorization model; it must not write directly to Kubernetes or add a separate UI. Where an existing public resource type lacks a sufficient update capability, that missing capability is a dependency required to satisfy D1 and should be resolved in the appropriate backend workstream rather than bypassed by the CLI.

#### Decision (D4)

The Feature is CLI-only and uses the existing OSAC CLI authentication, tenant/project context, authorization model, and public fulfillment APIs.

---

## Remaining Gaps

None. All Round 1 questions are resolved.

Recorded dependencies and follow-ups:

- Every CLI-exposed resource type must have a sufficient public update capability before the “all resource types” requirement can ship.
- Reconciliation of the CLI-wide exit-code documentation or implementation is a separate follow-up and must not introduce a patch-only `2`–`7` mapping.
- A safe, authorized no-op path must be available; it cannot be inferred from a successful RPC or simple read match.
