# Global Maintenance Banners and Service Announcements for Tenants

| Field     | Value |
|-----------|-------|
| Author(s) | Shirel Bar Lev |
| Jira      | https://redhat.atlassian.net/browse/OSAC-7058 |
| Date      | 2026-12-13 |

## Problem Statement

OSAC tenants currently have no in-product signal when the cloud provider schedules maintenance or announces a service condition. Tenant Admins cannot prepare their organization, and Tenant Users can start work without learning about an upcoming outage or active incident. Cloud Provider Admins and Cloud Infrastructure Admins must maintain the same message across disconnected systems because OSAC itself provides no shared tenant announcement surface.

## In Scope

- Platform-wide tenant announcements in the shared OSAC tenant UI and online, interactive, tenant-scoped OSAC CLI.
- Announcement authoring, update, and clear by Cloud Provider Admins and Cloud Infrastructure Admins.
- Audience targeting to every tenant organization or selected tenant organizations.
- Three severities: Informational, Scheduled maintenance, and Incident.
- Optional start and end times.
- Per-user dismissal of informational announcements.
- Read-only administrator history.
- Deterministic ordering and explicit list behavior when multiple active announcements apply to one viewer.
- Tenant isolation: a targeted announcement is visible only to the selected tenant organization.
- Plain text announcements, with Unicode supported and Markdown/HTML not rendered.
- All user-visible announcement dates use `YYYY-MM-DD HH:mm UTC`.

## Out of Scope

- Email notifications
- A public or standalone status page
- Announcements authored by Tenant Admins or Tenant Users
- Targeting by service, region, project, or resource
- Restore or hard-delete actions
- Markdown, HTML, or rich-text formatting
- Translations or localized variants
- Implementation decomposition into smaller epics or tasks; that is a separate delivery-planning activity

## User Stories

### Cloud Provider Admin / Cloud Infrastructure Admin

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want to create, update, and clear service announcements for all or selected tenant organizations, choose their severity and optional schedule, and decide whether they appear in the UI, the CLI, or both, so that tenants receive the right message where they work.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want a read-only history that shows what was published, who changed or cleared it, and when it was handled, so that I can verify how tenant communication was administered without unnoticed edits or deletions.

As a Cloud Provider Admin or Cloud Infrastructure Admin, I want active announcements to be ordered consistently and to have the most urgent information shown first, so that tenants can understand which issue matters most when several notices are active.

### Tenant Admin

As a Tenant Admin, I want to see only the announcements that apply to my organization in the OSAC UI and CLI, so that I can prepare my organization without seeing another tenant’s messages.

As a Tenant Admin, I want announcement details to show severity, timing, and a clear, accessible presentation, so that I can understand the impact and know when the condition is expected to end.

As a Tenant Admin, I want an explicit list of all active announcements that apply to my organization, so that I can review current conditions even when only the most urgent notice is shown in the ambient banner.

### Tenant User

As a Tenant User, I want applicable announcements to appear automatically in the shared OSAC UI and interactive tenant-scoped CLI, and also through an explicit list command, so that I can learn about maintenance or incidents without checking an external channel.

As a Tenant User, I want to dismiss informational announcements for myself while maintenance and incident announcements remain visible, so that I can reduce noise without hiding urgent information.

As a Tenant User, I want my dismissal of an informational announcement to persist across sign-out, devices, and both the UI and CLI, so that I do not see the same notice repeatedly when I switch surfaces.

## Assumptions

- Existing OSAC identity, authorization, and tenant organization selection remain available.
- The shared tenant UI and interactive tenant-scoped CLI can host a non-blocking announcement surface.
- The same OSAC user identity is available across the UI and CLI for per-user dismissal.
- The full feature remains within OSAC-7058; delivery-planning decomposition into smaller epics and tasks may happen later.
- The banner and its controls must be perceivable and operable with assistive technology without blocking normal navigation. The precise accessibility standard and component design are design-phase decisions.
- An explicit end time acts as a scheduled clear. Without an end time, a maintenance or incident announcement remains active until an administrator clears it.

## Dependencies

- Existing OSAC administrator, tenant, and user identity and authorization model.
- Existing tenant organization selection and tenant-scoped UI and CLI behavior.
- Existing user account continuity across the UI and CLI.
- Existing shared tenant UI banner patterns and interactive CLI command behavior.
- Existing user-facing date and text presentation conventions.

---

## Provenance

Authored: revise @ prd 0.13.0 - 88d2544, workspace shirelbar80/OSAC-7058 @ a9e7a1f71
Phases: draft, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"a9e7a1f71","source_repo_branch":"shirelbar80/OSAC-7058","commits_behind_main":null,"commits_ahead_main":null,"main_ref":"main","phases":["draft","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
