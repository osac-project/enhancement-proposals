# Global Maintenance Banners and Service Announcements for Tenants

| Field     | Value |
|-----------|-------|
| Author(s) | Shirel Bar Lev |
| Jira      | https://redhat.atlassian.net/browse/OSAC-7058 |
| Date      | 2026-12-24 |

## Problem Statement

OSAC-75 provides durable inbox notifications, webhook subscriptions, and basic tenant- or platform-scoped announcements. Cloud Provider Admins and Cloud Infrastructure Admins still need to schedule, update, and clear notices for all or selected tenant organizations, and verify what was communicated. Tenant Admins and Tenant Users need to see applicable notices where they work so that they can plan around maintenance and incidents. OSAC-7058 extends the existing announcement capability rather than introducing another way to deliver announcements.

## In Scope

Platform-wide, cloud administrator-authored maintenance and service announcements for all or selected tenant organizations in both the shared signed-in tenant UI and the OSAC CLI. The UI provides a non-blocking banner and an explicit active-announcement list. The CLI provides an on-demand way to list active announcements; the exact command syntax is a design decision. Applicable announcements are visible across shared OSAC tenant workflows, including virtual machine provisioning and management.

## Out of Scope

- Replacing or duplicating the OSAC-75 Notifications API, inbox, webhook subscriptions, announcement delivery, or producer pipeline
- Introducing a separate announcements API, notification type, or delivery system
- Email notifications
- A public or standalone status page
- Tenant-authored notices in this workflow
- Targeting by service, region, project, or resource
- Restore or hard-delete actions
- Markdown, HTML, or rich-text formatting
- Translations or localized variants
- Automatic announcement display during ordinary CLI commands
- Per-user dismissal of informational announcements and listing of personally dismissed notices; these are follow-up capabilities
- Implementation decomposition into smaller epics or tasks; that is a separate delivery-planning activity
- Introducing a separate administrator-history mechanism where OSAC Events satisfies the requirement

## User Stories

### Cloud Provider Admin / Cloud Infrastructure Admin

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want to create, update, and clear maintenance and service announcements for all or selected tenant organizations, choose Informational, Scheduled maintenance, or Incident severity, set optional start and end times, and make each announcement available in both the UI and CLI, so that tenants can see current maintenance and service conditions where they work.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want Scheduled, Active, Ended, and Cleared filters that distinguish automatic expiry from manual clearing, so that I can coordinate announcements as conditions change.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want a read-only history that shows what was published, to whom, and who created, changed, or cleared it and when, so that I can verify tenant communication without unnoticed edits or deletions.

### Tenant Admin / Tenant User

As a Tenant Admin or Tenant User, I want to see only active, applicable announcements in a non-blocking signed-in UI banner and through an explicit active-announcement list, so that I can understand current conditions without seeing another tenant’s announcements.

As a Tenant Admin or Tenant User, I want to explicitly list all active announcements that apply to my current tenant from the CLI, including global notices and notices targeted to my organization, so that I can check current conditions on demand.

As a Tenant Admin or Tenant User, I want ordinary CLI commands to continue to run without fetching or displaying announcements and without changes to their standard output, standard error, or exit status, so that announcements never interfere with scripts or machine-readable workflows.

As a Tenant Admin or Tenant User, I want notices to be accessible, ordered Incident → Scheduled maintenance → Informational, and displayed as Unicode plain text with `YYYY-MM-DD HH:mm UTC` dates, so that I can understand which condition matters most and when it applies.

As a Tenant Admin or Tenant User, I want all applicable active notices to remain visible until they expire or an administrator clears them, so that I see the same information as other users in my organization.

## Assumptions

- Existing OSAC identity, authorization, and tenant organization selection remain available.
- The shared tenant UI and OSAC CLI can host the announcement surfaces described in this PRD.
- OSAC-75 and its notifications UI work provide enough foundation for OSAC-7058 to extend rather than replace.

## Dependencies

- OSAC-75: Notifications API foundation
- OSAC-7638: Notifications UI work
- OSAC-8154: Shipped inbox and basic announcement API
- Existing Notifications API announcement model, extended only where the richer lifecycle requires it
- Existing OSAC administrator, tenant, and user identity and authorization model
- Existing tenant organization selection and tenant-scoped UI and CLI behavior
- Existing shared tenant UI banner patterns and OSAC CLI command behavior
- Existing user-facing date and text presentation conventions
- Existing OSAC Events, which administrator history must reuse rather than introducing a separate history mechanism

---

## Provenance

Authored: draft @ prd 0.13.0 - 88d2544, workspace shirelbar80/OSAC-7058 @ a9e7a1f71
Final: revise @ prd 0.13.1 - aa334df, workspace shirelbar80/OSAC-7058 @ a9e7a1f71

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"aa334df","source_repo":"a9e7a1f71","source_repo_branch":"shirelbar80/OSAC-7058","commits_behind_main":null,"commits_ahead_main":null,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
