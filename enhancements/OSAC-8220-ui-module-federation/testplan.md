# Testplan — OSAC-8220

## Overview

- **Feature:** OSAC-8220 — Add Module Federation plugin support to OSAC UI
- **Total test cases:** 14
- **Requirements covered:** 7 of 8
- **Interface changes covered:** 6 of 6

The PRD does not assign FR/NFR numbers. FR-1 through FR-7 and NFR-1 below are trace labels added to map the PRD's in-scope behavior and Definition of Done statements; they do not add product requirements.

## Test Case Index

| ID | Scenario | IC | Priority | Implementation note |
|----|----------|----|----------|---------------------|
| TC-FR1-01 | Load a remote route and navigation entry for each named page-opening persona | IC-2 | critical | — |
| TC-FR2-01 | Filter navigation by selected roles while keeping direct routes available | IC-3 | critical | — |
| TC-FR2-02 | Hide navigation for an invalid role policy without blocking direct routes | IC-3 | medium | — |
| TC-FR3-01 | Verify configured plugin discovery and disabled-plugin exclusion | IC-1 | high | Read-only preconfigured states |
| TC-FR3-02 | Reject plugin IDs outside lowercase RFC 1035 label syntax | IC-1 | medium | — |
| TC-FR3-03 | Require HTTPS by default and allow HTTP plugin frontend and backend URLs with one opt-out | IC-1 | high | — |
| TC-FR4-01 | Load a compatible remote release after reload without rebuilding the host UI | IC-6 | high | Controlled same-URL release fixture |
| TC-FR5-01 | Isolate a failed extension from its plugin sibling and built-in routes | IC-5 | high | — |
| TC-FR5-02 | Log an unavailable plugin error and preserve working routes | IC-5 | high | — |
| TC-FR5-03 | Skip a ContextProvider whose module fails to load | IC-5 | high | Frontend test |
| TC-FR5-04 | Skip a ContextProvider that throws while rendering | IC-5 | high | Frontend test |
| TC-FR6-01 | Forward the current user's Keycloak access token, remove browser-supplied credentials, and preserve no-store responses | IC-4 | critical | — |
| TC-FR6-02 | Forward no bearer token when the OSAC session has no Keycloak access token | IC-4 | high | — |
| TC-NFR1-01 | Report automated plugin integration results in CI | — | high | — |

## Test Cases

### FR-1: A configured plugin can contribute a page and navigation entry for the supported page-opening personas

#### TC-FR1-01: Load a remote route and navigation entry for each named page-opening persona (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

##### Preconditions

- A test remote exposes one route component and one navigation link for the same path.
- The route component reads the host router context using `useLocation` from `react-router-dom`.
- The navigation link omits allowedRoles.
- The OSAC UI integration environment provides Cloud Provider Admin, Tenant Admin, and Tenant User sessions.

##### Steps

1. Configure the remote source and start a fresh OSAC UI session for each persona.
2. Open the remote from its navigation entry.

##### Expected Results

| Persona | Session role | Expected result |
|---------|--------------|-----------------|
| Cloud Provider Admin | admin | The navigation entry is visible and the remote page renders. |
| Tenant Admin | tenant-admin | The navigation entry is visible and the remote page renders. |
| Tenant User | tenant-user | The navigation entry is visible and the remote page renders. |

The remote route reads the current path from the host's shared `react-router-dom` instance without a missing-router-context error.

### FR-2: Each extension controls which roles see its navigation entry

##### Shared Preconditions

- The integration environment has a configured test remote with one route and matching navigation link.
- The test remote also has a valid sibling route extension.
- A built-in OSAC UI route is available for checking that extension behavior does not replace the shell.

#### TC-FR2-01: Filter navigation by a selected role set while keeping direct routes available

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

##### Steps

1. Set the navigation link's allowedRoles to tenant-admin and load the plugin descriptor.
2. For each session role in the table, inspect the sidebar and open the route directly.

##### Expected Results

| Session role | Navigation entry | Direct route |
|--------------|------------------|--------------|
| tenant-admin | Visible | Remote page renders. |
| admin | Hidden | Remote page renders. |
| tenant-idp-manager | Hidden | Remote page renders. |
| tenant-user | Hidden | Remote page renders. |

#### TC-FR2-02: Hide navigation for an invalid role policy without blocking direct routes

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | medium | automated |

##### Steps

1. Load a descriptor where the navigation link's allowedRoles is empty, then repeat with an unrecognized role value.
2. Inspect the navigation entry and open its route directly.

##### Expected Results

- The invalid navigation entry is hidden for every session role.
- The route still renders when opened directly, regardless of session role.

### FR-3: Deployment configuration enables or disables plugin loading without an additional approval step

