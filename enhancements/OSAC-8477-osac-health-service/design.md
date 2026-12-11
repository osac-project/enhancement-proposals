---
title: osac-health-service
authors:
  - eliorerz
creation-date: 2026-12-10
last-updated: 2026-12-11
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8477
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-22-helm-based-installation"
---

# Install Check: `osac-install` Command

`osac-install` is a new standalone binary that runs the chart's install
preflight catalog against a live cluster, outside `helm install`. It reads
`files/preflight/catalog.yaml` and the default values from the chart being
checked, so the catalog stays the only list of checks. A Go engine evaluates the
entries; new entries add post-install readiness checks and network probes the
Helm engine can't run. The engine is a library, so a Job or service can reuse it
later. See the [PRD](prd.md).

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

The code lives in `osac-installer` as its own Go module (library `pkg/check`,
binary `cmd/osac-install`), built as a static binary and a container image.
`check --phase pre-install|post-install` takes the chart (`--chart`: an OCI
reference, a `.tgz` or a directory), values (`-f`, `--set`, merged as Helm
merges them), `--namespace` and `--release`. The output is a text summary,
colored on a terminal (`--color auto|always|never`, `NO_COLOR` honored). The
global `-o json` flag, or `--json`, prints the report instead, and errors become
JSON too. The catalog gets two optional fields: `phase` (default `[pre-install]`)
and `runs` (default `[helm, cli]`). The Helm engine skips entries whose `runs`
lacks `helm`; existing entries don't change. Shell completion uses Cobra, as the
`osac` CLI does: fixed values for flags like `--phase` and `-o`, check ids for
`--skip` from the `--chart` typed so far, and namespaces from the kubeconfig.

### Definitions

- The **install preflight** (OSAC-6561) runs in `helm install`; the **install
  check** runs the same catalog on demand. Both write the same report.
- **Verdict**: `ready` (every result passes), `degraded` (no blocking result,
  but a warning, an `unknown` or a non-blocking failure), `not-ready` (at least
  one blocking result). Exit `0` covers `ready` and `degraded`.

### Guard Rails

1. The catalog is read from the chart being checked, never embedded in the
   binary, so the checks match the chart the admin will install.
2. An entry both engines run means the same in each. Shared fixtures per `kind`
   run against both engines in CI.
