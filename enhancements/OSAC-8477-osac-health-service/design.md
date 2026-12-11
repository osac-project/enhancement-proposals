---
title: osac-health-service
authors:
  - eliorerz
creation-date: 2026-12-10
last-updated: 2026-12-10
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8477
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-22-helm-based-installation"
---

# Install Check: `osac-install` Command

> **Hard limit: 200 lines and about 2,000 words.** Target 150 lines. Tables
> count; Mermaid diagrams, code blocks and the YAML frontmatter do not.

A new standalone binary, `osac-install`, runs the chart's existing install
preflight catalog against a live cluster outside `helm install`. It reads
`files/preflight/catalog.yaml` and the default values from the chart version
being checked, so the catalog stays the single source of truth. A Go engine
evaluates the entries; new entries add `phase: post-install` readiness checks and
network reachability probes the Helm engine cannot run. The engine is a library,
so a Job or service can reuse it later without a rewrite. See [PRD](prd.md).

## High-Level Design

```mermaid
flowchart LR
  A[Cloud Infrastructure Admin] --> B[osac-install check]
  C[CI / installer tooling] --> B
  B -->|reads| D[(chart: catalog.yaml, values)]
  B -->|get/list, read-only| E[Hub cluster API]
  B -->|TCP/TLS/HTTP probes| F[PostgreSQL, Kafka, Vault, IdP, registry]
  B --> G[report JSON v1alpha1 + summary]
  H[Helm engine _engine.tpl] -->|reads| D
```

