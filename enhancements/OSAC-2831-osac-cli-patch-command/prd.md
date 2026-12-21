# OSAC CLI Patch Command for Scriptable Resource Updates

| Field       | Value |
|-------------|-------|
| Author(s)   | Shirel Bar Lev |
| Jira        | https://redhat.atlassian.net/browse/OSAC-2831 |
| Date        | 2026-12-13 |

## Problem Statement

OSAC CLI users can inspect resources, but they cannot update a single field non-interactively because the current `osac edit` flow opens an editor and has no scriptable patch command. This blocks automation, CI pipelines, and demonstrations, and even simple operations such as changing a bare-metal instance’s power lifecycle require an editor wrapper. Cloud Provider Admins, Cloud Infrastructure Admins, Tenant Admins, and Tenant Users need a predictable, non-interactive way to update a specific field of an OSAC resource they already manage, similar to the scripting capability that `kubectl patch` provides for Kubernetes resources.

## In Scope

- One non-interactive `osac patch` command for every resource type already exposed by the OSAC CLI.
- Support for JSON Merge Patch and JSON Patch documents in JSON or YAML, either inline or from a file.
- A direct update mode that accepts the desired object fragment and an explicit update mask, inline or from files. This is the recommended baseline because it uses the update model already exposed by the OSAC public API; JSON Merge Patch and JSON Patch remain available as convenience modes.
- The user’s existing login, tenant/project scope, and permissions are preserved.
- `osac patch` exits `0` when a change is accepted or when a valid no-op is confirmed. It exits `1` for ordinary failures, including malformed input, and prints an actionable error to stderr; warnings also go to stderr and do not change the exit status.
- By default, the command prints exactly one stdout line: `<canonical-singular-type>/<id> patched` for an accepted change, or `<canonical-singular-type>/<id> patched (no change)` for a valid no-op. It uses the canonical singular resource type and the resolved stable OSAC ID, with one trailing newline and no quotes, final period, color, or extra text. `patched` means the update was accepted, not that infrastructure reconciliation has finished.
- Explicit output modes do not print confirmation text: `--output name` prints only `<canonical-singular-type>/<id>`; `--output json` prints one JSON object; `--output yaml` prints one YAML document containing one resource. Unsupported output formats fail before an update is attempted.
- This capability is CLI-only. It covers Core CLI, plus BMaaS, CaaS, VMaaS, MaaS, and Enclave resources that are exposed through the OSAC CLI.

## Out of Scope

- Strategic merge patch and server-side apply semantics.
- Dry-run mode.
- A new UI for patching.
- Replacing or removing the existing `osac edit` command.
- Direct Kubernetes modification from the CLI.
- New resource types, permissions, or authorization models.

## User Stories

### Cloud Provider Admin
As a Cloud Provider Admin, I want to patch one field of a CLI-exposed provider resource without opening an editor, so that provider automation and tenant-onboarding scripts remain non-interactive and predictable.

As a Cloud Provider Admin, I want to provide the exact object fragment and update mask for a provider-facing CLI resource, so that provider automation can make a precise update without relying on automatic patch translation.

### Cloud Infrastructure Admin
As a Cloud Infrastructure Admin, I want to submit a JSON or YAML patch document for an infrastructure resource I manage, so that infrastructure automation can make a single targeted change without launching the interactive CLI editor.

As a Cloud Infrastructure Admin, I want to provide the exact object fragment and update mask for an infrastructure resource I manage, so that automation can make a precise update without relying on automatic patch translation.

### Tenant Admin
As a Tenant Admin, I want to patch a tenant-scoped resource in my organization and get a clear result, so that routine tenant administration can be automated without exposing unrelated fields.

As a Tenant Admin, I want to provide the exact object fragment and update mask for a tenant-scoped resource, so that tenant administration can make a precise update without relying on automatic patch translation.

### Tenant User
As a Tenant User, I want to patch one field on a resource I already manage, such as changing a bare-metal instance’s power lifecycle, so that CI pipelines and demos can apply a targeted update without any manual editing.

As a Tenant User, I want to provide the exact object fragment and update mask for a resource I already manage, so that my automation can make a precise update without relying on automatic patch translation.

## Assumptions

- Every OSAC CLI resource type in scope already has a public update path that can accept a targeted field change.
- The CLI can resolve a resource by name or ID within the user’s effective tenant/project scope.
- A safe, authorized no-op result is available without granting additional permissions.

## Dependencies

- **Public update APIs:** Every covered resource type must support the direct object + update-mask update mechanism used by the existing OSAC public API.
- **CLI lookup and output:** `osac patch` depends on the existing OSAC CLI login, tenant/project selection, resource lookup, and output behavior.
- **Field behavior:** Each covered resource must clearly define which fields are user-editable, clearable, immutable, or server-owned.
- **Service scope:** OSAC services with CLI-exposed resources — BMaaS, CaaS, VMaaS, MaaS, and Enclave — must be compatible with this CLI contract.
- **CLI-wide conventions:** The command must remain consistent with the existing OSAC CLI’s output and exit-code conventions.
