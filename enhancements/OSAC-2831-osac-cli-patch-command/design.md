---
title: osac-cli-patch-command
authors:
  - sbarlev@redhat.com
creation-date: 2026-12-31
last-updated: 2026-12-31
tracking-link: https://redhat.atlassian.net/browse/OSAC-2831
prd: prd.md
see-also: []
replaces: N/A
superseded-by: N/A
---

# OSAC CLI patch command

## Summary

`osac patch` resolves a public CLI resource by name or ID. It applies a direct object + update mask, an RFC 7396 merge patch, or an RFC 6902 JSON Patch, then submits one locked public `Update` request. Only public update-capable types are supported; others fail clearly. It adds no API, database, UI, or controller change. See [PRD](prd.md).

## High-Level Design

```mermaid
sequenceDiagram
    actor Caller as Eligible caller
    participant CLI as osac CLI
    participant API as Public Fulfillment API
    participant DB as Fulfillment database
    Caller->>CLI: osac patch TYPE NAME <input flags>
    CLI->>API: List with tenant/project and name-or-ID filter
    API->>DB: Scoped read
    DB-->>API: Current object and metadata.version
    API-->>CLI: Resolved object
    CLI->>CLI: Parse input, apply patch, derive/validate mask
    CLI->>API: Update(object, update_mask, lock=true)
    API->>DB: Validate merged object and persist only a change
    DB-->>API: Updated object and version
    API-->>CLI: Update response and warnings
    CLI-->>Caller: Exact stdout/stderr result and exit code
```

The diagram shows the single read/patch/update path. A Cloud Provider Admin, Cloud Infrastructure Admin, Tenant Admin, or Tenant User with the target type's existing public `Update` permission may be the caller; the server enforces the permission. Target resolution and patch translation happen in the CLI; authorization, merged-object validation, persistence, and tenant isolation remain server-authoritative.

### Definitions

- **Eligible resource:** a public CLI type with `Update` and supported mutable fields.
- **Direct mode:** the user supplies an object fragment and an explicit protobuf update mask.
- **Convenience mode:** the user supplies an RFC 7396 object or RFC 6902 operation array; the CLI derives the mask.
- **Canonical output:** the lowercase singular protobuf type and resolved stable OSAC ID.
- **Valid no-op:** an authorized update whose selected writable state and version are already unchanged.

### Guard Rails

1. Patch v1 uses only `osac.public.v1`; it never discovers or patches private/admin resources, even when the CLI is logged in with `--private`. [User]
2. It discovers eligible types through public reflection instead of hard-coding a list. Public read-only types return `patch is not supported for <type>` and exit 1. [User] [Codebase: `fulfillment-service/internal/reflection/reflection_helper.go`]
3. MaaS has no current gRPC resource services and Enclave has no CLI-visible resource API; neither is a v1 acceptance target. [User]
4. A command patches exactly one target. Multiple targets, YAML documents, and patch documents are rejected.
5. Input is parsed before target resolution, and unsupported output formats are rejected before lookup or update.
6. Merge patches are object fragments. JSON Patch operations that target the resource root are rejected.
7. Repeated fields and maps use whole-collection replacement; list indices, map keys, and wildcards are not valid mask paths. [Research: §`google.protobuf.FieldMask` semantics]
8. Protected fields—`status`, identity, tenant assignment, finalizers, timestamps, creator, and private-only fields—cannot be selected.
9. All patch modes produce an explicit, sorted, deduplicated protobuf mask. No mode falls back to an omitted mask, `*`, or whole-object replacement.
10. The update request carries the read `metadata.version` and sets `lock=true`. A stale version is an ordinary failure, not an automatic retry. [Research: §Optimistic concurrency]
11. A no-op still sends the authorized update request; a local match alone is not success. [User]
12. Default and `name` output are one unstyled line. `json` and `yaml` output are deterministic and contain no ANSI styling or confirmation text.
13. `patched` means the API accepted desired state; it never means infrastructure reconciliation completed.

## API and Access Changes