`osac-install` lives in `osac-installer` as a nested Go module (library
`pkg/check`, binary `cmd/osac-install`), built as a static binary and as a
container image. `check --phase pre-install|post-install` takes the chart
(`--chart` as an OCI reference, `.tgz` or directory), values (`-f`, `--set`, with
Helm's merge order), `--namespace` and `--release`. It prints a summary and, with
`-o json`, the report. The chart's catalog gains two optional fields: `phase`
(default `[pre-install]`) and `runs` (default `[helm, cli]`). The Helm engine skips
entries whose `runs` lacks `helm`; every existing entry is unchanged. Shell completion uses Cobra
like the `osac` CLI: static values for `--phase`, `-o` and `--probe-from`; `--skip` completes check
ids from the `--chart` already typed; `--namespace` completes from the kubeconfig.

### Definitions

- **Install preflight**: the chart's render-time check inside `helm install` and
  `helm upgrade` (OSAC-6561).
- **Install check**: the on-demand run of the same catalog by `osac-install`.
- **Report**: `preflight.osac.openshift.io/v1alpha1`, produced by both engines.
- **Verdict**: `ready` (no blocking results, no warnings), `degraded` (warnings or
  non-blocking failures only), `not-ready` (at least one blocking result).

### Guard Rails

1. The catalog is read from the chart being checked and never embedded in the
   binary, so the checked set always matches the chart the admin will install.
2. An entry present in both engines has one meaning: shared fixtures per `kind`
   (cluster objects, values, expected status) run against both engines in CI.
3. The tool reads only. The single exception is the optional probe Job
   (`--probe-from cluster`), created in a namespace the admin names and deleted on exit.
4. Output carries Secret names and keys, never values (same rule as the preflight).
5. A failed read is `unknown` with the missing RBAC rule, never `pass`.
6. A resource that recovers on its own (workload within its rollout grace) is
   `warn`, never blocking.
7. Names the chart derives with Helm helpers (the Secrets the release creates itself) are
   never copied into Go. The chart exposes them as the `osac.preflight.owned` template; the Helm
   preflight and `osac-install` both render it, so there is one list.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `catalog.yaml` | Added optional `phase`, `runs`; new `kinds` below | Chart-internal |
| Report schema | `tier` gains `external`; optional top-level `verdict`; closed otherwise | Public read |
| `osac.preflight.owned` | New chart template (extracted from the preflight context) | Chart-internal |
| Kubernetes API | `get`/`list` on the kinds the checks read; `create`/`delete` Job only with `--probe-from cluster` | Caller's kubeconfig |
| `osac-install` CLI | New: `check`, `probe` (Job entrypoint), `version`, `completion` (bash, zsh, fish, powershell) | Local user |

New kinds: `endpoint-reachable` (TCP, TLS or HTTP; target from values, e.g. external
PostgreSQL host), `workload-ready` (Deployment or StatefulSet of the release
available), `job-complete` (chart hooks, AAP bootstrap). Existing `condition-true`
covers certificates. Exit codes: `0` no blocking result, `1` blocking result, `2`
the run could not complete (bad flags, no chart, no cluster access).

## Observability

N/A: the first step emits a report only. A metrics export is deferred
(see Tech debt); OSAC-6986 is not blocked, because the JSON report is machine-readable.

## Security

- Reads use the caller's kubeconfig; no stored credentials. The minimum RBAC
  (`get`/`list` on the namespaces, nodes, storageclasses, CRDs, configmaps,
  services, endpointslices, deployments, statefulsets, jobs, cert-manager
  certificates and issuers, AAP and Metal3 kinds the catalog reads; `get` on
  named Secrets) is published in the install guide and checked in CI against the kinds
  the catalog names, so an added check cannot silently need new access.
- Endpoint probes send no credentials: TCP connect, TLS handshake or unauthenticated
  HTTP `GET`. Target hostnames appear in the report; they are not secrets.
- Tenant isolation: N/A. The tool runs for the provider, before or around tenant use.

## Scale

Bounded by catalog size: 19 existing entries plus the new ones, tens of API reads, at most
8 concurrent probes. Defaults, all overridable by flag: 5 s per probe, 3 attempts, 5 min total.

## Upgrade and Compatibility

- Charts at or after 0.0.64 carry the catalog; older charts make `check` exit `2`
  with a clear message.
- New catalog fields are optional, and the Helm engine and its catalog ship in one chart,
  so a chart's engine always understands its own catalog. A chart that has the catalog but not
  `osac.preflight.owned` still runs; checks that need the owned list report `unknown`.
- Report schema: today only the chart's own tests and the install guide use it, and the Enclave
  repository does not parse it, so no consumer breaks. The rule from now: while `v1alpha1`,
  adding optional top-level fields or enum values is allowed and consumers must tolerate them;
  removing or renaming a field needs `v1alpha2` and a release note.
- The binary's version tracks the chart version; it warns when run against a newer
  minor chart.

## Deployment

The module is outside `go.work`: adding it would require every Containerfile that copies the
workspace `go.mod` files to copy this one. CI runs its tests with `GOWORK=off`. It is
released as a binary asset and as a container image through `osac-release.yaml`. No
chart change installs it; admins download it. Disconnected sites mirror the image only if they
use `--probe-from cluster`; the binary needs no network except to the cluster and
the probe targets.

## Implementation

- **New:** `osac-installer/pkg/check` (engine, Go ports of the 11 existing kinds,
  3 new kinds, Helm-compatible value merging via the Helm SDK); `cmd/osac-install`;
  shared fixtures under `osac-installer/charts/osac/files/preflight/fixtures/`.
- **Changed:** `catalog.yaml` (new entries, `phase`, `runs`); `_engine.tpl` (skip
  `runs` without `helm`; extract `osac.preflight.owned`); `report.schema.json` (additive);
  `tests.yml`, `ci-tests.yml`, `ci-filters.yml` (a `GOWORK=off` unit leg); release workflow;
  install guide.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| No cluster access or forbidden read | Affected checks `unknown` with the RBAC rule needed | Grant the rule, rerun | Exit `2` if nothing could be read; otherwise a report |
| Probe target unreachable | `fail`, naming host and port | Fix endpoint or network | Blocking before install |
| Probe from host differs from in-cluster path | Report states `from: host` | Rerun with `--probe-from cluster` | Result labeled with its vantage |
| Workload still rolling out | `warn` within grace, then `fail` | Wait and rerun | `degraded`, then `not-ready` |
| Run interrupted | Partial report printed, exit `2` | Rerun | Partial results marked incomplete |

### Gotchas

- `when` and `requiredFor` conditions evaluate against Helm values, so a pre-install
  run needs the admin's values file, or it checks only the chart defaults.
- Helm `lookup` returns empty under `helm template`; the Go engine always reads live,
  so a fixture mismatch between engines is a test bug, not a feature.
- `--probe-from host` cannot see a cluster-only network; the report labels the vantage.
- `osac.preflight.owned` must stay free of `lookup` and `required`: `osac-install` renders it
  with no cluster, only the chart's partials, and the chart's values.
- Completion runs on every Tab: cluster lookups use a 2 s timeout and fail silently, never print
  an error, and never use `--probe-from cluster`.

## Validation Strategy

Unit tests per `kind` with fake clients; cross-engine fixtures (Guard Rail 2); a Kind suite
extending the existing preflight harness; the CaaS, VMaaS and BMaaS e2e lanes run
`check` pre- and post-install. Detail in `testplan.md`.

## Alternatives

- **Subcommand of `osac`** (closed PR #1216). Rejected: that CLI is tenant-facing, and
  a Kubernetes-admin command needs a carve-out.
- **Second Go catalog.** Rejected: duplicates the data, drifts from the chart.
- **Copy the helper-derived names into Go.** Rejected: the names depend on the release name and
  values, so the copy drifts silently.
- **Add the module to `go.work`.** Rejected: every image build that lists the workspace modules
  would also need this one, for a tool none of them uses.
- **Put the code in the fulfillment-service module.** Rejected: its images would carry the Helm
  SDK, and it would repeat the tenant-CLI carve-out.
- **Service first.** Rejected: cannot validate a cluster before OSAC exists.
- **Prometheus rules and blackbox probes.** Rejected: no pre-install run, no per-check fix.
- **In-cluster hook only.** Rejected: runs only during install.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Service or Job mode (heavy checks, API for OSAC-6986) | To be created | Trigger: 6986 needs an API |
| Metrics export | To be created | Secondary goal |
| Upgrade-readiness check | To be created | Out of PRD scope |

## Open questions

1. Can `test-preflight-render.py` consume the shared fixtures, or does the Helm side need
   a second harness? Owner: author.
2. Release workflow placement for the binary and image. Owner: author.
3. Which kinds does BMaaS need beyond OSAC-6796 (BMC virtual media)? Owner: BMaaS
   maintainers.
