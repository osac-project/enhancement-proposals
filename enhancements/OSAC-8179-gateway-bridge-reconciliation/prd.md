# PRD: Gateway bridge reconciliation

Tracking: [OSAC-8179](https://redhat.atlassian.net/browse/OSAC-8179)

## Problem

The `gatewayapi` ingress driver bridges two selectorless Services to the
CIO-managed Gateway's Pod IPs via manually-applied EndpointSlices. Only
the installer maintains them today. A Gateway Pod replacement between
installs leaves the slices pointing at a dead address, and in-cluster
callers time out until someone re-runs the installer. This is a
documented limitation of the experimental mode, but it blocks the
cutover: a mechanism that breaks on a routine Pod replacement cannot be
the default.

## Requirements

1. In-cluster callers must not lose routing when a Gateway Pod is
   replaced, without a reinstall or any manual step.
2. The reconciliation must not require a cluster-admin controller or
   admin credentials after install.
3. The controller must be namespace-scoped, shipped with the chart,
   and managed by Helm's lifecycle (installed, upgraded and removed
   with the release).
4. If the Gateway has zero ready Pods, routing must fail closed (the
   Services exist but route nowhere) rather than serve stale addresses.
5. The controller must not interfere with the installer bridge during
   install, and must adopt the bridge's slices seamlessly on upgrade.
6. The envoy driver and Kind must be unaffected.

## Non-goals

- Dual-stack support (both address families simultaneously) — deferred.
- Removing the envoy driver or the installer bridge.
- Reconciling the static `gatewayAddress` path (it manages its own
   slices).