| ID | Interface | Change | Permissions | Requirements |
|---|---|---|---|---|
| IC-1 | `osac patch TYPE NAME` | New CLI command with public-only type discovery, name/ID resolution, and unsupported-type rejection. | Existing public `Update` permission for the target type. | FR-1, FR-4, NFR-1 |
| IC-2 | Direct mode | Add `--object`, `--object-file`, `--update-mask`, and `--update-mask-file` for an exact object fragment plus explicit mask. | Existing public `Update` permission. | FR-3, FR-10 |
| IC-3 | Convenience modes | Add `--type merge\|json` (default `merge`), `--patch`/`-p`, and `--patch-file` for JSON or YAML patch documents. | Existing public `Update` permission. | FR-2, FR-9 |
| IC-4 | Output contract | Add `--output text\|name\|json\|yaml`, with `text` as the default, plus exact stdout/stderr behavior and the 0/1 exit contract. | Any eligible caller; output never grants access. | FR-5, FR-6, FR-7, FR-8, FR-12 |
| IC-5 | Help and user documentation | Document modes, flags, limits, examples, stream behavior, exit codes, and non-reconciliation semantics. | Public documentation. | NFR-3 |
| IC-6 | Patch-engine conformance gate | Add a CI gate for RFC and OSAC-specific patch-engine behavior before implementation and on dependency upgrades. | Maintainers. | NFR-2 |

No server, database, UI, installer, or operator changes are required.

Output is:

```text
<canonical-singular-type>/<id> patched
<canonical-singular-type>/<id> patched (no change)
<canonical-singular-type>/<id>
```

The first line is a change, the second a no-op, and the third `--output name`. Each ends with one newline. `--output json` and `--output yaml` print one resource, matching `osac get`, with no confirmation text.

## Observability

No new service metrics, Kubernetes events, or alert rules are required. The CLI writes errors and warnings to stderr and uses existing CLI/gRPC logging. It must not log patch contents, mask contents, tokens, or secret values.

## Security

The command reuses the existing login token, tenant/project scope, and public `Update` authorization. It does not add roles or permissions. Input parsing rejects unknown proto fields, duplicate keys, conflicting oneof members, YAML aliases/tags, multiple documents, and unsupported field paths. Error messages identify the failing flag, operation index, field path, and reason without echoing submitted values. The command never falls back to a private API or writes directly to Kubernetes.

## Scale

| Limit | v1 default |
|---|---:|
| Raw input | 256 KiB |
| Decoded JSON/YAML depth | 64 |
| JSON Patch operations | 256 |
| Cumulative `copy` expansion | 1 MiB |
| Distinct canonical mask paths | 256 |
| Serialized update request | 2 MiB |

A patch performs one scoped read and one update; there is no batch mode or reconciliation workload. [User]

## Upgrade and Compatibility

This is an additive CLI command. It requires no database migration and does not change existing `osac edit`, `get`, `label`, or `annotate` behavior. Older CLI binaries simply lack the command. A CLI newer than the server may discover a type or field the server rejects; the server remains authoritative. A server newer than the CLI does not break older clients.

## Deployment

No new service, chart value, or infrastructure component is required. The conformance suite runs in the existing Fulfillment CI job and pins the patch engine version.

## Implementation

- Add `fulfillment-service/internal/cmd/cli/patch` with command, input, engine, mask, output, and test packages.
- Register `patch.Cmd()` in `internal/cmd/cli/root_cmd.go`.
- Build the reflection helper with only `osac.public.v1`, regardless of the saved private-login setting. [User]
- Extend `reflection.ObjectHelper` with an explicit update method, for example `UpdateWithExplicitMask(ctx, object, mask, lock)`, that sets `object`, `update_mask`, and `lock` on the request and returns warnings.
- Parse JSON and YAML through one strict JSON-compatible boundary. Accept exactly one document; reject duplicate keys, aliases, unsupported tags, and non-string mapping keys.
- Treat `--patch-file -`, `--object-file -`, and `--update-mask-file -` as stdin, but reject more than one stdin source per invocation.
- Use `--type merge` by default for convenience input. Direct mode is selected when object/mask flags are present, requires exactly one object source and exactly one mask source, and is mutually exclusive with `--type`, `--patch`, and `--patch-file`.
- Apply merge and JSON patches to a copy of the read object before decoding it with strict protojson. Apply JSON Patch operations in order and stop at the first failure.
- Derive convenience-mode masks from typed before/after state. Select whole repeated/map fields, explicit clears, and only writable leaf paths.
- Direct mode passes the user mask without inference. Inline masks are comma-separated dot paths; mask files contain a JSON/YAML array of paths or one comma-separated string.
- Submit one locked update for both changed and no-op requests. Compare the returned object to the proposed object and require an unchanged version for `patched (no change)`. [User]
- Render `text`, `name`, `json`, and `yaml` without ANSI styling. Unsupported output modes fail before lookup.
- Add a pre-implementation conformance spike for `github.com/evanphx/json-patch/v5`; if it fails the required corpus, implement a narrow strict engine instead. [User]

