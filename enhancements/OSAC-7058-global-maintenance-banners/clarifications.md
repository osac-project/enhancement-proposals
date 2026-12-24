# Clarification Log — OSAC-7058

## Status

- Rounds completed: 7
- Open gaps: 0
- Exit criteria met: Yes

## Round 1 — Announcement lifecycle, visibility, dismissal, and presentation

### R1.Q1: Clearing semantics and history

The requirements say administrators can create, update, and clear announcements, and that maintenance or incident announcements remain visible until an administrator clears them. Should clearing hide an announcement immediately while retaining it in an administrator-visible history for future audit, or should clearing permanently delete it with no built-in history?

#### Answer

The user accepted the Chai recommendation.

Clear an announcement immediately for viewers: successful clearing excludes the announcement from all new viewer reads, open UI sessions remove it on their next automatic refresh, and subsequent CLI invocations no longer print it. Clearing a scheduled announcement cancels publication.

Keep a read-only history for authorized cloud administrators. The history shows what was published, the audience, and who created, edited, or cleared the announcement and when. Do not provide restore or hard-delete actions in version 1.

#### Impact

The PRD must define “clear” as an immediate, viewer-visible lifecycle action distinct from deletion, and require an administrator-only audit history. Administrators need enough information to prove what was published, to whom, and how the announcement was handled.

#### Decision (D1)

Clearing an announcement immediately hides it from viewers while retaining a read-only administrator history. Do not support restore or hard deletion in version 1.

---

### R1.Q2: Schedule-driven visibility

The requirements allow an optional start and end. Should start and end automatically control viewer visibility — meaning an announcement is hidden before its start and after its end — while administrators can still list scheduled, active, and ended announcements separately?

#### Answer

The user accepted the Chai recommendation.

Use server time. An announcement is hidden before its start, becomes visible at its start, and is hidden automatically at its end. If no start time is set, become visible when published. If no end time is set, remain active until an administrator clears it. If both times are set, the end must be later than the effective start.

Provide separate administrator filters for Scheduled, Active, Ended, and Cleared announcements. The same schedule behavior applies to every severity; maintenance and incident announcements remain non-dismissible but may expire at an explicit end time or be cleared early. Incident announcements default to having no end time so an unresolved incident does not disappear on a timer.

#### Impact

The PRD must define schedule-driven lifecycle states, the meaning of omitted start/end values, input validation for time ranges, and administrator visibility into announcements before and after their viewer-active period.

#### Decision (D2)

Schedules automatically control viewer visibility using server time. No start means visible immediately; no end means active until manually cleared. Administrators can filter scheduled, active, ended, and cleared announcements.

---

### R1.Q3: Dismissal persistence and edits

Informational announcements can be dismissed by each viewer, while maintenance and incident announcements cannot. Do you expect an informational dismissal to persist across sessions and devices, and should editing an already-dismissed informational announcement cause it to reappear for viewers who previously dismissed it?

#### Answer

The user accepted the Chai recommendation.

Persist dismissal per user and per announcement version. A dismissal survives sign-out and device changes and is shared across the UI and CLI for the same user account. Reset the dismissal when the title, body, severity, or visibility window changes so that materially changed information can be seen again. A no-op save does not reset it, and audience- or channel-only edits do not reset it for viewers who remain eligible; eligibility must nevertheless be rechecked after those edits. Only informational announcements are dismissible.

#### Impact

The PRD must define dismissal as a user-scoped, version-sensitive preference shared across channels. It must define which changes are material enough to show the announcement again and require that eligibility be re-evaluated after edits.

#### Decision (D3)

Informational dismissals persist for the same user across sessions, devices, UI, and CLI, and reset when the announcement materially changes.

---

### R1.Q4: UI and CLI presentation

The feature supports UI visibility, CLI visibility, or both. Should an active announcement be displayed as a persistent banner on applicable OSAC UI routes and as a prominent notice during relevant CLI sessions, in addition to a command for users or administrators to list announcements explicitly?

