# UI Design — OSAC-8822

**Story:** OSAC-8822 — UI Design - BMaaS UEFI Secure Boot Enforcement
**Date:** 2026-12-15
**Parent:** OSAC-8818 — BMaaS UEFI Secure Boot Enforcement - Bootstrap
**Feature:** OSAC-3035 — BMaaS UEFI Secure Boot Enforcement

## Summary

This design adds UEFI Secure Boot declarations to the existing
BareMetalInstanceType and DiskImage creation experiences and adds a
Preferred/Disabled/Required intention to BareMetalInstance creation. It also
exposes declarations, intention, and the provider request decision in existing
selection and detail surfaces. Cloud Provider Admins manage type declarations;
existing DiskImage creators declare image compatibility; Tenant Admins and
Tenant Users choose instance intention. [PRD: FR-1, FR-2, FR-3, FR-6] [User]

The implementation extends existing Formik forms, PatternFly fields, resource
hooks, detail cards, and error surfaces. It adds no new state framework, custom
API hook, or route. The BareMetalInstanceType declaration is entered only on
create; its existing edit wizard preserves the stored value and shows it
read-only on Review. DiskImage update is not added because the current UI has no
edit path and the user selected creation plus error handling as the increment's
goal. Backend validation remains authoritative: the browser decodes and displays
all structured declaration blockers without duplicating declaration or provider
resolution. [Design: §4.1, §4.3, §4.5, IC-1–IC-5] [User] [Codebase:
osac-ui/UI-ARCHITECTURE.md]

No UX handoff exists. Interaction detail is derived from the PRD, technical
design, direct user decisions, and established OSAC UI patterns. [Codebase:
.artifacts/ui-design/OSAC-8822/01-context.md]

## Component Architecture

### Component Tree

```mermaid
graph TD
    BMITForm[BareMetalInstanceTypeForm — modified]
    BMITForm --> CpuMemoryStep[CpuMemoryStep — modified]
    CpuMemoryStep --> DeclarationCheckboxA[CheckboxField — reused]
    BMITForm --> BMITReview[ReviewStep — modified]
    BMITForm --> WizardErrorsA[OSACWizardFooter — reused]
    BMITDetail[AdminBareMetalInstanceTypeDetailPage — modified]
    TypeSelection[BareMetalInstanceTypeDescription — modified]

    DiskCreate[DiskImageCreatePage — reused]
    DiskCreate --> DiskForm[DiskImageForm — modified]
    DiskForm --> DeclarationCheckboxB[CheckboxField — reused]
    DiskForm --> DiskCreateError[PatternFly Alert — reused]
    DiskDetail[DiskImageDetailPage — modified]
    ImageSelection[DiskImageField — modified]

    BMIWizard[BareMetalInstanceCreateWizard — modified]
    BMIWizard --> ConfigStep[BareMetalConfigurationStep — modified]
    ConfigStep --> TypeSelection
    ConfigStep --> ImageSelection
    ConfigStep --> IntentionSelect[SelectField — reused]
    BMIWizard --> BMIReview[BareMetalReviewStep — modified]
    BMIWizard --> WizardErrorsB[OSACWizardFooter — reused]
    BMIDetail[BareMetalDetailsCard — modified]
```

The three resource flows remain independent and communicate only through the
existing Fulfillment API. Type and image forms author declarations. The BMI
wizard reads the selected resources through existing selectors, accepts the
intention, and submits all inputs to the server for authoritative resolution.
No client-side policy object is introduced. [Design: §4.1–§4.3] [Codebase:
osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/BareMetalConfigurationStep.tsx]

### New Components

None. Existing components already provide the required page, wizard, checkbox,
select, detail, and error boundaries. Creating a Secure Boot-specific wrapper
would duplicate `CheckboxField`, `SelectField`, or description-list markup
without adding a separate behavior contract. [User] [Codebase:
osac-ui/libs/ui-components/src/components/Form/CheckboxField.tsx]

### Modified Utility

`getBadRequestFieldViolationDescriptions(error): string[]` is added to
`osac-ui/libs/ui-components/src/utils/error.ts`. It returns every non-empty
`google.rpc.BadRequest.field_violations[].description` decoded from a
`ConnectError` and returns an empty array for unrelated, absent, or malformed
details. `getErrorMessage` itself remains unchanged, preserving existing error
copy for all callers. The decoder uses generated `BadRequestSchema` exported by
`@osac/types` after the dedicated types-update prerequisite.

### Reused Components