#### TC-FR3-01: Verify configured plugin discovery and disabled-plugin exclusion

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- The test deployment has the federation demo configured with `url` and `backend.url`.
- A disabled-plugin fixture provides an ID and frontend origin absent from the deployed plugin list.
- The test environment can inspect the CSP header on the OSAC UI HTML response.

##### Steps

1. Request GET /api/plugins and the OSAC UI HTML response from the existing test deployment.
2. Inspect the configured federation demo entry and CSP directives.
3. Request `/api/plugin/{disabled-plugin-id}/health` and inspect its response content type.

##### Expected Results

- GET /api/plugins includes the configured federation demo ID and frontend URL, omits its plugin backend URL, and sends no approval field.
- GET /api/plugins sends Cache-Control: no-store so the browser reads the current plugin list on each application load.
- The HTML response CSP retains `default-src 'self'` and includes the exact configured plugin frontend origin in script-src and connect-src, with no wildcard plugin source. The configured plugin backend origin is not added because the browser calls the same-origin OSAC proxy.
- GET /api/plugins omits the disabled fixture ID, and the HTML CSP omits its frontend origin.
- A request to `/api/plugin/{disabled-plugin-id}/health` falls through to the OSAC UI SPA response rather than reaching a plugin backend handler.

#### TC-FR3-02: Reject plugin IDs outside lowercase RFC 1035 label syntax

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

##### Preconditions

- The plugin-list configuration validator can be invoked directly with test entries that use `url` and `backend.url`.

##### Steps

1. Validate a 63-character lowercase label that starts with a letter, ends with a digit, and uses only letters, digits, and hyphens.
2. Validate IDs that start with a digit, end with a hyphen, contain a dot or underscore, contain uppercase letters, or exceed 63 characters.

##### Expected Results

- The 63-character label passes validation.
- Each invalid ID is rejected and is not exposed through GET /api/plugins.

#### TC-FR3-03: Require HTTPS by default and allow HTTP plugin frontend and backend URLs with one opt-out

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- The plugin-list configuration validator can be invoked in production mode with test entries that use `url` and `backend.url`.

##### Steps

1. With `PLUGINS_INSECURE` unset, validate plugin entries containing an HTTP frontend URL and an HTTP plugin backend URL separately.
2. Set `PLUGINS_INSECURE=1` and validate an HTTP frontend URL with an HTTPS plugin backend URL.
3. With the same setting, validate an HTTPS frontend URL with an HTTP plugin backend URL.
4. With the same setting, validate HTTP frontend and plugin backend URLs together.
5. Set `PLUGINS_INSECURE=true` and confirm that HTTP URLs are rejected.
6. With `PLUGINS_INSECURE` unset, validate a plugin entry with HTTPS frontend and plugin backend URLs.

##### Expected Results

- By default, validation rejects HTTP frontend and plugin backend URLs.
- `PLUGINS_INSECURE=1` permits HTTP for the frontend URL, plugin backend URL, or both through the same setting.
- Values other than the exact string `1` do not enable HTTP URLs.
- Validation accepts HTTPS frontend and plugin backend URLs by default.

### FR-4: A compatible remote update can be deployed without rebuilding OSAC UI

#### TC-FR4-01: Load a compatible remote release after reload without rebuilding the host UI

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | automated |

##### Preconditions

- The test deployment has a stable OSAC UI build and proxy configuration with the federation demo plugin enabled.
- The test harness can serve two compatible federation-demo release builds at the configured frontend URL and control which release is active.
- The two releases use the same plugin ID and frontend URL. Their descriptor remains compatible with the unchanged host UI.
- The remote descriptor and Module Federation manifest use cache headers that let a full page load obtain the active release.

##### Steps

1. Load the remote route and verify the first release identifier.
2. Switch the controlled remote fixture to the second release without changing the proxy configuration or OSAC UI build.
3. Verify the already-open page still displays the first release.
4. Reload the page and verify the configured plugin list and remote release.

##### Expected Results

- The already-open page continues using the first release until it is reloaded.
- The reload fetches `/api/plugins` and the remote manifest again; the configured plugin ID and frontend URL are unchanged.
- The reloaded page displays the second release identifier while the OSAC UI build and proxy plugin configuration remain unchanged.

### FR-5: Plugin and extension failures are reported and do not break working pages

##### Shared Preconditions

- Two plugin sources are configured.
- One plugin has two route extensions; the second plugin has one working route.
- The first plugin's descriptor can be made unavailable while the second plugin remains available.
- A built-in OSAC UI route is available.
- The test environment can capture browser `console.error` output.

#### TC-FR5-01: Isolate a failed extension from its plugin sibling and built-in routes

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Steps