#### Answer

The user accepted the Chai recommendation.

Both channels show active announcements automatically and support explicit listing. Show only announcements enabled for that channel and applicable to the current tenant: global announcements plus announcements targeted to that tenant.

For the UI, show a persistent, accessible, non-blocking banner at the top of signed-in tenant pages. Refresh it automatically and when the user switches tenant. The banner shows severity, title, message, and relevant dates, provides a dismiss action only for informational announcements, and allows users to view all active announcements.

For the CLI, print a prominent, severity-labeled notice once at the start of interactive tenant-scoped commands after the tenant is known. Send the notice to standard error. Skip automatic notices for help and version commands, offline use, non-interactive use, and machine-readable output. A notice lookup failure must not change the main command’s output or exit status. Provide explicit CLI commands to list active announcements, optionally include dismissed informational announcements, and dismiss an informational announcement by ID.

#### Impact

The PRD must define user-facing UI and CLI contracts, ambient visibility, refresh behavior, explicit list and dismiss capabilities, and safeguards so announcements inform users without breaking CLI automation.

#### Decision (D4)

Show applicable active announcements automatically in both the UI and interactive CLI, and also provide explicit list and dismiss commands. UI banners and CLI notices must be accessible, non-blocking, and safe for automation.

---

### R1.Q5: Multiple announcements and content format

When multiple active announcements apply to one viewer, should the system define a standard display order or severity hierarchy? Should announcement text be plain text, Markdown, or another structured format, and is localization required in this first release?

#### Answer

The user accepted the Chai recommendation.

Sort announcements by severity in this order: Incident, Scheduled maintenance, then Informational. Within the same severity, sort by most recent effective start and use the announcement ID as the final tie-breaker. If an ambient banner or CLI notice cannot show every active announcement, show that more announcements exist and point to the full list.

Use structured fields for severity and schedule. Use a short plain-text title and body, allowing Unicode but not Markdown or HTML. Display dates with a time zone. Render the administrator’s text as authored. Translations and per-locale variants are not required in version 1.

#### Impact

The PRD must specify deterministic announcement ordering, overflow behavior, supported text capabilities, date display, and the scope boundary around localization.

#### Decision (D5)

Order announcements Incident → Scheduled maintenance → Informational, then most recent effective start and announcement ID. Version 1 uses short plain-text title and body, no Markdown or HTML, and no localization requirements.

---

## Remaining Gaps

None. The Round 1 decisions are sufficient for PRD drafting.

The following are treated as product implementation dependencies rather than unresolved requirements:

- Existing OSAC administrator, tenant, and user identity/authorization model
- Existing tenant organization selection and tenant-scoped UI/API boundaries
- Existing CLI command framework and machine-readable output behavior
- Existing user account model used to persist per-user dismissals

---

## Round 2 — Full-feature scope, audience, and presentation decisions

### R2.Q1: Split into a smaller first increment?

Should OSAC-7058 be narrowed to a smaller first increment, such as one announcement at a time?

#### Answer

No. The user explicitly wants the whole capability to remain part of this Feature and PRD. Implementation may later be divided into smaller missions, epics, and tasks.

#### Impact

The PRD must preserve the full announcement capability without deferring current requirements to a separate feature.

#### Decision (D6)

Keep the entire OSAC-7058 announcement capability in this PRD. Do not split the feature or remove capabilities. Implementation decomposition into epics and tasks may happen later.

---

### R2.Q2: Platform and service scope

Is OSAC-7058 a service-specific feature?

#### Answer

No. This is a platform-wide tenant experience implemented through the shared OSAC tenant UI and the online, interactive OSAC tenant-scoped CLI.

#### Impact

The PRD should state that announcements apply to tenant organizations and are not scoped to BMaaS, CaaS, VMaaS, MaaS, or Enclave resources.

#### Decision (D7)

Scope this as a platform-wide shared tenant UI and interactive tenant-scoped CLI capability.

---

### R2.Q3: Accessibility standard

