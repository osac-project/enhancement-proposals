---
title: gateway-bridge-reconciliation
authors:
  - obochan-rh
creation-date: 2026-12-15
last-updated: 2026-12-15
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8179
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-7920-external-keycloak-install"
---

# Gateway bridge reconciliation

> **Hard limit: 200 lines and about 2,000 words.** Target 150 lines.

The `gatewayapi` ingress driver bridges the selectorless `fulfillment-api`
and `fulfillment-internal-api` Services to the CIO-managed Gateway's Pod
IPs via manually-applied EndpointSlices. Today only the installer
maintains them, so a Gateway Pod replacement between installs leaves the
slices pointing at a dead address and in-cluster callers time out. This
design adds an in-namespace reconciliation loop, shipped with the chart,
that watches the Gateway's Pod set and keeps the slices correct without
a reinstall, a cluster-admin controller, or any manual step.

## High-Level Design

The chart renders a small Go binary — the **bridge controller** — as a
Deployment in the release namespace, next to the API services it
maintains. It watches the Gateway's Pods — their readiness and IP
addresses — and rewrites the `fulfillment-api-gateway` and
`fulfillment-internal-api-gateway` EndpointSlices whenever the set of
ready Gateway Pod IPs changes. The Gateway's `status.addresses` carries
the load-balancer address, which does not change when a Pod is
replaced; the controller must read the Pod IPs themselves. This
requires cross-namespace Pod read access (a Role in the gateway
namespace granting `get/list/watch` on Pods), which is the minimum
viable permission set for the reconciliation to work.

```
┌──────────────────────────────────────────────────┐
│ release namespace (osac)                         │
│                                                  │
│  ┌────────────────────────────────────────────┐  │
│  │ bridge controller Deployment              │  │
│  │                                            │  │
│  │  watch: Gateway Pods (ready IPs)          │  │
│  │  write: EndpointSlices (2)                │  │
│  │  RBAC:  Role                              │  │
│  │    create/get/patch                       │  │
│  │    endpointslices +                       │  │
│  │    endpointslices/restricted              │  │
│  │    in discovery.k8s.io                    │  │
│  └────────────────┬───────────────────────────┘  │
│                   │                              │
│  fulfillment-api ─┤ selectorless Service         │
│  fulfillment-     │  ↕ slices route traffic      │
│  internal-api ────┘                              │
│                                                  │
└──────────────────────────────────────────────────┘
                   │
                   ▼
       openshift-ingress (platform-managed)
       Gateway Pod IPs (change on replacement)
```

The controller uses server-side apply with its own field manager, the
same one the installer bridge uses, so a handoff between the two is
seamless: whichever writes last owns the slices. A periodic resync
(every 60 seconds) re-reads the Gateway's Pod state and converges even
if a Pod event was missed — covering the install window where the
installer bridge and the controller write concurrently.

### Definitions

- **Installer bridge**: the `gateway-bridge.sh` script the installer runs
  alongside `helm install --wait`. Applies the initial slices with the
  installing admin's credentials. Pre-reconciliation.
- **Bridge controller**: the new in-namespace Deployment this design
  adds. Owns the slices from install onward.
- **CIO Gateway**: the OpenShift Cluster Ingress Operator-managed
  Gateway (embedded Sail/Istio). Its Pod IPs are the addresses the
  slices point at.

### Guard Rails

1. The controller never writes outside the release namespace.
2. The slices' names, labels and port definitions are immutable between
   writes; only the endpoint addresses change.
3. The controller is idempotent: writing the same address set is a
   no-op.
4. On crash or restart the controller re-reads the Gateway's Pod state
   and converges; no local state survives.
5. The controller never creates or deletes the Services themselves —
   Helm owns those.
6. Empty slices are written only after a successful, fully synced
   Pod observation reports zero ready Pod IPs. A failed or incomplete
   read (informer not synced, API unreachable) keeps the last-known
   addresses — it never writes empty, because removing routing while
   ready Pods exist is worse than serving stale addresses.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `discovery.k8s.io/v1 EndpointSlice` (2, in release ns) | created/patched by the controller | the controller's ServiceAccount, via a Role granting `create/get/patch` on both `endpointslices` and `endpointslices/restricted` in `discovery.k8s.io` — the base resource for the ordinary API requests, the subresource for the cross-namespace address admission |
| `gateway.networking.k8s.io/v1 Gateway` (in gateway namespace) | read-only watch | `get/list/watch` on Gateways in the gateway namespace (Role in that namespace, bound via RoleBinding) |
| `v1 Pod` (in gateway namespace) | read-only watch, filtered by the CIO's Gateway Pod labels | `get/list/watch` on Pods in the gateway namespace (same Role as above) |

The `endpointslices/restricted` subresource is OpenShift's
RestrictedEndpointsAdmission escape hatch: it authorizes writing endpoint
addresses that belong to Pods outside the writer's namespace. The CIO
Gateway's Pods live in `openshift-ingress`; the controller writes in the
release namespace. Without the subresource permission, the admission
controller rejects the write. The Role is namespace-scoped — no
ClusterRole, no cluster-admin.