### Failure Handling and Recovery

| Failure | Behavior | Recovery | User sees |
|---|---|---|---|
| Unsupported output format | Reject before lookup and update. | Correct the flag. | Exit 1; actionable stderr. |
| Unsupported resource type | Reject before target resolution. | Use an eligible type or a separate backend feature. | `patch is not supported for <type>`; exit 1. |
| Missing or ambiguous target | Stop before patch application. | Use a unique name or ID. | Exit 1; no update. |
| Malformed or over-limit input | Reject before update. | Fix the document or reduce its size. | Exit 1; offending limit/path/operation. |
| Failed JSON Patch `test` | Stop before update. | Re-read and fix the patch. | Exit 1; failed operation index/path. |
| Unauthorized change or no-op | Server rejects the update. | Obtain permission. | Exit 1; authorization error on stderr. |
| Stale version | Server returns `Aborted`. | Re-read and submit a new patch. | Exit 1; conflict error. |
| Ambiguous transport outcome | Report failure; do not infer success. | Inspect state and retry manually. | Exit 1; timeout/connection error. |
| Server validation failure | No partial update is persisted. | Fix the submitted fields. | Exit 1; validation error. |
| Warning after accepted update | Print to stderr. | No recovery required. | Exit 0; warning on stderr. |

### Gotchas

- File extensions do not select patch semantics; `--type` and document shape do.
- A YAML sequence is valid JSON Patch input only when `--type json` is selected.
- Repeated-field changes always send the complete desired list or map.
- Direct mode does not infer extra mask paths.
- `--private` login state does not expand patch discovery.
- Explicit `json`/`yaml` output intentionally differs from colorized `osac get` output.

## Validation Strategy

Run the focused unit suites for command parsing, target resolution, patch semantics, mask derivation, output, and exit codes. Add an in-process gRPC component suite for request construction, locking, warnings, authorization, and no-op classification. Extend the deployed Fulfillment `it/` suite for the real CLI binary, public API, PostgreSQL, Keycloak, tenant/project isolation, and exact stdout/stderr/exit behavior. Keep the patch-engine conformance corpus in CI. Documentation changes are reviewed with the command help. All validation runs in the authorized remote OSAC environment; no local Kind execution is part of this design.

## Alternatives

- **Native server-side patch endpoint.** It would reduce client translation but requires a new public API and exceeds the CLI-only scope.
- **Strategic merge or Server-Side Apply.** Both add Kubernetes-specific ownership and merge-key semantics that OSAC does not require.
- **Private/admin patching in v1.** It would expand authorization and audit risk; public patching is the safe first increment.
- **Whole-object update without a mask.** It risks overwriting concurrent changes and violates the targeted-update requirement.
- **Adopt the patch library without a conformance spike.** It is faster but risks silent RFC deviations in array, pointer, and equality edge cases.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Public Update operations for currently read-only CLI types | To be created | Required only if those types must become patchable. |
| Private/admin patch mode | To be created | Needs a separate authorization and audit design. |
| Native server-side patch endpoint | To be created | Would change the public API contract. |
| Request-ID/idempotency support | To be created | Needed only if automatic retry after an ambiguous transport result is required. |

## Open questions

None.

---

## Provenance

Authored: revise @ design 0.19.0 - 65f7773, workspace shirelbar80/osac-2831-prd-ingest @ a9e7a1f71
Phases: draft, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"a9e7a1f71","source_repo_branch":"shirelbar80/osac-2831-prd-ingest","commits_behind_main":null,"commits_ahead_main":null,"main_ref":"main","phases":["draft","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