Should the PRD prescribe a specific accessibility standard such as WCAG 2.2 Level AA or PatternFly Alert guidance?

#### Answer

No. The user wants a general user-facing accessibility requirement and wants the precise accessibility standard and component guidance handled in the design document.

#### Impact

The PRD should require the banner and its controls to be perceivable and operable with assistive technology without blocking navigation, but should not mandate the specific standard or design pattern.

#### Decision (D8)

Keep the PRD accessibility requirement general and user-facing; defer the exact accessibility standard and component-level guidance to the design phase.

---

### R2.Q4: Date format

How should dates be displayed?

#### Answer

Use `YYYY-MM-DD HH:mm UTC`.

#### Impact

This provides one unambiguous, user-verifiable date format across the UI and CLI.

#### Decision (D9)

All user-visible announcement dates must use the format `YYYY-MM-DD HH:mm UTC`.

---

### R2.Q5: End-time behavior for maintenance and incident announcements

What does an explicit end time mean when a nondismissible maintenance or incident announcement can otherwise remain until an administrator clears it?

#### Answer

An explicit end time acts as a scheduled clear. Without an end time, the announcement remains active until an administrator clears it.

#### Impact

This resolves the apparent conflict between automatic expiry and the current “until cleared” behavior.

#### Decision (D10)

An explicit end time is treated as a scheduled clear; an omitted end time means the announcement remains active until manually cleared.

---

### R2.Q6: Title, body, and CLI presentation details

Should the PRD fix exact title/body length limits or an exact CLI output block?

#### Answer

No. The user wants those presentation and implementation details left to the design document.

#### Impact

The PRD should remain user-facing and avoid prescribing exact text-size limits or an exact CLI output layout.

#### Decision (D11)

Defer exact title/body length limits and CLI output formatting to the design document.

---

## Remaining Gaps

None. Round 2 explicitly preserves the full feature scope while resolving the presentation and boundary decisions.

---

## Round 3 — OSAC-75 foundation alignment

### R3.Q1: Does OSAC-7058 replace or extend OSAC-75?

After the notifications API review, should OSAC-7058 be treated as a separate announcement system or as an extension of the existing OSAC-75 Notifications API?

#### Answer

The user accepted Chai’s recommendation to revise the PRD as an extension of OSAC-75, preserving the full OSAC-7058 scope while avoiding duplication of the notifications API, inbox, webhook subscriptions, announcement delivery, and producer pipeline.

#### Impact

The PRD Problem Statement, In Scope, Out of Scope, User Stories, Assumptions, and Dependencies must distinguish the existing OSAC-75 baseline from the additional announcement workflow delivered by OSAC-7058.

#### Decision (D12)

OSAC-7058 extends the OSAC-75 Notifications API foundation and does not introduce a second announcement delivery system.

---

### R3.Q2: Which capabilities are baseline, and which are new?

What does OSAC-75 already provide, and what remains unique to OSAC-7058?

#### Answer

OSAC-75 already provides durable inbox notifications, webhook subscriptions, and basic tenant- or platform-scoped announcements. OSAC-7058 adds announcement editing, clear-with-history, selected-tenant targeting, scheduling, per-user dismissal, deterministic ordering, explicit list behavior, UI/CLI presentation, and automation-safe CLI notices.

#### Impact

The PRD must describe the OSAC-75 foundation in the Problem Statement and Dependencies while keeping only the OSAC-7058-specific user-facing capabilities in the User Stories.

#### Decision (D13)

Basic announcement creation, viewing, and deletion are baseline OSAC-75 capabilities; the richer maintenance-announcement lifecycle and tenant-facing presentation are OSAC-7058 additions.

---

## Remaining Gaps

None. The PRD revision preserves the full feature while aligning it with the OSAC-75 foundation.

---

## Round 4 — Reviewer feedback and component coverage

### R4.Q1: Should announcements always appear in both the UI and CLI?

Avishay asked why an administrator can choose UI, CLI, or both instead of always using both.

