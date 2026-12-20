# Global Maintenance Banners and Service Announcements for Tenants

| Field     | Value |
|-----------|-------|
| Author(s) | Shirel Bar Lev |
| Jira      | https://redhat.atlassian.net/browse/OSAC-7058 |
| Date      | 2026-12-20 |

## Problem Statement

OSAC-75 provides durable inbox notifications, webhook subscriptions, and basic tenant- or platform-scoped announcements. Cloud Provider Admins and Cloud Infrastructure Admins still need to schedule, update, and clear notices for all or selected tenant organizations, and verify what was communicated. Tenant Admins and Tenant Users need to see applicable notices where they work so that they can plan around maintenance and incidents. OSAC-7058 extends the existing announcement capability rather than introducing another way to deliver announcements.

## In Scope

Platform-wide, cloud administrator-authored maintenance and service announcements for all or selected tenant organizations in the shared signed-in tenant UI and online, interactive, tenant-scoped OSAC CLI. Both surfaces support announcements; the administrator chooses whether an individual announcement appears in the UI, the CLI, or both. Applicable announcements are visible across shared OSAC tenant workflows, including virtual machine provisioning and management.

## Out of Scope

- Replacing or duplicating the OSAC-75 Notifications API, inbox, webhook subscriptions, announcement delivery, or producer pipeline
- Email notifications
- A public or standalone status page
- Tenant-authored notices in this workflow
- Targeting by service, region, project, or resource
- Restore or hard-delete actions
- Markdown, HTML, or rich-text formatting
- Translations or localized variants
- Implementation decomposition into smaller epics or tasks; that is a separate delivery-planning activity

## User Stories

### Cloud Provider Admin / Cloud Infrastructure Admin

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want to create, update, and clear maintenance and service announcements for all or selected tenant organizations, choose Informational, Scheduled maintenance, or Incident severity, set optional start and end times, and choose whether each announcement appears in the UI, the CLI, or both, so that tenants receive the right message at the right time and place.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want Scheduled, Active, Ended, and Cleared filters that distinguish automatic expiry from manual clearing, so that I can coordinate announcements as conditions change.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want a read-only history that shows what was published, to whom, and who created, changed, or cleared it and when, so that I can verify tenant communication without unnoticed edits or deletions.

### Tenant Admin / Tenant User

As a Tenant Admin or Tenant User, I want to see only active, applicable, channel-enabled notices in a non-blocking signed-in UI banner and through an explicit list of active notices, so that I can understand current conditions without seeing another tenant’s announcements.

As a Tenant Admin or Tenant User, I want one automatic CLI notice per eligible interactive tenant-scoped command, printed without changing normal command output or exit status, so that I can learn about a condition without breaking scripted or machine-readable workflows.

As a Tenant Admin or Tenant User, I want notices to be accessible, ordered Incident → Scheduled maintenance → Informational, and displayed as Unicode plain text with `YYYY-MM-DD HH:mm UTC` dates, so that I can understand which condition matters most and when it applies.

As a Tenant Admin or Tenant User, I want to dismiss informational notices for myself and have that dismissal persist across sessions, devices, UI, and CLI, and reappear only when the notice materially changes, so that I can reduce noise without hiding urgent or changed information.

As a Tenant Admin or Tenant User, I want to list still-active informational notices that I personally dismissed without restoring their banner or automatic CLI notice, so that I can reread information I previously dismissed without reintroducing noise.

## Assumptions

- Existing OSAC identity, authorization, and tenant organization selection remain available.
- The shared tenant UI and interactive tenant-scoped CLI can host non-blocking announcement surfaces.
- The same OSAC user identity is available across the UI and CLI for per-user dismissal.
- OSAC-75 and its notifications UI work provide enough foundation for OSAC-7058 to extend rather than replace.

## Dependencies

- OSAC-75: Notifications API foundation
- OSAC-7638: Notifications UI work
- OSAC-8154: Shipped inbox and basic announcement API
- Existing OSAC administrator, tenant, and user identity and authorization model
- Existing tenant organization selection and tenant-scoped UI and CLI behavior
- Existing user account continuity across the UI and CLI
- Existing shared tenant UI banner patterns and interactive CLI command behavior
- Existing user-facing date and text presentation conventions
- Existing OSAC event history, where suitable, for read-only administrator history

---

## Provenance

Authored: revise @ prd 0.13.0 - 88d2544, workspace shirelbar80/OSAC-7058 @ a9e7a1f71
Phases: draft, revise, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"a9e7a1f71","source_repo_branch":"shirelbar80/OSAC-7058","commits_behind_main":null,"commits_ahead_main":null,"main_ref":"main","phases":["draft","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
