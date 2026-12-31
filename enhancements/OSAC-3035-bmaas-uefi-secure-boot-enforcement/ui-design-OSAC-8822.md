# UI Design — OSAC-8822

**Story:** OSAC-8822 — UI Design - BMaaS UEFI Secure Boot Enforcement
**Date:** 2026-12-15
**Parent:** OSAC-8818 — BMaaS UEFI Secure Boot Enforcement - Bootstrap
**Feature:** OSAC-3035 — BMaaS UEFI Secure Boot Enforcement

## Summary

This design adds a UEFI Secure Boot support declaration to the existing
BareMetalInstanceType create flow, a compatibility declaration to the
DiskImage create flow, and a Preferred/Disabled/Required intention to
BareMetalInstance creation. Stored declarations, the instance intention, and
the provider request decision appear on existing selection and detail
surfaces. Cloud Provider Admins manage type declarations; existing image
creators declare compatibility; Tenant Admins and Users choose the instance
intention. [PRD: FR-1, FR-2, FR-3, FR-6]

Everything extends existing Formik forms, PatternFly fields, resource hooks,
detail cards, and error surfaces: no new route, custom API hook, or global
state. The type declaration is authored only on create; edit shows the stored
value read-only and never submits it. No DiskImage edit route is added. The
backend stays authoritative — the browser decodes and displays structured
declaration blockers without duplicating declaration or provider resolution.
[Design: §4.1, §4.3, §4.5] [User]

No UX handoff exists; interaction detail derives from the PRD, technical
design, direct user decisions, and established OSAC UI patterns. [Codebase:
.artifacts/ui-design/OSAC-8822/01-context.md]

## BareMetalInstanceType Declaration