#### Answer

Both surfaces support announcements. The administrator chooses whether an individual announcement appears in the UI, the CLI, or both. This preserves the accepted per-notice channel choice while making clear that neither surface is a substitute for the other.

#### Impact

The PRD keeps per-notice channel selection and makes clear that both surfaces support announcements.

#### Decision (D14)

Both the UI and CLI support announcements; the administrator chooses the applicable surface or surfaces for each announcement.

---

### R4.Q2: Should administrator history use OSAC Events?

Avishay recommended storing history in OSAC Events rather than creating a new mechanism.

#### Answer

The PRD keeps the user-facing read-only history requirement. Administrator history must reuse the existing OSAC Events mechanism and must not introduce a separate history mechanism.

#### Impact

The PRD names OSAC Events as the required history mechanism and excludes a separate administrator-history mechanism.

#### Decision (D15)

Read-only administrator history must be user-verifiable and must reuse OSAC Events; do not introduce a separate history mechanism.

---

### R4.Q3: Should dismissed announcements remain discoverable, and should per-user dismissal be deferred?

Avishay asked for a way to see dismissed announcements and noted that per-user dismissal may be difficult to implement.

#### Answer

Keep per-user dismissal in scope. Add explicit discoverability: users can list still-active informational notices they personally dismissed without restoring the ambient banner or automatic CLI notice. The design determines how dismissal is stored and whether existing per-user mechanisms can support it.

#### Impact

The PRD keeps the full feature scope, adds dismissed-notice discoverability, and moves implementation mechanics to design.

#### Decision (D16)

Dismissed informational notices remain available through an explicit list and do not automatically return to the banner or automatic CLI notice.

---

### R4.Q4: Does the PRD cover the issue’s affected components?

OSAC-7058 lists Core, UI, and VMaaS as affected components.

#### Answer

Core is covered by tenant identity, authorization, and the announcement API foundation. UI is covered by the shared tenant UI and explicit list. VMaaS is now covered explicitly through shared tenant workflows that include virtual machine provisioning and management, without adding VM-specific targeting.

#### Impact

The PRD states that applicable announcements are visible across shared tenant workflows, including VM workflows, while remaining platform-wide.

#### Decision (D17)

The feature remains platform-wide and applies to shared tenant workflows, including virtual machine provisioning and management, without service-specific targeting.

---

## Remaining Gaps

None. Reviewer feedback and component coverage are reflected in the PRD.

---

## Round 5 — Per-user dismissal deferral

### R5.Q1: Should per-user dismissal remain in the first release?

Avishay noted that per-user dismissal may be difficult to implement because OSAC does not currently expose per-user actions for shared announcements.

#### Answer

No. Defer per-user dismissal to a follow-up feature. OSAC already supports per-user actions for inbox notifications, but announcements are shared broadcasts; per-user dismissal would require a separate cross-surface preference model.

Keep the explicit list of active notices in this release. Active informational notices remain visible until they expire or an administrator clears them. This supersedes D16 for the first release.

#### Impact

The PRD removes per-user dismissal and personally dismissed-notice discoverability from the first release, records them as out of scope, and keeps all active applicable notices visible until expiry or administrator clear.

#### Decision (D18)

Per-user dismissal is out of scope for the first OSAC-7058 release. Active informational notices remain visible until they expire or are cleared by an administrator.

---

## Remaining Gaps

None. Per-user dismissal is explicitly deferred and the first-release behavior is defined.

---

## Round 6 — Reuse-first scope and explicit CLI behavior

### R6.Q1: Should automatic CLI notices remain in the first release?

Moti asked whether announcements would appear in every OSAC CLI command. Repeating the same notice on ordinary commands can create noise, and per-user dismissal is already deferred.

#### Answer

No. Defer automatic CLI notices to a follow-up feature. Keep a dedicated CLI command that explicitly lists active CLI-enabled announcements.

#### Impact

The PRD replaces automatic CLI notices with an explicit CLI list and records automatic announcement display during ordinary CLI commands as out of scope.

