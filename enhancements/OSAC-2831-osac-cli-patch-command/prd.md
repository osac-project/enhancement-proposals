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
- The user’s existing login, tenant/project scope, and permissions are preserved.
- A user-visible result that clearly indicates a successful change, a valid no-op, or a failed patch.
- Predictable CLI output and exit status for scripts and automation.
- This capability is CLI-only. It covers Core CLI, plus BMaaS, CaaS, and VMaaS resources that are exposed through the OSAC CLI.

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

### Cloud Infrastructure Admin
As a Cloud Infrastructure Admin, I want to submit a JSON or YAML patch document for an infrastructure resource I manage, so that infrastructure automation can make a single targeted change without launching the interactive CLI editor.

### Tenant Admin
As a Tenant Admin, I want to patch a tenant-scoped resource in my organization and get a clear result, so that routine tenant administration can be automated without exposing unrelated fields.

### Tenant User
As a Tenant User, I want to patch one field on a resource I already manage, such as changing a bare-metal instance’s power lifecycle, so that CI pipelines and demos can apply a targeted update without any manual editing.

## Assumptions

- Every OSAC CLI resource type in scope already has a public update path that can accept a targeted field change.
- The CLI can resolve a resource by name or ID within the user’s effective tenant/project scope.
- A safe, authorized no-op result is available without granting additional permissions.

## Dependencies

- **Public update APIs:** Every covered resource type must support a targeted field update through the public OSAC API.
- **CLI lookup and output:** `osac patch` depends on the existing OSAC CLI login, tenant/project selection, resource lookup, and output behavior.
- **Field behavior:** Each covered resource must clearly define which fields are user-editable, clearable, immutable, or server-owned.
- **Service scope:** OSAC services with CLI-exposed resources — BMaaS, CaaS, and VMaaS — must be compatible with this CLI contract.
- **CLI-wide conventions:** The command must remain consistent with the existing OSAC CLI’s output and exit-code conventions.