- `CpuMemoryStep` renders a `CheckboxField` ("Hardware supports UEFI Secure
  Boot") after the memory fields, create-only; edit never renders it. [User]
- Both declaration checkboxes default to unchecked and create submits an
  explicit `true`/`false`, so legacy absence keeps defined
  unsupported/incompatible semantics without a third user choice.
  [Design: §4.2] [PRD: FR-1, FR-2, NFR-1]
- Edit initializes the stored value for a read-only type Review display and
  omits the declaration from the update object and generated update mask, so
  unrelated edits preserve the stored value. The declaration is read-only in
  this UI; the API itself allows authorized changes. [Design: §4.2]
- Type `ReviewStep`, `AdminBareMetalInstanceTypeDetailPage`, and the tenant
  `BareMetalInstanceTypeDescription` show Supported/Not supported; absence
  displays Not supported.

## DiskImage Compatibility

- `DiskImageForm` adds a `CheckboxField` ("Image is compatible with UEFI
  Secure Boot") that serializes an explicit boolean to
  `spec.uefi_secure_boot_compatible` on create.
- `DiskImageDetailPage` and the shared `DiskImageField` selection context show
  Compatible/Not compatible; absence displays Not compatible.
- No `:id/edit` route is added; the public Update endpoint remains unused by
  this increment. [User]

## BareMetalInstance Intention

- `BareMetalConfigurationStep` adds a `SelectField` ("Secure Boot") offering
  Preferred, Disabled, and Required after the type/image selectors. No option
  is disabled or hidden based on declarations — BareMetalInstances Create is
  the single declaration authority. [Design: §4.3] [PRD: FR-3]
- `getBareMetalInstanceInitialValues` always initializes `spec.secureBoot` to
  `PREFERRED`, including catalog-origin creation and catalog reinitialization.
  [Design: §4.1, IC-3] [User]
- Option descriptions state the behavioral difference (best-effort default,
  ordinary UEFI, fail-closed) without claiming verification.
- `BareMetalReviewStep` shows the selected intention. `BareMetalDetailsCard`
  adds "Secure Boot intention" and "Secure Boot provider request"
  description rows: the provider request renders Requested for `true`, Not
  requested for `false`, and Not reported when absent, and is never presented
  as observed firmware state. Legacy unspecified intention displays
  Unspecified, not Preferred. [PRD: FR-6]

## Error Handling

- A new `getBadRequestFieldViolationDescriptions(error): string[]` in
  `libs/ui-components/src/utils/error.ts` decodes every non-empty
  `google.rpc.BadRequest.field_violations[].description` from a `ConnectError`
  via `ConnectError.findDetails(BadRequestSchema)`; unrelated, absent, or
  malformed details yield an empty array. `getErrorMessage` stays unchanged
  for every caller. [PRD: FR-4, NFR-2]
- `BareMetalInstanceCreateWizard` passes the decoded descriptions to
  `OSACWizardFooter`, which renders them as an accessible list under the
  existing top-level error message. Callers that pass no details keep current
  behavior, so every other wizard and error type is unchanged.
  [Design: §4.3, §4.5, IC-5]
- The type wizard keeps its existing create/update error handling. DiskImage
  create keeps the generic inline alert for any Secure Boot-related
  `InvalidArgument`; no new field-error matcher is added.
- Provider capability resolves asynchronously after a successful Create;
  Required-mode provider rejection and later failures stay in the existing
  Conditions table, with no Secure Boot-specific attribution or retry action.
  [PRD: FR-7]

## State, Hooks, Routes, Permissions

- Three local Formik fields are added (`spec.uefiSecureBootSupported`,
  `spec.uefiSecureBootCompatible`, `spec.secureBoot`). No Context, reducer,
  or global state. Selected type/image declarations stay in existing query
  state — copying them into shared state would create a second source of
  truth.
- No new hooks: create/update/read use the existing `useCreateResource`,
  `useUpdateResource`, `useGetResource`, and `useListResource`, with standard
  service-level cache invalidation. [Codebase:
  osac-ui/libs/ui-components/src/api/use-resource.ts]
- No new routes or permission gates; existing route, session-role, and backend
  authorization remain authoritative for each surface. [User]

## Accessibility

- Fields reuse `CheckboxField`/`SelectField` with visible labels and helper
  text, native keyboard behavior, and existing focus restoration; declaration
  summaries use existing description semantics and never encode support
  through color alone.
- Detail wording says "provider request" — never "enabled", "verified", or
  "active" — so screen readers do not announce a request as observed state.
  [Design: §4.2, §4.3, IC-4, IC-5]

## API Findings

**Review date:** 2026-12-15 — 10 endpoints verified, 13 of 13 mappings
confirmed, 0 gaps (0 critical/high/medium/low).

| Surface | Endpoint | Field |
|---------|----------|-------|
| Type create (admin) | `POST /api/private/v1/bare_metal_instance_types` | `object.spec.hardware.uefi_secure_boot_supported` |
| Type detail/edit; tenant List | `GET /api/private/v1/bare_metal_instance_types/{id}`; public List | Same field, optional |
| Image create | `POST /api/fulfillment/v1/disk_images` | `object.spec.uefi_secure_boot_compatible` |
| Image detail; List | `GET /api/fulfillment/v1/disk_images/{id}`; List | Same field, optional |
| BMI create | `POST /api/fulfillment/v1/bare_metal_instances` | `object.spec.secure_boot` |
| BMI detail | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.spec.secure_boot`; `object.status.secure_boot_requested` (true/false/absent) |
| Required declaration rejection | BMI Create error | `InvalidArgument` message `INCOMPATIBLE_SECURE_BOOT_DECLARATIONS` plus `google.rpc.BadRequest.field_violations[].field/.description` |
| Asynchronous provider rejection | BMI Get status | `object.status.conditions[].status/.reason/.message` |

Vanguard 0.4.0 preserves gRPC status details through the Go proxy's
Connect-JSON transcoding, so `BadRequest` details reach `ConnectError.details`
with no proxy or backend change. [Codebase: osac-ui/proxy/bridge/connectjson.go]

Frontend prerequisites (not API gaps): a dedicated, explicitly authorized
types-update PR must advance `osac-ui/libs/types/.buf-api-version` past
`09ce83c6` (minimum BMI contract commit) and generate/export `BadRequestSchema`
from `google/rpc/error_details.proto`; generated bindings are never
hand-edited. Existing selectors consume only the first list page; no new
pagination, filtering, or sorting is required.

## Testing Strategy

Vitest + Testing Library with Connect transport overrides; deployed journeys
in `osac-ui/apps/e2e-tests/src/`.

- Type: create default and checked payloads; edit read-only display and
  update omission; detail/selection text. (`BareMetalInstanceTypeWizard.test.tsx`,
  `AdminBareMetalInstanceTypeDetailPage.test.tsx`)
- Image: create payloads and accessible labels; detail/selection text;
  generic `InvalidArgument` alert retaining entered values. (`DiskImageForm.test.tsx`,
  `DiskImageDetailPage.test.tsx`, `DiskImageField.test.tsx`)
- BMI: Preferred default for list and catalog origins; all three payload
  enums and Review display; multi-blocker decode with malformed/unrelated
  fallback; provider rejection via condition with no silent fallback to
  disabled; detail true/false/absent and legacy Unspecified.
  (`BareMetalInstanceCreateWizard.test.tsx`, `payload.test.ts`,
  `BareMetalDetails.test.tsx`, `OSACWizardFooter.test.tsx`, `error.test.ts`)
- Deployed: extend the BMaaS browser journey for a Preferred create, a
  Required declaration rejection, and a provider rejection that verifies the
  rejection stays visible in Conditions while the stored intention and
  provider request do not silently fall back to disabled; report it as blocked
  when the deployment lacks the API baseline and backend behavior rather than
  substituting mocks.
  [PRD: Verification scope]

## Acceptance Criteria Mapping

| AC | Description | Coverage |
|----|-------------|----------|
| AC-1 | Admins declare type support on create; edit/details show the stored value read-only in the UI. [PRD: FR-1] | Type wizard/detail tests |
| AC-2 | Creators declare image compatibility on create; no image update UI. [PRD: FR-2] | Image form/detail/field tests |
| AC-3 | BMI offers Preferred/Disabled/Required, defaulting to Preferred for every entry path. [PRD: FR-3] | Wizard/payload tests |
| AC-4 | Every Required declaration blocker is shown completely and actionably before allocation. [PRD: FR-4] | Multi-blocker submission-error test |
| AC-5 | Selected type/image declarations are visible without claiming verification. [PRD: FR-1, FR-2] | Selection/detail tests |
| AC-6 | BMI details show intention and provider request without implying firmware state. [PRD: FR-6] | Details tests |
| AC-7 | Provider rejection stays visible; no silent fallback to disabled. [PRD: FR-7] | Provider-rejection case asserting rejection visibility in Conditions and no fallback to disabled (unit condition rendering plus the prerequisite-gated deployed journey) |
| AC-8 | New submit errors use existing surfaces and preserve form state. [User] | Failure tests per form/wizard |

## Open Questions

1. Which approved API commit or release will be the UI binding baseline?
   `09ce83c6` is the minimum source commit containing the BMI intention and
   request-decision fields; a dedicated types-update PR must advance the pin
   and generate `google/rpc/error_details.proto` after explicit authorization.

---

## Provenance

Authored: plan @ ui-design 0.1.0 - 3bf4464, workspace feat/OSAC-8822 @ 2827047f3
Final: respond @ ui-design 0.1.0 - 3bf4464, workspace feat/OSAC-9240 @ 375f9bf2f

> Context changed between plan and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"ui-design","workflow_version":"0.1.0","ai_workflows":"3bf4464","source_repo":"375f9bf2f","source_repo_branch":"feat/OSAC-9240","commits_behind_main":0,"commits_ahead_main":2,"main_ref":"main","phases":["plan","review-api","revise","review-api","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