3. The tool only reads, except for the optional [probe Job](#probe-job), which
   lives only for the run and is removed at its end.
4. Output has Secret names and keys, never values, as in the preflight.
5. A failed read is `unknown`, with the RBAC rule it needed, never `pass`.
6. A resource that may recover (a workload in its rollout grace) is `warn`.
7. Names the chart derives with Helm helpers (the Secrets the release creates)
   are never copied into Go. The chart exposes them as the
   `osac.preflight.owned` template, which the Helm preflight and `osac-install`
   both render, so there is one list.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `catalog.yaml` | Added optional `phase`, `runs`; new `kinds` below | Chart-internal |
| Report schema, `osac.preflight.owned` | `tier` gains `external`, optional top-level `verdict`; the template is new, extracted from the preflight context | Public read, chart-internal |
| Kubernetes API | `get`/`list` on the kinds the checks read; Job, pod and pod log access only with `--probe-from cluster` | Caller's kubeconfig |
| `osac-install` CLI | New: `check`, `probe` (Job entrypoint), `version`, `completion`; global `-o`/`--json`, `--color` | Local user |

Exit codes: `0` no blocking result, `1` at least one blocking result, `2` the
run could not complete. New kinds are `endpoint-reachable`, `workload-ready` (a
Deployment or StatefulSet of the release is available) and `job-complete` (chart
hooks, AAP bootstrap). The existing `condition-true` covers certificates.

### `endpoint-reachable`

It tests the network path to an external service. It never sends credentials.

```yaml
- id: external-postgres-reachable
  kind: endpoint-reachable
  hostPath: externalDatabase.host   # value paths; the port falls back to defaultPort
  portPath: externalDatabase.port
  defaultPort: 5432
  protocol: tls                     # tcp | tls | http
  caConfigMapPath: global.tls.caConfigMap   # extra CAs for tls and http (optional)
  path: /healthz                    # http only: the GET path, default /
  expect: "200-399,401,403"         # http only: accepted status codes (this is the default)
```

- `tcp` passes when a connection opens. `tls` also needs a handshake with a
  certificate that chains to the system roots or the ConfigMap CA, isn't expired
  and matches the host name. `http` adds a `GET` to `tls` for `https`; 401 and
  403 count as accepted, because no credentials are sent.
- A probe gets 5 s per attempt and 3 attempts, and fails only if all fail. The
  result names the check id, `host:port` and the cause (`dns`, `refused`,
  `timeout`, `untrusted-certificate`, `hostname-mismatch`, `expired`,
  `unexpected-status`), with the catalog's remediation. A pass means reachable
  and trusted, not that OSAC's credentials work (out of scope in the PRD).
- The result says `from: host` or `from: cluster`. A pass from the host says it
  doesn't show the cluster can reach the endpoint, and a failure from the cluster
  is never softened by a pass from the host.

### Probe Job

`--probe-from cluster` runs the probes in a pod, as the workloads see them. Each
run creates one Job named with a run id, in the namespace given by
`--probe-namespace`. It uses the `default` ServiceAccount with no token mounted
and runs `osac-install probe`, which takes the targets as arguments and prints
one JSON document that the CLI reads from the pod log.

| Event | Result |
|---|---|
| Normal exit, or `SIGINT`/`SIGTERM` | The CLI deletes its own Job, with a 10 s limit, and exits (`2` if interrupted) |
| CLI killed or crashed | The Job stops at `activeDeadlineSeconds` (the run timeout) and is removed `ttlSecondsAfterFinished` (300 s) later |
| Stale Jobs from earlier runs | A run deletes only labeled (`app.kubernetes.io/managed-by=osac-install`) Jobs whose `expires-at` annotation, set to creation plus deadline plus TTL, has passed. A Job of a run still going, here or elsewhere, is never touched |

An orphan lasts at most the run timeout plus 300 s. The CLI needs `create`,
`get` and `delete` on Jobs, `list` on pods and `get` on `pods/log` there.

## Observability

N/A: the first step only produces a report. Metrics export is deferred (Tech
debt); OSAC-6986 isn't blocked, because the JSON report is machine-readable.

## Security

- Reads use the caller's kubeconfig; no credentials are stored. The minimum RBAC
  (`get`/`list` on the kinds the catalog reads, `get` on named Secrets) is in the
  install guide, and CI checks it against the catalog.
- Endpoint probes send no credentials, and hostnames in the report aren't secrets.
- Tenant isolation: N/A. The tool runs for the provider.

## Scale

19 existing entries plus the new ones: tens of API reads and at most 8
concurrent probes. A run takes 5 min at most; flags override the limits.

## Upgrade and Compatibility

- Charts from 0.0.64 on carry the catalog; with an older one `check` exits `2`
  and says why. The new catalog fields are optional and the Helm engine ships
  with its catalog, so an engine always understands it. Without
  `osac.preflight.owned`, checks that need it report `unknown`.
- Only the chart's tests and the install guide parse the report today (Enclave
  doesn't). While it is `v1alpha1`, adding optional top-level fields or enum
  values is allowed and consumers must tolerate them; removing or renaming a
  field needs `v1alpha2` and a release note.
- The binary's version follows the chart's and warns on a newer minor chart.

## Deployment

The module is outside `go.work`, which would otherwise change every Containerfile
that copies the workspace `go.mod` files; CI tests it with `GOWORK=off`. A new
job in `osac-build-and-publish.yaml` (behind `osac-release.yaml` and the nightly
build) attaches the binary to the GitHub release and publishes the image, in
release mode only. The chart doesn't install it; admins download it, and a
disconnected site mirrors the image only for `--probe-from cluster`.

## Implementation

- **New:** `osac-installer/pkg/check` (the engine: Go ports of the 11 existing
  kinds, 3 new kinds, Helm-SDK value merging), `cmd/osac-install`, and shared
  fixtures under `osac-installer/charts/osac/files/preflight/fixtures/`.
- **Changed:** `catalog.yaml`; `_engine.tpl` (honor `runs`, extract
  `osac.preflight.owned`); `report.schema.json` (additive); the CI workflows (a
  `GOWORK=off` unit leg); the release workflow; the install guide.
- **BMaaS:** its catalog entries use existing kinds, and BMC virtual media access
  (OSAC-6796) will be an `endpoint-reachable` entry, so no BMaaS kind is added.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| No cluster access or forbidden read | The affected checks are `unknown`, with the RBAC rule needed | Grant the rule, rerun | Exit `2` if nothing could be read, otherwise a report |
| Workload still rolling out | `warn` within grace, then `fail` | Wait and rerun | `degraded`, then `not-ready` |
| Run interrupted | A partial report is printed, exit `2` | Rerun | Results marked incomplete |

### Gotchas

- `when` and `requiredFor` use Helm values, so a pre-install run needs the
  admin's values file or it checks only the chart defaults.
- Helm's `lookup` returns nothing under `helm template` while the Go engine reads
  live, and `osac.preflight.owned` must avoid `lookup` and `required` because
  `osac-install` renders it with no cluster.

## Validation Strategy

Each guard rail has a scenario in `testplan.md`: engines agree (rail 2, TC-03),
no secret value in any output (rail 4, TC-09), a failed read is `unknown` (rail
5, TC-01), a recovering workload is `warn` (rail 6, TC-07), one owned list (rail
7, TC-16), Probe Job cleanup (TC-08). Lane wiring (OSAC-8938) and the
disconnected lane (OSAC-8939) are not covered until those tickets land.

## Alternatives

- **Subcommand of `osac`** (closed PR #1216): that CLI is for tenants, and an
  admin command would need a carve-out.
- **A second catalog in Go**, or **copying helper-derived names into Go**: both
  drift from the chart.
- **Add the module to `go.work`**, or **put the code in fulfillment-service**:
  every image build would have to list the module, or its images would carry the
  Helm SDK, for a tool they don't use.
- **Service first**, **Prometheus blackbox probes** or **an in-cluster hook
  only**: none runs before the install, and the probes give no per-check fix.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Service or Job mode (heavy checks, API for OSAC-6986) | [OSAC-8935](https://redhat.atlassian.net/browse/OSAC-8935) | Trigger: 6986 needs an API |
| Metrics export | [OSAC-8936](https://redhat.atlassian.net/browse/OSAC-8936) | Secondary goal |
| Upgrade-readiness check | [OSAC-8937](https://redhat.atlassian.net/browse/OSAC-8937) | Out of PRD scope |

## Open questions

None. Shared fixtures run on both engines only in the Kind suite; the offline
render suite never sees live objects and stays as it is.