A Role in the gateway namespace grants the Gateway watch, bound to the
controller's ServiceAccount via a RoleBinding — created by the chart
alongside the controller.

## Observability

A `/healthz` endpoint, INFO-level logs (slice names, address count,
operation) and a `bridge_reconcile_total` metric counting by result.

## Security

The controller's ServiceAccount holds exactly the permissions above.
It never reads Secrets, never writes ConfigMaps, and never touches
resources outside the two slices, the Gateway object, and the Gateway's
Pods (read-only, in the gateway namespace). The slices carry only IP
addresses and port numbers — no credentials, no tenant data.

The installer bridge's admin credentials are no longer needed after the
controller is running; the initial slice write can be done by the
controller itself (it starts before the workloads need the Services).
The installer bridge remains as a bootstrap fallback for the
`static gatewayAddress` path and for Kind, where the CIO Gateway
doesn't exist and the controller doesn't render.

## Scale

One controller per release namespace; watches one Gateway object.
Reconciliation is O(number of Gateway addresses) — typically 1-3.
No scaling concerns.

## Upgrade and Compatibility

On upgrade from a pre-controller release, the installer bridge's slices
already exist. The controller adopts them via server-side apply (same
field manager) and converges. No migration step.

On downgrade (controller removed), the installer bridge's slices remain
with their last-written addresses. The limitation returns (Pod
replacement isn't followed) but nothing breaks immediately.

## Deployment

Rendered when `ingress.driver: gatewayapi` and no static
`gatewayAddress` is set. Not rendered for envoy, the static-address
path, or Kind.

## Implementation

- **New:** `fulfillment-service/charts/service/templates/gateway-api/controller.yaml`
  — the Deployment, ServiceAccount, Role and RoleBinding.
- **New:** the controller binary — a small Go program using
  controller-runtime or plain client-go informers, living in
  `fulfillment-service/internal/cmd/bridge-controller/`.
- **Changed:** the installer bridge (`gateway-bridge.sh`) — keeps
  working as today; the controller takes over after install. No change
  to the script itself.
- **Changed:** the chart values — no new values; the controller renders
  under the existing `ingress.driver: gatewayapi` gate.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Gateway Pod replaced | controller updates slices within seconds | automatic | brief blip (new Pod's readiness probe), then traffic resumes |
| Controller Pod crash | slices keep last-written addresses (stale but present) | controller restarts, re-reads, converges | same as today without the fix |
| Controller can't reach the API | retries with backoff | eventual convergence | no effect until the Gateway changes |
| Gateway has zero ready Pods | controller writes empty slices | Gateway recovers, controller converges | in-cluster callers time out (fail-closed) |

### Gotchas

- The `endpointslices/restricted` subresource permission is required
  for cross-namespace Pod addresses. Without it,
  RestrictedEndpointsAdmission rejects the write with an authorization
  error — verified live on the edge-16 lab.
- The controller must read the **Gateway's Pod IPs**, not
  `status.addresses` — the status field carries the load-balancer
  address, which does not change on Pod replacement. Cross-namespace
  Pod read access is required and is the minimum viable permission.
- Server-side apply with the same field manager as the installer
  bridge is required for the adoption to be seamless; a different
  manager would conflict.
- The single-address-family limitation remains: the controller writes
  one address type (IPv4 or IPv6) derived from the Gateway's addresses,
  not both.

## Validation Strategy

- **helm-unittest**: the controller's Deployment, ServiceAccount,
  Role and RoleBinding render in gatewayapi mode; don't render in
  envoy mode, on Kind, or with a static `gatewayAddress` set.
- **Live (edge-16)**: kill the Gateway Pod, verify the slices re-point
  and traffic recovers within 30 seconds; restart the controller Pod,
  verify it converges without a re-install.

## Alternatives

- **Fold into the CIO Gateway controller.** Not possible — the CIO is
  a platform operator we don't control; it has no knowledge of OSAC's
  Services.
- **A cron/loop in the installer.** Requires the installer to stay
  running, which contradicts the "no cluster-admin controller"
  constraint and the chart-owned lifecycle.
- **A mutating webhook.** Over-engineered for a two-object watch loop;
  adds admission-chain complexity and failure modes.
- **The static `gatewayAddress` path.** Shifts the problem to the
  operator and doesn't work for the default install path.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Dual-stack support (both address families simultaneously) | OSAC-8179 | The single-family limitation is documented; dual-stack needs a slice-per-family design the current Gateway API shape doesn't express cleanly |
| Envoy-driver equivalent (if ever needed) | N/A | The envoy driver uses selector-based Services; no bridge to reconcile |

## Open questions

None — the mechanism, RBAC shape and adoption path are settled. The
constraint (endpointslices/restricted) was verified live on edge-16
and against the OpenShift source.
