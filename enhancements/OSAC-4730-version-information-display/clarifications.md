# Clarification Log — OSAC-4730

## Status

- Rounds completed: 3
- Open gaps: 0
- Exit criteria met: Yes

## Current-State Findings

- The fulfillment-service has a shared version value. It defaults to
  `unknown`, can read the Go build revision, and is injected explicitly during
  the container build.
- The fulfillment-service container build uses the supplied version to stamp
  both the service and the `osac` CLI binaries. The CLI already has a
  `version` command that prints the client/service version currently embedded
  in the binary.
- The service binary also has a version command for local/service operation.
- The inspected public API and UI paths do not currently provide a
  user-facing inventory of all deployed component versions.
- The UI container currently publishes a version as an OCI image label, but
  the frontend package metadata is `0.0.0`; a runtime-visible frontend version
  source is therefore not yet established.
- The UI already recognizes these role categories: cloud provider admin,
  tenant IdP manager, tenant admin, and tenant user. The current requirement
  is to display versions for all OSAC components while applying persona- and
  role-aware visibility or access restrictions.

## Round 1 — Current implementation, component inventory, and visibility

The existing implementation means the feature can likely reuse the
fulfillment-service’s version value and build injection rather than introduce
an unrelated versioning mechanism. The remaining questions define the
user-facing behavior and security boundary.

### R1.Q1: Component inventory

You stated that all component versions should be shown. Which deployed
components are in the required inventory for the initial release? Should this
include fulfillment-service, osac-ui, osac-operator, osac-aap,
bare-metal-fulfillment-operator, osac-csi-driver, osac-metering, and the
installer/chart release, or a different list? Should the inventory support
components that are not installed in a particular deployment?

#### Answer

The initial inventory is the set of runtime component entries listed in the
Component and service-tier inventory below. Shared APIs, packaging, and
service tiers are not separate inventory entries. The list defines what may be
represented; deployed workloads and available version values determine what
appears in a particular deployment.

#### Impact

Defines the component rows, completeness criteria, and behavior for absent or
optional components.

#### Decision (D1)

The feature covers the initial runtime component inventory listed below.
Runtime inclusion is determined by deployment state and available version
values. Service-tier settings can affect which workloads are deployed, but a
service tier is never a version entry.

---

### R1.Q2: Persona-aware UI visibility

The UI has cloud provider admin, tenant IdP manager, tenant admin, and tenant
user roles. Should every authenticated role see the same complete component
inventory, or should visibility vary by role? A proposed policy is:

- Tenant users and tenant admins see the frontend and public-facing service
  versions needed for support and bug reports.
- Tenant IdP managers follow the tenant-admin visibility unless a separate
  operational need is identified.
- Cloud provider admins and cloud infrastructure admins see the complete
  component inventory.

Should tenant admins see the complete inventory, the public-facing subset, or
another defined set?

#### Answer

Persona awareness or access restrictions are desired, but the exact mapping
between personas/roles and visible component versions is not yet decided.

#### Impact

Defines UI visibility, authorization expectations, and the acceptance matrix
for each role.

---

### R1.Q3: CLI scope and audience

Should the CLI’s version command be expanded to retrieve the same complete
component inventory as the UI, or should it continue to report only the local
CLI/service version? If it reports all components, should it require an
authenticated cloud-admin or infrastructure-admin context, or should
authenticated tenant users also be able to run it?

#### Answer

The requirement is to show all component versions, including the existing CLI
surface unless clarified otherwise. The CLI’s complete-inventory behavior and
role/access expectations remain open.

#### Impact

Defines whether the CLI and UI provide equivalent inventories and whether the
CLI needs a distinct authorization or output policy.

---

### R1.Q4: Backend access boundary

Should the backend version information be available only to authenticated
callers, or should any portion be public for unauthenticated health checks or
support tooling? If authenticated-only, should authorization be limited to
specific administrative roles, or should authentication alone permit the
version read with the UI filtering what each role displays?

#### Answer

Persona-aware restrictions are desired. The authenticated-versus-public
boundary and whether authorization is enforced by role or only by login remain
open.

#### Impact

Defines the security posture, API authorization requirement, and whether the
backend must enforce the same visibility policy as the UI.

---

### R1.Q5: Missing, unavailable, and unknown versions

What should users see when a component is not installed, its version cannot be
retrieved, or its build has an unknown version? Should the inventory show an
explicit state such as “not installed” or “unavailable,” omit the component,
or fail the entire inventory? Should the feature display only component and
version, or also operational metadata such as deployment time?

#### Answer

