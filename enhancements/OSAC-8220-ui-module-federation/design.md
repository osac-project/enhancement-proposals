---
title: osac-ui-plugin-support
authors: rawagner@redhat.com
creation-date: 2026-11-25
last-updated: 2026-12-01
tracking-link: https://redhat.atlassian.net/browse/OSAC-8220
prd: prd.md
see-also: N/A
replaces: N/A
superseded-by: N/A
---

# OSAC UI Plugin Support Design

| Field       | Value                                      |
|-------------|--------------------------------------------|
| Author(s)   | Rastislav Wagner                           |
| Jira        | [OSAC-8220](https://redhat.atlassian.net/browse/OSAC-8220) |
| PRD         | [prd.md](prd.md)                           |
| Date        | 2026-12-01                                 |

# 1. Overview

OSAC UI loads deployment-configured Module Federation remotes at runtime, registers their route and navigation extensions, and filters navigation entries by their declared role set. Direct routes are not gated by role. Plugin backend requests pass through the OSAC UI proxy, which forwards the current session's Keycloak access token so the service can authenticate and authorize requests. See [PRD](prd.md) for detailed requirements.

# 2. Goals and Non-Goals

## 2.1 Goals

- Load enabled remote pages and their navigation entries at runtime without embedding remote addresses in the OSAC UI build. [Locked: D1, D7]
- Filter plugin navigation entries by their declared role set; do not gate direct route access by role. [User] [Locked: D12]
- Isolate plugin and extension failures. Route-extension failures show an error at the route; ContextProvider failures are logged and skipped while nested providers and application content continue rendering. [Locked: D4, D9, D13]
- Forward the Keycloak access token from the user's OSAC session to the configured plugin backend. [User] [Locked: D5]
- Keep the plugin descriptor API evolvable without promising compatibility between host and remote versions. [Locked: D3]

## 2.2 Non-Goals

- A plugin marketplace, an OSAC UI approval workflow, or an additional enablement gate after deployment configuration. [Locked: D10]
- A stable plugin API or compatibility layer between independently released host and remote code. [Locked: D3]
- A general-purpose browser sandbox for remote code or identity-provider changes specific to an extension.
- A service-specific reference page or migration of another product's pages into OSAC UI. [PRD: Out of Scope]

# 3. Motivation / Background

OSAC UI needs a deployment-controlled way to load pages that are built and released independently from the host. This design uses Module Federation to resolve configured remotes at runtime while the host owns route registration, navigation visibility by role, and plugin backend request forwarding. [PRD: FR-1, FR-3, FR-4, FR-6] [Research: Architecture Patterns — Runtime registration and manifest resolution]

Each supported OSAC UI role has its own navigation. A navigation link may declare which roles can see it, and the shell filters the link based on the current role. Direct route access is not checked against the navigation policy. [User] [Locked: D12]

The extension loader handles errors at the scope of the failing plugin or extension. A route-level error boundary contains page import and render failures and shows a route-local message. If a ContextProvider fails during resolution or render, the loader logs the failure and omits that provider while continuing to render its nested providers and application content. The OSAC proxy forwards the session token so the plugin backend can authenticate and authorize each request. [Locked: D4, D5, D9, D13]

# 4. Design

## 4.1 Architecture

The UI chart's deployment values supply the plugin list described in §4.2. Adding an entry enables loading after the proxy deployment rolls out. Removing it disables the plugin for newly loaded UI sessions and removes its plugin backend route. The proxy returns only plugin IDs and frontend URLs to the browser and keeps plugin backend destinations server-side. Deployment and enable/configuration are the only loading gate. [Locked: D10]

On each application load, the browser fetches the configured plugin list from GET /api/plugins without caching, then fetches each remote's osac-plugin.json and mf-manifest.json and registers remotes independently. Each descriptor contributes extension records. A route record provides the path and exposed component reference. A navigation link may provide an optional allowedRoles list; the sidebar uses it to decide whether to show that link. The route itself has no role guard, so a user who knows its URL can open it regardless of the navigation policy. [PRD: FR-1, FR-2] [User] [Locked: D9, D12]

Extension component code is lazy-loaded when it is needed for rendering. Page components render inside a route-level error boundary; if a page component's import or render throws, the extension loader catches the error and displays a message in that route. A ContextProvider that fails during resolution or render is logged with its plugin and extension identity and omitted from the provider chain. The host renders nested providers and application children without that context and without an in-UI error message. Other working providers and built-in pages remain available. [Locked: D4, D9, D13]

The following diagram shows the configuration, runtime loading, navigation filter, and plugin backend request paths. The browser receives no plugin backend upstream URL; its plugin backend calls use the OSAC proxy path.

~~~mermaid
flowchart LR
  Admin["Cloud Infrastructure Admin"] --> Config["UI deployment plugin configuration"]
  Config --> Proxy["OSAC UI proxy"]
  Browser["OSAC UI browser session"] -->|GET /api/plugins| Proxy
  Proxy -->|plugin IDs and frontend URLs| Browser
  Browser -->|descriptor and Module Federation manifest| Remote["Configured remote origin"]
  Remote -->|route and navigation extensions| Browser
  Browser --> Nav["Role-filtered sidebar"]
  Nav --> Router["Registered route"]
  Browser -->|direct URL, no role check| Router
  Router --> Remote
  Browser -->|plugin backend API request with session cookie| Proxy
  Proxy -->|Keycloak access token in Bearer header| PluginBackend["Configured plugin backend"]
~~~

The proxy is the deployment and plugin backend routing boundary. The browser runtime owns remote registration and route rendering. Each extension loader owns its error presentation, including errors caught at the route boundary.

The proxy returns GET /api/plugins with Cache-Control: no-store, so every application load gets the current deployment-provided plugin list. For each enabled plugin, its frontend webserver controls the cache headers for osac-plugin.json, mf-manifest.json, and remote assets; the browser and any CDN follow those headers. A fresh application load can discover a compatible remote update when the plugin's cache policy allows a fresh or revalidated manifest response, without rebuilding OSAC UI. An already-open page continues using modules loaded in that page's runtime. [User] [Research: Architecture Patterns — Cache and update boundaries]

Plugin frontend and proxy-to-plugin backend paths use TLS by default. Setting `PLUGINS_INSECURE=1` on the proxy permits HTTP plugin frontend and backend URLs. This sends remote code and data, and any forwarded bearer token, without TLS. A configured remote executes with the host SPA's browser privileges; CSP source restrictions can constrain where scripts load from but do not sandbox allowed code. [Research: Architecture Patterns — Remote-code trust and browser controls; User-token forwarding to a plugin backend] [User] [Locked: D14]

## 4.2 Data Model / Schema Changes

No database schema or persistent OSAC resource changes are required.

### Deployment plugin list

The UI chart's deployment values define which plugins are enabled. Each entry has a unique plugin ID, a frontend URL in `url`, and an optional plugin backend URL in `backend.url`:

~~~yaml
plugins:
  - id: inventory
    url: https://inventory.example.com
    backend:
      url: https://inventory-backend.example.com
~~~

The proxy returns each plugin's ID and frontend URL to the browser; it keeps the plugin backend destination server-side. A plugin ID is one lowercase RFC 1035 hostname label: 1–63 ASCII characters, beginning with a letter, ending with a letter or digit, and containing only letters, digits, and hyphens. Dots are not allowed. The equivalent validation pattern is `^[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$`. IDs are compared case-insensitively for uniqueness; lowercase input provides a canonical spelling. [User] [RFC 1035 §2.3.1](https://www.rfc-editor.org/rfc/rfc1035.html#section-2.3.1) [RFC 1035 §3.1](https://www.rfc-editor.org/rfc/rfc1035.html#section-3.1)

Frontend and plugin backend URLs must be absolute HTTP(S) URLs without credentials, fragments, or query strings. A plugin backend URL has no path beyond the root. Both plugin frontend and backend URLs must use HTTPS by default. Setting the exact environment value `PLUGINS_INSECURE=1` on the proxy disables the HTTPS requirement for both URL types. No separate frontend HTTP flag is used. [User] [Locked: D14]

### OSAC plugin manifest

Each remote publishes its OSAC plugin manifest as `osac-plugin.json`, separate from the Module Federation runtime manifest `mf-manifest.json`. The plugin manifest contains `apiVersion`, `id`, and `name` fields, plus an ordered `extensions` array. The `apiVersion` uses OSAC's protobuf package naming pattern, such as `osac.ui.plugin.v1` alongside `osac.public.v1` and `osac.private.v1`. This version identifier does not create a compatibility guarantee; the plugin API may change. [User] [Locked: D3]

~~~json
{
  "apiVersion": "osac.ui.plugin.v1",
  "id": "<plugin-id>",
  "name": "<plugin-name>",
  "extensions": [
    {
      "type": "osac.ui.extension.v1.<ExtensionType>",
      "properties": {
        "<type-specific-property>": "<value>"
      }
    }
  ]
}
~~~

The manifest ID must match the ID in deployment configuration. Each item in `extensions` has a package-qualified `type` string using the `osac.ui.extension.v1.<ExtensionType>` form and a `properties` map. The generic envelope is extension-agnostic; each type defines its own fields inside `properties`. [User]

These records illustrate context, navigation, and route extensions that can appear in `extensions`:

~~~json
[
  {
    "type": "osac.ui.extension.v1.ContextProvider",
    "properties": {
      "component": { "$codeRef": "InventoryContext" }
    }
  },
  {
    "type": "osac.ui.extension.v1.NavigationSection",
    "properties": {
      "id": "inventory",
      "label": "Inventory"
    }
  },
  {
    "type": "osac.ui.extension.v1.Route",
    "properties": {
      "path": "/extensions/inventory",
      "component": { "$codeRef": "InventoryPage" }
    }
  },
  {
    "type": "osac.ui.extension.v1.NavigationLink",
    "properties": {
      "id": "inventory",
      "label": "Inventory",
      "path": "/extensions/inventory",
      "section": "inventory",
      "allowedRoles": ["tenant-admin", "tenant-user"]
    }
  }
]
~~~

The navigation link's optional `allowedRoles` values are OSAC UI session role identifiers: `admin`, `tenant-idp-manager`, `tenant-admin`, and `tenant-user`; `admin` maps to the Cloud Provider Admin persona. Omitting `allowedRoles` shows the link to all roles supported by the host. A present list must contain recognized role values; an empty or unknown list hides only that navigation entry and fails closed for navigation visibility. It does not affect access to the route by URL. [Locked: D1] [User] [Locked: D12]

## 4.3 API Changes

The proposed proxy API exposes GET /api/plugins and /api/plugin/{id}/*:

- GET /api/plugins returns configured plugin IDs and frontend URLs, never plugin backend URLs, and sends Cache-Control: no-store. The browser fetches this list on each application load.
- /api/plugin/{id}/* is available only when that plugin has a configured plugin backend. The proxy removes the path prefix before forwarding. For every /api/plugin/{id}/* response, the proxy forwards the plugin backend's Cache-Control header unchanged and does not cache the response itself. Each plugin backend is responsible for setting the correct cache headers and must send Cache-Control: no-store for personalized responses. [User]
- The OSAC proxy reads the Keycloak access token from the user's OSAC session, discards browser-supplied Authorization, Proxy-Authorization, Cookie, and identity/forwarding headers, and forwards that same token in a Bearer Authorization header. It does not exchange the token or request a token specific to the plugin backend, and it does not pass the OSAC session cookie to the plugin backend. If the session has no Keycloak access token, the proxy sends no Authorization header. [User] [Locked: D5]

Each plugin backend must accept and validate the forwarded Keycloak access token, including its signature, issuer, audience, and expiry, then apply its own authorization policy. The plugin backend handles requests without a bearer token according to its unauthenticated-request behavior. [User] [Research: User-token forwarding to a plugin backend]

Production remote origins must permit cross-origin requests from the OSAC UI origin for descriptor, manifest, and module loading. The plugin backend remains same-origin to the browser through the OSAC proxy. Plugin frontend and backend URLs use HTTPS by default; `PLUGINS_INSECURE=1` is the single HTTP opt-out for both. CSP source policy is described in §4.5. [Locked: D14]

## 4.4 Scalability and Performance

Each configured plugin adds a descriptor and manifest request during application startup; remote component code is lazy-loaded when it is needed for rendering. Request and descriptor memory use grow with the configured plugin count, and loaded module memory grows with the extension components used in the current browser session. There is no database load or persistent plugin data.

The browser registers each plugin independently so registration failure for one remote does not discard descriptors for the others. Module Federation's runtime cache is limited to the current page runtime; a full page load starts a new registration and manifest resolution cycle. The PRD sets no plugin-count or page-load latency target, so this design does not claim a capacity bound. [Research: Architecture Patterns — Runtime registration and manifest resolution; Cache and update boundaries]

## 4.5 Security Considerations

A configured remote is trusted executable application code. Module Federation runs its JavaScript in the host SPA context, where it can access the browser capabilities available to the host. Deployment configuration is the trust grant as well as the enablement control; no additional approval process is introduced. The UI documentation must state that role-based navigation filtering is not a sandbox and does not protect backend APIs. [Locked: D10, D12] [Research: Architecture Patterns — Remote-code trust and browser controls]

The OSAC proxy binds each plugin ID to its configured plugin backend destination and never accepts the plugin backend URL from the browser. It replaces browser-supplied bearer and identity headers with the same Keycloak access token from the server-side OSAC session, and strips the session cookie before forwarding the request. Each plugin backend validates that token and authorizes every API operation; navigation filtering only controls link visibility in the UI. By default, the proxy sends bearer tokens over TLS and never in a URL. With `PLUGINS_INSECURE=1`, it can send the token over HTTP and can accept HTTP plugin frontend URLs. [User] [Locked: D5, D12, D14] [Research: User-token forwarding to a plugin backend]

Deployment documentation must require HTTPS for plugin frontend and backend URLs by default. `PLUGINS_INSECURE=1` is the single proxy environment opt-out for HTTP URLs of either type. This opt-out can load remote code and data without TLS and can send the forwarded bearer token over HTTP; use it only where those transports are explicitly acceptable. [User] [Locked: D14] [Research: Deployment-controlled trust]

The OSAC UI HTML response carries a CSP with default-src 'self'. Its script-src and connect-src directives include 'self' and the exact origins of enabled plugin frontend URLs, derived from deployment configuration. The policy uses origins rather than wildcards: script-src permits remote module code, while connect-src permits descriptor and manifest fetches. The descriptor, manifest, and remote modules use the configured frontend origin; the runtime does not add new sources from the remote manifest. A separate CDN origin requires an explicit deployment trust decision. The plugin backend upstream origin is not added because the browser calls the same-origin OSAC proxy path. An origin is added to style-src, font-src, or img-src only when an extension needs that resource type. Removing a plugin removes its frontend origin from CSP on subsequent HTML responses. [Locked: D10] [Research: Architecture Patterns — Remote-code trust and browser controls]

CSP source restrictions do not isolate a remote once it is loaded. This increment does not require signed manifests or Subresource Integrity metadata for remote assets. [User]

## 4.6 Failure Handling and Recovery

| Failure | Behavior |
|---------|----------|
| GET /api/plugins fails | The loader records a source-list failure and logs the error with `console.error`. Built-in routes continue to render. |
| A plugin descriptor cannot be fetched, parsed, or matched to its configured ID | The loader marks only that plugin as failed and logs the error with `console.error`. Other plugin descriptors and built-in routes remain available. |
| A plugin manifest or remote registration fails | The loader logs the plugin-level error with `console.error` and retains routes from remotes that registered successfully. |
| A route extension's component import or render throws | The extension loader catches the error at the route boundary and displays a message in the location selected for that extension. Successful routes and built-in routes remain available. |
| A ContextProvider extension fails during resolution or render | The loader logs the failure with the plugin and extension IDs and omits that provider without an in-UI error message. Nested providers and application content continue to render. |
| The configured plugin backend returns an HTTP error | The proxy forwards the plugin backend status and body. A proxy transport failure returns HTTP 502 with the “plugin service unavailable” response. |

The loader state records the plugin ID, extension ID when known, and failure stage. It does not expose access tokens or upstream credentials. Plugin-level failures that occur before extension metadata is available are logged with `console.error`; a dedicated plugin page may provide a user-facing placement in a future increment. Route-extension failures are shown in the route. ContextProvider failures are logged and omitted without an in-UI message, while nested providers and application content remain rendered. A full page reload retries source discovery and remote registration; no in-session hot replacement is defined. [Locked: D4, D9, D13] [User]

## 4.7 RBAC / Tenancy

The navigation link's optional allowedRoles list controls sidebar visibility. The host checks the current OSAC session role before showing the link. An omitted list shows the link to all current roles. An empty list or a role value outside the recognized UI role set hides the affected link. This policy does not gate the route: any user who knows the URL can open it. [User] [Locked: D12]

The shell does not show an access-denied state for a role-filtered navigation link's route. Navigation visibility is not an authorization boundary and does not make the remote bundle secret or replace plugin backend authorization.

A plugin backend validates the forwarded token and applies its own role, scope, and tenant checks on every request. The OSAC proxy does not infer tenant permissions from plugin navigation metadata. No OSAC tenant data model or tenant-isolation policy changes are required. [PRD: plugin backend authentication and authorization requirement]

## 4.8 Extensibility / Future-Proofing

The descriptor remains an evolving integration surface. The first increment does not guarantee that a descriptor version, route or navigation property, runtime hook, or shared dependency remains compatible with later host or remote releases. Remote and host owners coordinate releases when they change that surface. [Locked: D3]

The design shares React, ReactDOM, and `react-router-dom` as singletons with compatible major-version requirements. Sharing the router lets remote components use the host's routing context. PatternFly is not shared as a singleton: each plugin uses its own PatternFly packages, which must match OSAC UI's PatternFly major version. Plugins must not bundle PatternFly CSS; OSAC UI owns loading that CSS. The host and remote may add other shared dependencies later when an integration needs them; the shared set can grow without creating a general plugin API compatibility guarantee. [User] [Research: Architecture Patterns — Shared dependency configuration]

A dedicated plugin status or error page may be added in a future increment; it is out of scope here. [User]

# 5. Interface Changes

The PRD does not number its requirements. FR-1 through FR-6 below are trace labels for these PRD behaviors: remote route/navigation loading; role-filtered navigation visibility; deployment enablement; compatible remote updates without a host rebuild; error display and failure isolation; and plugin backend token forwarding. FR-7 labels the documentation deliverable. NFR-1 labels the required automated integration coverage. These labels support traceability and do not add product requirements.

## IC-1: Deployment configuration enables and disables plugins

**Requirements:** FR-3

The UI chart's plugins list contains a plugin ID conforming to the lowercase RFC 1035 single-label rule in §4.2, a frontend URL, and an optional plugin backend URL in `backend.url`. Presence enables the plugin; removing the entry disables it for new UI loads and removes its plugin backend proxy route. The proxy exposes only the ID and frontend URL through GET /api/plugins with Cache-Control: no-store. The OSAC UI HTML response adds each enabled frontend origin to script-src and connect-src and omits it after that plugin is disabled. A deployment update is sufficient to start loading the plugin; no approval flag or approval endpoint is added. Plugin frontend and backend URLs use HTTPS by default; setting `PLUGINS_INSECURE=1` on the proxy permits HTTP for either URL type. [Locked: D10, D14] [User]

## IC-2: Runtime descriptor adds a page and navigation entry

**Requirements:** FR-1

The browser loads the configured descriptor and Module Federation manifest at runtime, registers the remote, and adds its route and navigation extensions to the OSAC shell. The navigation entry is shown according to its optional role policy; the remote page is also available by direct URL regardless of role. A compatible remote release can be deployed without rebuilding OSAC UI.

## IC-3: Navigation link declares role visibility

**Requirements:** FR-2

The navigation link descriptor accepts optional allowedRoles with recognized OSAC UI role values. The host applies that policy only to link visibility. A user whose role is not allowed does not see the link, but can still mount the remote page by entering its URL. Omitting the property shows the link to all current UI roles. Empty or unrecognized role lists hide the link and do not gate its route. [User] [Locked: D12]

## IC-4: Proxy forwards the user's token to the plugin backend

**Requirements:** FR-6

The browser calls /api/plugin/{id}/* on the OSAC UI origin. The proxy resolves the configured plugin backend URL, strips the route prefix and browser-supplied authorization/session/identity headers, and forwards the same Keycloak access token from the OSAC session in a Bearer Authorization header. It does not exchange the token or request a token specific to the plugin backend. The plugin backend URL is not returned to the browser. Each plugin backend validates the token and authorizes the request. The plugin backend is responsible for its response cache policy and must send Cache-Control: no-store for personalized responses. For every /api/plugin/{id}/* response, the proxy forwards the plugin backend's Cache-Control header unchanged, as specified in §4.3. [User]

## IC-5: Plugin and extension failures remain isolated

**Requirements:** FR-5

The loader retains per-plugin and per-extension failure state. It logs plugin-level failures that happen before extension metadata is available with `console.error`. Route import and render failures show an error in the route. ContextProvider resolution or render failures are logged with plugin and extension identity; the failing provider is omitted, no in-UI error is shown, and nested providers and application content remain rendered. A failure does not remove built-in routes or working sibling extensions. [Locked: D13]

## IC-6: A remote release is discovered on a fresh UI load

**Requirements:** FR-4

A compatible remote version can be deployed independently of the OSAC UI build. A full page load fetches GET /api/plugins fresh and requests the plugin descriptor and manifest; the plugin's webserver controls their caching and that of its remote assets. An already-open page keeps its loaded modules until reload. No in-session remote replacement is introduced.

# 6. Alternatives Considered

- **Compile each remote into the OSAC UI build.** This would give the host a single deployment artifact, but every remote change would require an OSAC UI rebuild and release. Runtime registration is selected to meet independent compatible remote deployment. [PRD: FR-4] [Research: Architecture Patterns — Runtime registration and manifest resolution]
- **Apply roles to navigation visibility only.** This hides links for roles not listed while leaving direct URL access available. This matches the requested behavior; the plugin backend remains responsible for API authentication and authorization. [User] [Locked: D12]
- **Use one static CSP allowlist for all possible plugin origins.** This is easy to configure but grants script and connection access to origins even when their plugins are disabled. The OSAC UI response derives these sources from enabled deployment entries so its browser policy matches the active plugin set. [Locked: D10] [Research: Architecture Patterns — Remote-code trust and browser controls]
- **Call the plugin backend directly from remote browser code.** This would expose token handling to each remote and require cross-origin auth configuration. The same-origin OSAC proxy is selected so it can forward the current session token and strip browser-supplied credentials consistently. [Locked: D5]
- **Fail all remote registration when one plugin fails.** This is simpler to implement as a single batch but violates per-plugin and per-extension failure isolation. Independent registration and failure state are selected. [Locked: D9]
- **Sandbox each remote in an iframe.** This offers stronger execution isolation but requires a separate message-based interface for navigation, identity, and host integration. The PRD calls for Module Federation pages inside OSAC UI; configured remotes are therefore treated as trusted application code, with source policy and deployment controls. [Research: Architecture Patterns — Remote-code trust and browser controls]
- **Pin every emitted asset with Subresource Integrity.** This increment does not require integrity metadata for remote assets. [User]

# 7. Observability and Monitoring

No new Prometheus metrics or Kubernetes events are required. Plugin-level load failures are logged with `console.error`. Route-extension failures display an error in the route; ContextProvider failures are logged and skipped without an in-UI message. Logs and user-facing messages must not expose tokens or upstream credentials. The proxy logs plugin backend transport failures and returns HTTP 502.

# 8. Impact and Compatibility

The design adds no database schema and does not modify fulfillment APIs. It adds navigation-link allowedRoles to the plugin descriptor, plugin UI and backend routing to the proxy, and a plugin list to the UI chart's deployment configuration.

A compatible remote release can be loaded after a page reload without rebuilding OSAC UI. Already-open sessions keep the code already loaded in memory. Removing a plugin from deployment configuration removes its source from newly loaded sessions and its plugin backend route after the proxy rolls out; it does not unload JavaScript already running in an open browser tab.

There is no host/remote compatibility guarantee. A host and a remote with incompatible descriptors or dependencies may fail to load; the loader reports the failure while keeping built-in pages and other extensions available. Release coordination remains with the OSAC UI and extension owners. [Locked: D3, D9]

# 9. Open Questions

None for the current increment.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace plugins @ 0b03fe65e
Final: revise @ design 0.15.0 - 760cf64, workspace plugins @ 937a4d0b1

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"937a4d0b1","source_repo_branch":"plugins","commits_behind_main":0,"commits_ahead_main":327,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