#### Decision (D19)

Automatic CLI notices during ordinary commands are out of scope for the first release; CLI users explicitly list active announcements.

---

### R6.Q2: Should OSAC-7058 create a separate announcements API or notification type?

Moti recommended reusing the existing Notifications API and Audit/Logging features rather than developing announcement-specific mechanisms.

#### Answer

No. Reuse the existing Notifications API and its existing announcement kind. Extend that model only for the missing lifecycle, audience, schedule, channel, and history requirements.

#### Impact

The PRD excludes a separate announcements API, notification type, or delivery system and records the existing Notifications API as the foundation.

#### Decision (D20)

OSAC-7058 extends the existing Notifications API rather than creating a separate announcements API or delivery system.

---

### R6.Q3: Can the unchanged Notifications API satisfy the full PRD?

The existing API supports basic announcement create, list, get, and delete, but not the richer announcement workflow in this PRD.

#### Answer

No. Selected-tenant sets, announcement editing, clear-with-history, scheduling, per-surface visibility, and queryable administrator history require targeted extensions. These should be implemented as extensions to the existing Notifications API and OSAC Events, not as a separate announcement service.

#### Impact

The PRD keeps those capabilities in scope and records that they must be implemented as extensions to existing systems.

#### Decision (D21)

Selected audiences, editing, scheduling, clear-with-history, per-surface visibility, and queryable history are implemented as targeted extensions to the existing Notifications API and OSAC Events.

---

### R6.Q4: Which capabilities remain OSAC-75 baseline work?

OSAC-75 already provides durable inbox notifications, webhook subscriptions, producer ingestion, basic announcement delivery, platform and single-tenant scope, and basic tenant isolation.

#### Answer

Do not rebuild those capabilities in OSAC-7058. Keep them as dependencies and extend only the announcement lifecycle and presentation described in this PRD.

#### Impact

The PRD excludes those baseline capabilities from its own deliverables and relies on OSAC-75 and OSAC-8154.

#### Decision (D22)

Basic announcement delivery and notification infrastructure remain OSAC-75 baseline capabilities; OSAC-7058 adds only the richer announcement lifecycle and presentation.

---

## Remaining Gaps

None. The first-release scope now explicitly defers automatic CLI notices and per-user dismissal while preserving the richer announcement lifecycle.

---

## Round 7 — Both surfaces and on-demand CLI access

### R7.Q1: Should announcements appear in both the UI and CLI?

Avishay and Moti both preferred announcements to be available in both surfaces rather than letting an administrator choose UI-only or CLI-only for each announcement.

#### Answer

Yes. Announcements should be available in both the shared signed-in tenant UI and the OSAC CLI.

#### Impact

The PRD removes per-announcement channel selection and makes both surfaces part of the announcement experience.

#### Decision (D23)

Announcements are available in both the UI and CLI; administrators do not select a single surface for an announcement.

---

### R7.Q2: How should users access announcements from the CLI?

Moti agreed that an on-demand command makes sense and noted that the exact command syntax is an implementation detail.

#### Answer

The CLI should provide an on-demand way to list active announcements. Ordinary CLI commands should not fetch or display announcements. The exact command name and syntax belong in the design document.

#### Impact

The PRD requires on-demand CLI access without naming a specific command.

#### Decision (D24)

Users can explicitly list active announcements from the CLI; ordinary CLI commands remain unchanged, and the exact command syntax is a design decision.

---

### R7.Q3: Should the user-story outcome wording be softened?

Moti asked to soften the phrase “so that tenants receive the right message at the right time and place.”

#### Answer

Yes. The PRD should use a concrete, user-focused outcome instead of promotional language.

#### Impact

The PRD now says tenants can see current maintenance and service conditions where they work.

#### Decision (D25)

User-story outcomes should be concrete and user-focused rather than promotional or implementation-specific.

---

## Remaining Gaps

None. The PRD now reflects both-surface availability, on-demand CLI access, and softened wording.