The Jira and reviewed PR material establish an “unavailable” behavior for a
backend that cannot be reached, but they do not define states for every
component or optional components. Operational metadata is not confirmed as
part of the requirement.

#### Impact

Defines resilient UI/CLI behavior, testable error states, and the boundary
between version information and broader deployment diagnostics.

## Round 2 — Deployment inventory and authorization

The service-enablement implementation was reviewed against OSAC-3046 and the
current repository. OSAC-3046 defines four service-tier switches under
`global.services`: CaaS, VMaaS, BMaaS, and MaaS. The fulfillment-service and
REST gateway receive the corresponding enablement values, the public
Capabilities response reports enabled tiers, and the UI already removes
navigation for disabled tiers. The umbrella chart also conditionally deploys
some platform components, while metering is documented as always deployed.

### R2.Q1: Deployment-derived inventory

The version inventory should be derived from what is deployed and enabled.
Fulfillment-service is always the base component for this feature. Disabled or
undeployed optional components should not appear, and a component with no
version should not create a normal inventory row.

#### Answer

The inventory is deployment-derived. Fulfillment-service is required as the
base component. Other components are included when deployed and enabled. A
deployed component with no available version is shown as `unavailable`; only
absent, disabled, or undeployed optional components are omitted.

#### Impact

The UI and CLI must consume an inventory that can vary by deployment. The
feature must distinguish an absent optional component from a required component
whose version cannot be obtained.

#### Decision (D2)

Show required components and deployed, enabled optional components even when
their version is unavailable; display `unavailable` for the missing version.
Omit only absent, disabled, or undeployed optional components.

---

### R2.Q2: Authorization model

Role definitions are changing under OSAC-3058 toward configurable roles and
granular capabilities. Version visibility may therefore need to map to a
permission rather than a fixed list of current role names.

#### Answer

The UI and CLI inventory must be filtered according to the logged-in user’s
permissions. Each version view may need to map to an authorization permission
rather than relying only on the current hardcoded role names.

#### Impact

Authorization must be enforced by the backend for protected version data, and
the UI must not be the only enforcement point. The PRD should avoid binding
the feature permanently to the current role names while OSAC-3058 is changing
the role model.

---

### R2.Q3: CLI inventory

The CLI should show the inventory available to the logged-in user rather than
always showing a fixed administrator-level list.

#### Answer

The CLI displays provider component inventory rows filtered by the permissions
of the logged-in user. Its client-local CLI version is always shown, and its
client-local UI version follows D6. Supported public API versions are a
separate client-compatibility surface.

#### Impact

The CLI and UI share the same authorization-filtered provider inventory
semantics. A user must not gain access to protected component versions by
using the CLI instead of the UI. Client-local rows follow D6.

#### Decision (D3)

The CLI shows exactly the provider inventory the logged-in user is authorized
to see, except that it omits the deployed `osac-ui` entry. The client-local UI
version is governed by D6 and is omitted when unavailable. Supported public API
versions are available separately for client compatibility.

---

### R2.Q4: Public and protected information

The version feature may expose a public subset without authentication, while
the remaining component information is protected.

#### Answer

Unauthenticated callers and tenant users may see supported public API versions
as a client-compatibility surface. Tenant users may also see client-local UI
and CLI versions on their respective surfaces. They do not receive the
deployed provider component inventory. All provider component versions must be
subject to explicit authorization enforcement.

#### Impact

The requirements must identify the public subset and require backend
authorization for protected rows. The UI may still require login even when a
public version response exists.

#### Decision (D4)

Unauthenticated access is permitted for supported public API versions. Tenant
users may additionally see client-local UI and CLI versions on their
respective surfaces. Deployed provider component version data is
authorization-protected.

---

### R2.Q5: Missing versions and operational metadata

Required components and optional deployed components need different missing
version behavior. Deployment timestamps are a separate kind of operational
metadata.

#### Answer

If a required or deployed, enabled optional component’s version is missing,
show `unavailable`. If an optional component is absent, disabled, or not
deployed, omit it. Deployment timestamps are out of scope.

#### Impact

Acceptance criteria must cover required-component failure separately from
optional-component omission. The version inventory contains component/version
information only, not deployment timestamps.

#### Decision (D5)

Required or deployed, enabled optional component version failures display
`unavailable`; the CLI still displays its embedded local version when no server
URL is configured or the fulfillment-service is unreachable; absent, disabled,
or undeployed optional components are omitted; deployment timestamps are out of
scope.

---

## Component and service-tier inventory

The repository and OSAC-3046 distinguish platform components from service
tiers. This distinction should be preserved in the PRD:

| Item | Classification | Inventory treatment |
|---|---|---|
| fulfillment-service | Required base component | Always expected; show `unavailable` if its required version cannot be obtained |
| osac-ui | Deployed UI workload and client-local UI | Include the deployed entry in every authorized `Version.List` response when the UI is deployed; show `unavailable` when its version is missing; the CLI may omit it from presentation; the separate local UI version follows its client-local rule |
| osac-operator | Deployable platform component | Include when the operator is deployed; show `unavailable` if no version is available; individual controllers follow enabled tiers |
| osac-aap | Deployable provisioning component | Include when deployed; show `unavailable` if no version is available; AAP capabilities may vary by configured instance groups |
| osac-metering | Platform component | The umbrella chart documents metering as always deployed; include when the workload is present and show `unavailable` if no version is available |
| bare-metal-fulfillment-operator | Optional dependent component | Include when BMaaS is enabled and the operator is deployed; show `unavailable` if no version is available |
| osac-csi-driver / tenant-cluster CSI integration | Separately deployed integration | Exclude from this inventory; it has its own chart, release, namespace, and tenant-cluster lifecycle |
| CaaS | Optional service tier | Do not create a version entry; its setting may affect which workloads are deployed |
| VMaaS | Optional service tier | Do not create a version entry; its setting may affect which workloads are deployed |
| BMaaS | Optional service tier | Do not create a version entry; its setting may affect whether the bare-metal operator is deployed |
| MaaS | Optional service-tier signal | Do not create a version entry; its setting may affect which workloads are deployed |
| Shared fulfillment APIs (tenants, projects, users, roles, secrets, networking, storage, events, capabilities) | Always-on functionality within fulfillment-service | Do not create separate component rows unless separately deployed/versioned |
| CRD packages and chart packaging | Deployment artifacts, not runtime components | Do not show as separate user-facing component versions unless a later requirement explicitly asks for package/chart versions |

The stable display identifier for the metering workload is `osac-metering`.
Its installer `workload_ref` is the rendered
`<namespace>/Deployment/<helm-release>-osac-metering`; the installer resolves
that reference and uses the same identifier for UI and CLI output.

The current deployment defaults enable all four service tiers, but valid
installations may disable tiers. The component list above defines the initial
inventory; the runtime result is determined by the deployed workloads and
available version values. Service-tier settings are used only to explain
deployment selection and do not produce version entries.

## Round 3 — Public surface inventory and permission granularity

### R3.Q1: Surface-specific public versions

The public subset needs to account for the fact that the UI and CLI are
different clients. The UI should not present the CLI binary as a deployed
component. The deployed `osac-ui` entry is returned with the authorized
provider inventory; the CLI may omit it from presentation.

#### Answer

The public support surface covers the fulfillment-service public API/platform
version. The UI and CLI may also show their own client-local versions on their
respective surfaces. The UI must not show the CLI. Authenticated UI users may
also see the deployed `osac-ui` entry, including `unavailable` when its version
is missing. Every authorized `Version.List` response includes that entry; the
CLI may omit it from presentation because it shows its local UI version.

#### Impact

The requirements need a surface-specific inventory rather than one identical
list:

- UI: public API/platform version, its own UI version, and the authorized
  deployed `osac-ui` entry when the UI is deployed; no CLI row.
- CLI: supported public API versions and its local CLI version; authorized
  provider inventory rows may be added according to D3.
- Client-local UI versions remain surface-specific, and additional deployed
  provider component versions remain subject to authorization.

#### Decision (D6)

Public version visibility is surface-specific. The UI and CLI may show
supported public API versions and their own client-local versions. The UI
never displays the CLI version. Authenticated and authorized provider clients
may additionally see the provider inventory according to D3; internal
provider component versions require authorization.

---

### R3.Q2: Permission granularity

The remaining choice is whether protected component versions use one general
permission or separate permissions. A minimal recommendation is one
`version.read` capability for the protected inventory, with the public support
surface and client-local UI/CLI versions available without that capability.
Separate component permissions would provide finer disclosure control but
increase role configuration and testing complexity.

#### Answer

Decided in D7: protected component versions use one `version.read` capability.

#### Impact

The PRD cannot yet define the authorization acceptance matrix for protected
component rows or how custom roles created under OSAC-3058 grant access.

#### Decision (D7)

Use one `version.read` capability for protected component versions. Supported
public API versions and client-local versions follow the surface-specific
public visibility rules; all deployed provider component versions require
`version.read`, enforced by the backend. Public version responses must not
expose protected rows to unauthorized callers.

## Remaining Gaps

None. Clarification exit criteria are met.