| Component | Location | Usage | Changes Needed |
|-----------|----------|-------|----------------|
| `BareMetalInstanceTypeForm` | `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/CreatePage/BareMetalInstanceTypeWizard.tsx` | Existing type create/edit wizard and submit errors | Include the declaration in create payloads. On edit, initialize it for read-only Review but omit it from the update payload and generated update mask. |
| `CpuMemoryStep` | `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/CreatePage/steps/CpuMemoryStep.tsx` | Create-only hardware declaration entry | Add the support checkbox after memory fields only when `isEdit` is false, with informative-declaration helper text. |
| `ReviewStep` | `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/CreatePage/steps/ReviewStep.tsx` | Type create/edit review | Add “UEFI Secure Boot support” with Supported/Not supported; it is read-only during edit. |
| `AdminBareMetalInstanceTypeDetailPage` | `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/AdminBareMetalInstanceTypeDetailPage.tsx` | Admin declaration visibility | Add the declaration to the Hardware card. |
| `BareMetalInstanceTypeDescription` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/fields/BareMetalInstanceTypeDescription.tsx` | Tenant type-selection context | Show Supported/Not supported in the existing hardware description. |
| `DiskImageForm` | `osac-ui/libs/ui-components/src/components/DiskImage/DiskImageForm.tsx` | DiskImage creation and submit errors | Add the compatibility checkbox and payload field; do not add an error parser. |
| `DiskImageDetailPage` | `osac-ui/libs/ui-components/src/components/DiskImage/DiskImageDetailPage.tsx` | Image compatibility visibility | Add Compatible/Not compatible to the existing description list. |
| `DiskImageField` | `osac-ui/libs/ui-components/src/components/ProvisioningWizard/fields/DiskImageField.tsx` | Tenant image-selection context | Display compatibility for the selected image using its existing Get result. |
| `BareMetalInstanceCreateWizard` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/BareMetalInstanceCreateWizard.tsx` | Instance create and server error display | Submit the intention; decode structured declaration blockers for the existing footer alert. |
| `BareMetalConfigurationStep` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/BareMetalConfigurationStep.tsx` | Type, image, and intention selection | Add the intention selector after type/image. |
| `BareMetalReviewStep` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/BareMetalReviewStep.tsx` | Instance review | Add the selected intention. |
| `BareMetalDetailsCard` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/BareMetalDetailsCard.tsx` | Intention and request-decision visibility | Add intention and provider-request rows. |
| `CheckboxField` | `osac-ui/libs/ui-components/src/components/Form/CheckboxField.tsx` | Boolean declarations | Reuse as-is with feature-specific labels and helper text. |
| `SelectField` | `osac-ui/libs/ui-components/src/components/Form/SelectField.tsx` | Three-value BMI intention | Reuse as-is with enum-valued options and descriptions. |
| `OSACWizardFooter` | `osac-ui/libs/ui-components/src/components/Wizard/OSACWizardFooter.tsx` | Type/BMI submit errors | Add optional error-detail strings rendered as an accessible list below the existing error message; retain current behavior for callers without details. |

## Hook Design

### New Hooks

None. All reads and mutations use existing resource hooks. The design does not
perform a client-side compatibility lookup beyond resources the selectors
already load. [Codebase: osac-ui/libs/ui-components/src/api/use-resource.ts]

### Reused Hooks

| Hook | Location | Usage in This Feature |
|------|----------|-----------------------|
| `useCreateResource` | `osac-ui/libs/ui-components/src/api/use-resource.ts` | Submit type, image, and BMI create requests and expose mutation errors. |
| `useUpdateResource` | `osac-ui/libs/ui-components/src/api/use-resource.ts` | Preserve the existing BareMetalInstanceType edit flow while its payload excludes the create-only declaration. |
| `useGetResource` | `osac-ui/libs/ui-components/src/api/use-resource.ts` | Load type, image, and BMI detail data; load the selected DiskImage in `DiskImageField`. |
| `useListResource` | `osac-ui/libs/ui-components/src/api/use-resource.ts` | Preserve existing resource-selector and tenant-list behavior. |
| `useHydrateBareMetalCpuArchitectureFields` | `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/useHydrateBareMetalCpuArchitectureFields.ts` | Preserve existing catalog-origin type/image hydration; no Secure Boot policy logic is added. |

Standard service-level query invalidation after create/update is sufficient. No
new cache key, stale-time override, or cross-service invalidation is required.

## State Management

### State Decisions

| State | Scope | Location | Justification |
|-------|-------|----------|---------------|
| `spec.uefiSecureBootSupported: boolean` | Local Formik | `BareMetalInstanceTypeFormValues` in `CreatePage/values.ts` | Editable and mapped to `spec.hardware.uefiSecureBootSupported` on create. Initialized from the resource for read-only edit Review but omitted from edit serialization. |
| `spec.uefiSecureBootCompatible: boolean` | Local Formik | `DiskImageFormValues` in `DiskImage/values.ts` | Used only during DiskImage create and mapped directly to the API field. |
| `spec.secureBoot: BareMetalInstanceSecureBootIntention` | Local Formik | `BareMetalInstanceWizardValues` in `CreateWizard/fields.ts` | Immutable create input used by Configuration, Review, and payload construction. |
| Selected type/image declarations | Existing query/resource state | `BareMetalInstanceTypeDescription` and `DiskImageField` | The selected resources already contain the declaration; copying them into global or shared state would create a second source of truth. |
| Provider request decision | Existing query state | `BareMetalDetailsCard` | Read from the fetched BMI status and never edited in the browser. |

Type and image declaration checkboxes initialize `false` when the optional API
field is absent and create submissions send explicit `true` or `false`; this
preserves the defined unsupported/incompatible semantics without presenting a
third user choice. Type edit never renders the checkbox and omits the declaration
from both the update object and update mask, preserving the immutable stored
value. [Design: §4.2, §4.3] [PRD: FR-1, FR-2, NFR-1] [User]

`getBareMetalInstanceInitialValues` always initializes `spec.secureBoot` to
`PREFERRED`, including after a catalog selection reinitializes Formik. The
catalog item does not govern this field. [Design: §4.1, IC-3] [User]

### New State Structures

None. No Context, reducer, Redux slice, or other shared/global state is added.

### State Unchanged

Session roles, enabled services, project filters, catalog field locks, resource
query caches, and wizard navigation state are unchanged. Declaration updates do
not mutate existing BMI form or detail state; the API guarantees that existing
instances retain their creation-time policy. [Design: §4.1, §4.3]

## Route Structure

### New Routes

None. [User]

### Route Configuration

No route file changes are required. The feature uses:

- `/admin/infrastructure/baremetal-instance-types/create`
- `/admin/infrastructure/baremetal-instance-types/:id/edit`
- `/admin/infrastructure/baremetal-instance-types/:id`
- `/admin/infrastructure/disk-images/create`
- `/admin/infrastructure/disk-images/:id`
- `/bare-metal/create`
- `/bare-metal/:id`

Existing `ShellRoute`, service, session-role, and backend permission behavior
remain authoritative. There is no new lazy-loading boundary or route-specific
error boundary. [Codebase: osac-ui/apps/app-frontend/src/shell/AppShell.tsx]

### Routes Unchanged

`DiskImageRoutes.tsx` remains index/create/detail only. No `:id/edit` route is
introduced. The DiskImage API Update method remains available outside this UI
increment. [User] [Codebase:
osac-ui/apps/app-frontend/src/shell/DiskImageRoutes.tsx]

## Data Flow Mapping

Because no UX handoff exists, this mapping derives data needs from PRD FR-1
through FR-7, design IC-1 through IC-5, and the approved interaction design.

### Resolved Data Sources

| UI Element | Data Needed | Source Type | API Endpoint | Response/Request Field | Notes |
|------------|-------------|-------------|--------------|------------------------|-------|
| Type support checkbox on create | Admin declaration | User input | `POST /api/private/v1/bare_metal_instance_types` | `object.spec.hardware.uefi_secure_boot_supported` | Create accepts absent, explicit `true`, and explicit `false`. The UI sends an explicit boolean. |
| Type edit review/detail/selection text | Stored declaration | API | `GET /api/private/v1/bare_metal_instance_types/{id}` or public type Get/List | `object.spec.hardware.uefi_secure_boot_supported` | Absence displays Not supported. Edit shows the stored value read-only and does not submit it. |
| Image compatibility checkbox | Creator declaration | User input | `POST /api/fulfillment/v1/disk_images` | `object.spec.uefi_secure_boot_compatible` | Create only in this UI increment; explicit boolean. |
| Image detail/selection text | Stored declaration | API | `GET /api/fulfillment/v1/disk_images/{id}` or DiskImages List | `object.spec.uefi_secure_boot_compatible` | Absence displays Not compatible. |
| BMI intention selector | Tenant intention | User input | `POST /api/fulfillment/v1/bare_metal_instances` | `object.spec.secure_boot` | Preferred is initial value; enum is immutable. |
| BMI review intention | Current form selection | Computed | — | `values.spec.secureBoot` | Enum-to-label map is local presentation logic. |
| BMI detail intention | Stored intention | API | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.spec.secure_boot` | Legacy unspecified displays Unspecified, not Preferred. |
| Provider request decision | Persisted request decision | API | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.status.secure_boot_requested` | `true` = Requested; `false` = Not requested; absent = Not reported. |
| Required declaration rejection | All declaration blockers and corrector roles | API error | BareMetalInstances Create | Connect `InvalidArgument` top-level message plus `google.rpc.BadRequest.field_violations[]` | The top-level message is only `INCOMPATIBLE_SECURE_BOOT_DECLARATIONS`. Existing `getErrorMessage` does not decode the structured blocker descriptions, so they are not available “for free” in `OSACWizardFooter`. |
| Required provider rejection | Provider cannot enforce Required | API status | BareMetalInstances Get | `object.status.conditions[].reason`, `.message`, and `.status` | **Corrected from plan:** Create succeeds after declaration resolution. BMFO rejects asynchronously during allocation, and Fulfillment projects the curated failure through the existing Conditions table. |
| Image create rejection | Server validation message | API error | DiskImages Create | Connect error message | New Secure Boot-related errors use the existing generic inline alert; no new regex matcher. |
| Post-create provider failure | Existing provisioning condition | API | BareMetalInstances Get | `object.status.conditions` | Existing Conditions table remains the failure surface; no Secure Boot-specific attribution is added. |

## Persona-Aware Decomposition

### Shared Components

- `DiskImageForm` and `DiskImageDetailPage` serve Cloud Provider Admin, Tenant
  Admin, and Tenant User sessions according to existing API permissions. The
  provider-admin-only Scope field remains unchanged. [PRD: FR-2]
- Type/image declaration text uses the same Supported/Not supported and
  Compatible/Not compatible wording wherever the resource is visible. [PRD:
  FR-1, FR-2]
- BMI intention and provider-request labels use one enum/boolean formatting map
  for tenant-admin and tenant-user views. [PRD: FR-3, FR-6]

### Persona-Specific Components

| Component | Persona | Condition | Source |
|-----------|---------|-----------|--------|
| `BareMetalInstanceTypeForm` declaration checkbox | Cloud Provider Admin | Existing access to the private type create route and method; edit is read-only | [PRD: FR-1] [User] |
| `DiskImageForm` compatibility checkbox | Cloud Provider Admin, Tenant Admin, Tenant User | Existing permission to create the selected image scope | [PRD: FR-2] [Design: §4.5] |
| `BareMetalConfigurationStep` intention selector | Tenant Admin, Tenant User | Existing access to `/bare-metal/create` | [PRD: FR-3] |
| `BareMetalDetailsCard` request decision | Tenant Admin, Tenant User | Existing permission to Get the BMI | [PRD: FR-6] |

### Permission Gates

| Action/Element | Permission | Implementation | Source |
|----------------|------------|----------------|--------|
| Create type declaration | Existing private BareMetalInstanceTypes create authorization | Existing route and backend check; no new role branch | [Design: §4.5] [User] |
| Create image declaration | Existing DiskImages create authorization | Existing create form and backend check | [Design: §4.5] |
| Choose BMI intention | Existing BareMetalInstances create authorization | Existing non-provider-admin route and backend check | [Design: §4.5] |
| Read declaration/intention/decision | Existing resource visibility | Render only data returned by existing Get/List calls | [Design: §4.5] |

No portal or slot-based rendering is involved.

## Accessibility Implementation

Detailed interaction-level UX specifications were not available from a handoff.
The implementation follows OSAC's PatternFly and accessible-form conventions.

### ARIA Roles and Labels

| Component | ARIA Role | Labels | Notes |
|-----------|-----------|--------|-------|
| Type declaration `CheckboxField` | Native checkbox | “Hardware supports UEFI Secure Boot” | Helper text is associated through `FormFieldHelper`. |
| Image declaration `CheckboxField` | Native checkbox | “Image is compatible with UEFI Secure Boot” | Label states that this is a creator declaration. |
| BMI `SelectField` | PatternFly select/listbox | “Secure Boot” | Options contain visible labels and descriptions; validation/helper text is associated with the toggle. |
| Type/image declaration summaries | Existing card/description semantics | Visible term and value | Do not encode support only through color or icon. |
| BMI detail rows | Existing description-list semantics | “Secure Boot intention” and “Secure Boot provider request” | Term wording prevents the request boolean from being announced as observed state. |
| Submit errors | PatternFly inline alert | Existing failure title, backend message, and optional blocker-description list | Preserve existing async error announcement behavior and expose every structured blocker as list text. |

### Keyboard Navigation

| Interaction | Keys | Component | Behavior |
|------------|------|-----------|----------|
| Toggle declaration | Space | `CheckboxField` | Toggles the Formik boolean. |
| Open/choose intention | Enter/Space, arrows, Enter | `SelectField` | Uses PatternFly selection behavior and closes after selection. |
| Close intention menu | Escape | `SelectField` | Closes the menu and restores focus to the toggle. |
| Move through wizard | Tab, Enter/Space | Existing wizard/footer | Existing required-step and validation behavior remains unchanged. |

### Focus Management

| Trigger | Focus Target | Method |
|---------|-------------|--------|
| Intention menu closes with Escape | Secure Boot select toggle | Existing `SelectField` DOM focus restoration. |
| Submit fails | Current wizard step or form | Keep the current route and Formik values; existing alert/footer is rendered in place. |
| Successful create/edit | Destination page/list | Existing `useNavigate` behavior. |

### Screen Reader Considerations

Option descriptions state the behavioral difference between Preferred,
Disabled, and Required. Required-mode declaration errors render the top-level
message followed by every decoded hardware and image blocker, so corrector roles
are announced without relying on visual styling. Detail copy says “provider
request” and never “enabled,” “verified,” or “active.”
[Design: §4.2, §4.3, IC-4, IC-5]

## Error Handling

### Type Create/Edit

`BareMetalInstanceTypeForm` continues passing `createError` or `updateError` to
`OSACWizardFooter`. The checkbox appears only on create and has no client-invalid
value because it is always boolean. Edit initializes the declaration for Review
but omits it from `toRequestBody` and the generated update mask; unrelated edits
therefore preserve the immutable declaration. Server rejection stays on the
wizard and preserves entered values.
[Codebase:
osac-ui/libs/ui-components/src/components/BareMetalInstanceType/CreatePage/BareMetalInstanceTypeWizard.tsx]

### DiskImage Create

Client validation remains limited to existing required fields. The compatibility
checkbox always supplies a boolean. A Secure Boot-related Connect error is not
added to `FIELD_ERROR_MATCHERS`; it falls through to the existing “Failed to save
disk image” inline alert and displays `getErrorMessage(error)` verbatim. Existing
source-reference and architecture behavior is not changed by this feature.
[Codebase:
osac-ui/libs/ui-components/src/components/DiskImage/DiskImageForm.tsx]

### BareMetalInstance Create

The browser does not reject Required based on copied declaration state, disable
resources, or predict provider support. BareMetalInstances Create remains the
single declaration authority. When it returns
`INCOMPATIBLE_SECURE_BOOT_DECLARATIONS`, a focused error utility decodes every
`google.rpc.BadRequest.field_violations[].description`; `OSACWizardFooter`
renders those descriptions as an accessible list under the top-level message.
The utility uses `ConnectError.findDetails(BadRequestSchema)`. The dedicated
types-update prerequisite must generate `google/rpc/error_details.proto` through
the existing Buf toolchain and export `BadRequestSchema`; generated code is not
hand-edited.
Unknown or undecodable error details fall back to the existing
`getErrorMessage` behavior. This exposes hardware and image blockers together
without duplicating backend resolution. [PRD: FR-4, NFR-2] [Design: §4.3, §4.5,
IC-5]

Provider capability is resolved asynchronously after successful Create.
Required-mode provider rejection and later provisioning failures continue
through the existing BMI Conditions table. This feature does not add automatic
hardware-versus-image attribution or a Secure Boot-specific retry action. [PRD:
FR-7] [Design: §4.5]

## Testing Strategy

### Component Tests

#### BareMetalInstanceType create, read-only edit, and detail
- **Test files:**
  - `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/CreatePage/BareMetalInstanceTypeWizard.test.tsx`
  - `osac-ui/libs/ui-components/src/components/BareMetalInstanceType/AdminBareMetalInstanceTypeDetailPage.test.tsx`
- **Test pattern:** Vitest + Testing Library + Connect transport overrides.
- **What to test:**
  - Create defaults the checkbox to unchecked and sends explicit `false`.
  - Checked create sends `true` and Review displays Supported.
  - Edit does not render the declaration checkbox, shows the stored declaration
    read-only on Review, and excludes it from the update object and mask.
  - An unrelated edit preserves explicit true, explicit false, and legacy
    absence without an immutability rejection.
  - Legacy absence initializes unchecked and details display Not supported.
  - Create/update backend messages remain visible in the wizard footer.

#### DiskImage create, detail, and selection
- **Test files:**
  - `osac-ui/libs/ui-components/src/components/DiskImage/DiskImageForm.test.tsx`
  - `osac-ui/libs/ui-components/src/components/DiskImage/DiskImageDetailPage.test.tsx`
  - `osac-ui/libs/ui-components/src/components/ProvisioningWizard/fields/DiskImageField.test.tsx`
- **Test pattern:** Vitest + Testing Library + generated Connect fixtures.
- **What to test:**
  - Unchecked create sends explicit `false`; checked create sends `true`.
  - The checkbox has its accessible label and declaration helper text.
  - Detail and selected-image context render Compatible, Not compatible, and
    legacy absence as Not compatible.
  - A Secure Boot-related `InvalidArgument` appears in the generic inline alert,
    retains entered values, and is not converted to a client field error.

#### BareMetalInstance create and detail
- **Test files:**
  - `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/BareMetalInstanceCreateWizard.test.tsx`
  - `osac-ui/libs/ui-components/src/components/BareMetalInstance/CreateWizard/payload.test.ts`
  - `osac-ui/libs/ui-components/src/components/BareMetalInstance/BareMetalDetails.test.tsx`
  - `osac-ui/libs/ui-components/src/components/Wizard/OSACWizardFooter.test.tsx`
  - `osac-ui/libs/ui-components/src/utils/error.test.ts`
- **Test pattern:** Vitest + Testing Library + API fixtures/transport overrides.
- **What to test:**
  - Preferred is selected initially for list-origin and catalog-origin creation.
  - Catalog changes/reinitialization preserve the Preferred default rather than
    resetting to Unspecified.
  - Preferred, Disabled, and Required produce the corresponding generated enum
    in the create payload and display correctly on Review.
  - Option descriptions communicate default/best-effort, ordinary UEFI, and
    fail-closed semantics.
  - A declaration rejection containing both hardware and image blockers shows
    both decoded descriptions in the footer and does not navigate away.
  - Malformed or unrelated error details retain the existing top-level fallback.
  - A provider-capability rejection is rendered from the asynchronous BMI
    condition, not as a create error.
  - Details distinguish Requested, Not requested, and Not reported and label the
    value as a provider request.
  - Legacy Unspecified intention displays Unspecified rather than Preferred.

### Hook Tests

No new hooks are introduced. Existing resource-hook tests remain unchanged.

### Integration Tests

- **Scope:** Existing component-level form/wizard tests cover UI-to-Connect
  request construction and error presentation. Add or extend the deployed BMaaS
  browser journey to cover a Preferred create and a Required declaration
  rejection. The execution environment must deploy the API baseline and backend
  behavior named by `/review-api`; report the journey as blocked rather than
  replacing it with mocks when those prerequisites are absent. [PRD:
  Verification scope]
- **Harness:** `osac-ui/apps/e2e-tests/src/` using existing page helpers and
  locators; do not use `apps/playwright/scratch/` as persisted coverage.

### Coverage Goals

Behavioral coverage demonstrates each create-time declaration value, all three
intentions, both BMI entry origins, immutable type preservation during unrelated
edit, read-only visibility, optional status states, and the complete user-visible
error paths. Tests assert request
payloads and accessible behavior rather than implementation-only string
presence.

## Acceptance Criteria Mapping

The Jira task contains no numbered product ACs. These traceable criteria are
derived directly from the approved user scope and published PRD requirements.

| AC | Description | Components | Hooks | Test Coverage |
|----|-------------|------------|-------|---------------|
| AC-1 | Provider admins can declare type support on create and inspect the immutable stored value during edit and on details. [PRD: FR-1] [User] | `BareMetalInstanceTypeForm`, `CpuMemoryStep`, type `ReviewStep`, `AdminBareMetalInstanceTypeDetailPage` | `useCreateResource`, `useUpdateResource`, `useGetResource` | Type wizard/detail tests |
| AC-2 | Image creators can declare compatibility on create and inspect it; no new image update UI is added. [PRD: FR-2] [User] | `DiskImageForm`, `DiskImageDetailPage`, `DiskImageField` | `useCreateResource`, `useGetResource` | DiskImage form/detail/field tests |
| AC-3 | BMI creation offers Preferred, Disabled, and Required with Preferred defaulting for list and catalog origins. [PRD: FR-3] [User] | `BareMetalConfigurationStep`, `SelectField`, `BareMetalReviewStep` | `useCreateResource` | BMI wizard/payload tests |
| AC-4 | Required declaration blockers are shown completely and actionably before allocation. [PRD: FR-4] | `BareMetalInstanceCreateWizard`, `OSACWizardFooter` | `useCreateResource` | Multi-blocker submission-error test |
| AC-5 | Visible type/image declarations help users understand the selected resources without claiming verification. [PRD: FR-1, FR-2] | `BareMetalInstanceTypeDescription`, `DiskImageField`, detail pages | `useGetResource` | Selection/detail tests |
| AC-6 | BMI details expose intention and optional provider request without presenting observed firmware state. [PRD: FR-6] | `BareMetalDetailsCard` | `useGetResource` | BMI details tests for true/false/absence |
| AC-7 | Provider rejection and post-create provider failure do not silently fall back to disabled. [PRD: FR-7] | Existing `ResourceConditionsTable` | `useGetResource` | Condition rendering test and the prerequisite-gated deployed BMaaS journey |
| AC-8 | All newly encountered submit errors use existing visible error surfaces and preserve form state. [User] | Type/BMI wizard footers, DiskImage inline alert | Existing mutation hooks | Failure tests in each affected form/wizard |

Every criterion maps to at least one existing component and test location.

## API Findings

**Review date:** 2026-12-15
**Endpoints verified:** 10
**Mappings confirmed:** 13 of 13
**Gaps identified:** 0

### Verified Endpoint Mappings

| UI Element | Data Needed | Endpoint | Response/Request Field | Verified |
|------------|-------------|----------|------------------------|----------|
| Type create checkbox | Hardware-support declaration | `POST /api/private/v1/bare_metal_instance_types` | `object.spec.hardware.uefi_secure_boot_supported` | Yes — private Create persists absent, `true`, or `false`. |
| Type review | Current declaration | Client-local Formik state | `values.spec.uefiSecureBootSupported` | Yes — no API read is needed. |
| Admin type detail/edit initialization | Stored immutable declaration | `GET /api/private/v1/bare_metal_instance_types/{id}` | `object.spec.hardware.uefi_secure_boot_supported` | Yes — edit uses the value for read-only Review and omits it from Update. |
| Tenant type selection context | Viewable type declaration | `GET /api/fulfillment/v1/bare_metal_instance_types` | `items[].spec.hardware.uefi_secure_boot_supported` | Yes — the public wrapper maps the private field and preserves optional presence. |
| Image create checkbox | Compatibility declaration | `POST /api/fulfillment/v1/disk_images` | `object.spec.uefi_secure_boot_compatible` | Yes — public Create maps and persists the optional bool. |
| Image detail | Stored compatibility declaration | `GET /api/fulfillment/v1/disk_images/{id}` | `object.spec.uefi_secure_boot_compatible` | Yes. |
| Image selection context | Viewable image declaration | `GET /api/fulfillment/v1/disk_images`; initial catalog value via `GET /api/fulfillment/v1/disk_images/{id}` | `items[].spec.uefi_secure_boot_compatible`; `object.spec.uefi_secure_boot_compatible` | Yes — existing selector filtering and Get hydration both return the field. |
| BMI intention selector | Immutable create intention | `POST /api/fulfillment/v1/bare_metal_instances` | `object.spec.secure_boot` | Yes — unspecified is canonicalized and stored as Preferred; the UI sends an explicit enum value. |
| BMI review | Current intention | Client-local Formik state | `values.spec.secureBoot` | Yes — no API read is needed. |
| BMI detail intention | Stored canonical intention | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.spec.secure_boot` | Yes — the public mapper exposes it. |
| BMI provider request decision | Persisted provider decision | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.status.secure_boot_requested` | Yes — optional `true`, `false`, or absent; controller synchronization preserves the distinction. |
| Required declaration rejection | Every type/image blocker | `POST /api/fulfillment/v1/bare_metal_instances` error | `InvalidArgument` message `INCOMPATIBLE_SECURE_BOOT_DECLARATIONS`; `google.rpc.BadRequest.field_violations[].field` and `.description` | Yes — all blockers are returned in hardware-then-image order. Vanguard preserves the gRPC status details in the Connect response; the browser must decode them to display the descriptions. |
| Required provider rejection | Asynchronous provider admission failure | `GET /api/fulfillment/v1/bare_metal_instances/{id}` | `object.status.conditions[].status`, `.reason`, and `.message` | Yes — corrected from the plan's synchronous Create-error assumption. The existing Conditions table already renders these fields. |

The public DiskImages and BareMetalInstances handlers copy public input to the
private API and map private responses back to the public schema. The public
BareMetalInstanceTypes handler exposes read-only List/Get and maps the private
declaration. Private BMI creation resolves locked type/image references, checks
both declarations, stores the canonical intention and private policy, and only
then creates the instance. [Codebase:
fulfillment-service/internal/servers/baremetal_instances_server.go] [Codebase:
fulfillment-service/internal/servers/private_baremetal_instances_server.go]

The browser proxy uses Vanguard 0.4.0 to transcode Connect JSON to native gRPC.
Its gRPC reader decodes `grpc-status-details-bin` into Connect error details, and
its Connect writer emits each detail's type and base64-encoded bytes. The
`google.rpc.BadRequest` payload therefore reaches `ConnectError.details` without
requiring a proxy change. [Codebase: osac-ui/proxy/bridge/connectjson.go]

### Pagination, Filtering, and Sorting

| Endpoint | Pagination | Filtering | Sorting | Notes |
|----------|------------|-----------|---------|-------|
| `GET /api/fulfillment/v1/bare_metal_instance_types` | Offset/limit with `size` and `total` | CEL `filter` | `order` expression | Existing selector currently consumes the first page through `useListResource`; no new feature-specific list behavior is required. |
| `GET /api/fulfillment/v1/disk_images` | Offset/limit with `size` and `total` | CEL `filter`; selector already applies lifecycle and guest-OS filters | `order` expression | Declaration display does not require a new filter or sort. |
| Type, image, and BMI Get/Create/Update operations | Not applicable | Not applicable | Not applicable | Resource ID or request object determines the operation. |

No pagination, filtering, sorting, shape, or permission gap affects the planned
declaration and intention fields.

### API Gaps

None for the approved UI scope. BareMetalInstanceType declaration mutation is
intentionally out of scope: the UI authors it on create, reads it on edit and
detail, and excludes it from Update.

### Frontend Integration Requirements (Not API Gaps)

1. **Generated UI baseline:** `osac-ui/libs/types/.buf-api-version` is pinned to
   `f9ef4e70b26a0f4bfaf6173d1de9c6b3774ba277`. That baseline already contains
   both declaration fields, but it predates BMI `spec.secure_boot`,
   `BareMetalInstanceSecureBootIntention`, and
   `status.secure_boot_requested`. The minimum source commit containing the BMI
   contract is `09ce83c6edbe4ce3f419296e4f42ca8330978510`. An explicitly authorized,
   dedicated types-update PR must advance the pin to that commit or a later
   approved baseline and run `pnpm gen-types`; generated bindings must not be
   hand-edited. The BMI UI remains compile-blocked until that PR lands.
2. **Structured blocker display:** the API already returns every declaration
   blocker in `google.rpc.BadRequest.field_violations`. The existing
   `getErrorMessage` utility reads only `ConnectError.rawMessage`, so the current
   footer would show only `INCOMPATIBLE_SECURE_BOOT_DECLARATIONS`. The feature UI
   must decode the BadRequest details with
   `ConnectError.findDetails(BadRequestSchema)` and render each violation
   description in the existing submit-error alert. The dedicated types-update
   prerequisite must generate and export `BadRequestSchema` from
   `google/rpc/error_details.proto` through the existing Buf toolchain. Add the
   focused decoder beside the shared error utilities and an optional detail-list
   input on `OSACWizardFooter`; preserve the current fallback for all other
   errors. Vanguard 0.4.0 already preserves the upstream gRPC detail type and
   bytes in the Connect response, so this requires no proxy or backend change.
   This is frontend error handling, not a backend API gap.
3. **Provider rejection timing:** provider capability is resolved
   asynchronously by BMFO after Fulfillment Create succeeds. Required-mode
   provider rejection therefore appears in BMI status conditions, not as a
   Create mutation error. The existing Conditions table is the correct surface.
4. **DiskImage update:** the public Update endpoint supports changing
   `spec.uefi_secure_boot_compatible`, including explicit `false`, and preserves
   the value when the mask omits it. No UI edit route is added because the user
   explicitly scoped this increment to DiskImage creation and error handling.
5. **BareMetalInstanceType update:** the private Update endpoint rejects changed
   hardware declarations because `spec.hardware` is immutable. This matches the
   user-approved create-only UI: edit omits the field from its update object and
   mask while retaining read-only visibility.

### Summary

- **Total data needs reviewed:** 13
- **Confirmed mappings:** 13
- **Gaps by severity:** 0 critical, 0 high, 0 medium, 0 low
- **Gaps by category:** 0 data, field, state, pagination, filtering, sorting,
  shape, or permission
- **Implementation readiness:** The create and read-only declaration flows are
  API-ready. The BMI UI is blocked on the separately authorized generated-types
  baseline update. Error handling requires the planned frontend detail decoder;
  provider rejection uses the existing asynchronous Conditions table. No backend
  API gap blocks the revised UI scope.

## Open Questions

1. **Which approved API commit or release will be the UI binding baseline?**
   - **Source:** The current pin predates the BMI intention and request-decision fields; `09ce83c6edbe4ce3f419296e4f42ca8330978510` is the minimum source commit that contains them.
   - **Impact:** Determines when BMI form, payload, fixture, detail, and structured `BadRequest` decoding work can compile.
   - **Default:** Use `09ce83c6` or a later approved baseline in a dedicated types-update PR after explicit authorization; generate `google/rpc/error_details.proto` in that PR and never hand-edit generated bindings.

---

## Provenance

Authored: review-api @ ui-design 0.1.0 - 3bf4464, workspace feat/OSAC-8822 @ 2827047f3
Phases: plan, review-api, revise, review-api

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"ui-design","workflow_version":"0.1.0","ai_workflows":"3bf4464","source_repo":"2827047f3","source_repo_branch":"feat/OSAC-8822","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["plan","review-api","revise","review-api"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