1. Make one route extension's exposed component fail during load while the sibling extension remains available.
2. Open the failed route, the working sibling route, the second plugin route, and the built-in route.

##### Expected Results

- The extension loader displays an error message in the placement selected for that extension, including when a route boundary catches a component load or render error.
- The sibling extension, second plugin route, and built-in route render successfully.

#### TC-FR5-02: Log an unavailable plugin error and preserve working routes

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Steps

1. Make one configured plugin's descriptor unavailable while leaving the other plugin and built-in routes available.
2. Start a fresh UI session and inspect browser `console.error` output and the available routes.

##### Expected Results

- The browser console contains a plugin-load error for the unavailable configured plugin.
- The other plugin route renders successfully.
- The built-in route renders successfully.

#### TC-FR5-03: Skip a ContextProvider whose module fails to load

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- The application renders inside the context-provider chain.
- A plugin contributes a ContextProvider whose module can be made unavailable.
- A healthy sibling ContextProvider and application content are available.

##### Steps

1. Make the failing ContextProvider's exposed module unavailable.
2. Load the application and capture browser `console.error` output.

##### Expected Results

- The browser console identifies the failed plugin and ContextProvider extension.
- The failed provider is omitted; the healthy sibling provider and application content render.
- No in-UI error alert is rendered for the failed ContextProvider.

#### TC-FR5-04: Skip a ContextProvider that throws while rendering

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- The application renders inside the context-provider chain.
- A plugin contributes a ContextProvider component that resolves successfully but throws during render.
- A healthy sibling ContextProvider and application content are available.

##### Steps

1. Configure the ContextProvider component to throw during render.
2. Load the application and capture browser `console.error` output.

##### Expected Results

- The browser console identifies the failed plugin and ContextProvider extension.
- The failed provider is omitted; the healthy sibling provider and application content render.
- No in-UI error alert is rendered for the failed ContextProvider.

### FR-6: The OSAC UI proxy forwards the user's token to the plugin backend

#### TC-FR6-01: Forward the current user's Keycloak access token, remove browser-supplied credentials, and preserve no-store responses

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

##### Preconditions

- The proxy has the test plugin configured with `backend.url`.
- The OSAC session contains a known Keycloak access token.
- The test plugin backend returns a personalized response with Cache-Control: no-store.
- The test request includes a forged Authorization header and browser-supplied identity/forwarding headers.

##### Steps

1. Send a request to /api/plugin/{id}/resource with the session cookie and forged request headers.
2. Capture the request received by the test plugin backend and the response returned to the browser.

##### Expected Results

- The plugin backend receives Authorization: Bearer followed by the exact Keycloak access token stored in the OSAC session.
- The plugin backend does not receive the forged Authorization or Proxy-Authorization value, the OSAC Cookie header, or browser-supplied Forwarded, X-Forwarded-*, or X-Auth-Request-* values.
- The response through /api/plugin/{id}/* preserves the plugin backend's Cache-Control: no-store header unchanged.

#### TC-FR6-02: Forward no bearer token when the OSAC session has no Keycloak access token

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

##### Preconditions

- The proxy has the test plugin configured with `backend.url`.
- The test plugin backend returns HTTP 401 when the request has no bearer token.

##### Steps

1. Send a request to a configured plugin backend route without a Keycloak access token in the OSAC session.
2. Capture the upstream request and the response returned to the browser.

##### Expected Results

- The plugin backend receives no Authorization header and returns HTTP 401.
- The proxy forwards HTTP 401 and the plugin backend response body to the browser.

### NFR-1: Automated integration coverage exercises plugin loading, access, failures, and plugin backend token forwarding

#### TC-NFR1-01: Report automated plugin integration results in CI

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Steps:** 1. Run the OSAC UI plugin integration job in CI → 2. Inspect the test report and result.
**Expected:** The CI report includes a result for each automated test case in this plan and accurately reports failures.

## Gaps

### Requirement Coverage Gaps

- FR-7 is documentation-only: the requirement to document plugin build/configuration, RFC 1035 plugin ID syntax, HTTPS defaults and the single HTTP opt-out for plugin frontend and backend URLs, CSP source behavior, the absence of a signed-manifest or SRI requirement, enable/disable behavior, route and navigation details, remote trust rules, and the lack of an API compatibility guarantee is delivered as documentation, not runtime behavior. Review the published documentation against those required topics; no behavioral test case applies.

### Interface Change Coverage Gaps

All interface changes are covered by test cases.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 14 |
| Critical | 3 |
| High | 9 |
| Medium | 2 |
| Low | 0 |
| Automated | 14 |
| Manual | 0 |
| Requirements with test cases | 7 / 8 |
| Interface changes with test cases | 6 / 6 |
