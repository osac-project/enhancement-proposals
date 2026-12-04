# Install OSAC CRDs Separately from the Platform Package

| Field       | Value   |
|-------------|---------|
| Author(s)   | eerez |
| Jira        | https://redhat.atlassian.net/browse/OSAC-8632 |
| Date        | 2026-12-04 |

## Problem Statement

Today a Cloud Infrastructure Admin installs OSAC with one umbrella Helm package that also
installs all 16 OSAC CRDs (14 core, 2 bare metal). The bare metal CRDs are always installed;
only the core ones can be switched off.

This blocks listing OSAC in the OpenShift Helm chart catalog as a Red Hat contribution. The
catalog rejects any chart that contains CRDs. The catalog maintainers confirmed (2026-12-04)
that a Red Hat associate can bypass the check, but the chart is then classified as a community
contribution. They recommend keeping CRDs out of the chart and documenting them as a separate
install step. Without a listing, administrators cannot discover OSAC from the OpenShift console.

Tenant Admins and Tenant Users are not affected.

## In Scope

- The OSAC platform package submitted to the catalog contains no CRDs and passes the catalog's
  CRD check without an exception.
- Installing OSAC is a documented two-step flow: CRDs first, from their own published package
  released with the platform, then the platform. Upgrade follows the same order.
- If the CRDs are missing, the platform install stops and names the missing CRDs and the step
  that installs them.
- The two-step flow works in disconnected environments: the CRD package is in the list of
  artifacts to mirror.
- Administrators who manage CRDs through their own process (GitOps, change control) can do so
  for the core and bare metal CRDs alike.
- Unchanged: uninstalling OSAC keeps the CRDs and everything created from them.
- Release notes list the CRD package version. Install guides and existing automated installs
  (nightly, CI) are updated to the new flow.

## Out of Scope

- Submitting to the catalog and the other verification gates (certified images, required
  values, cluster-based chart tests, the CSI driver chart); these stay in OSAC-8632.
- Installing OSAC through an operator or OLM bundle.
- Any change to CRD schemas or API versions.
- Making the bare metal CRDs conditional on bare metal being used.

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want OSAC listed in the OpenShift Helm catalog as a Red Hat
  chart, so that I can discover and install it from the cluster I already use.
- As a Cloud Infrastructure Admin, I want to install the CRDs as a separate step before the
  platform, so that I decide when cluster-wide API definitions change, including on upgrade.
- As a Cloud Infrastructure Admin, I want the platform install to stop with a message naming the
  missing CRDs, so that a skipped step never leaves a half-installed platform.
- As a Cloud Infrastructure Admin, I want to manage the core and bare metal CRDs through my own
  GitOps process, so that all cluster-wide definitions are managed in one place.
- As a Cloud Infrastructure Admin, I want the CRD package in the disconnected mirror list, so
  that the two-step install works offline.

## Assumptions

- **Accepted cost:** install and upgrade gain one step, because CRDs are no longer applied with
  the platform. This is the price of a Red Hat catalog listing and is the main item for approval.
- The maintainers' guidance comes from their written answer and has not been checked against the
  catalog's published documentation.
- The CRD packages are already built, signed and published by the release pipeline, so no new
  distribution channel is needed. Only nightly and CI automation need updating; this has not been
  checked across all repositories.

## Dependencies

- **OSAC-8632 (Helm catalog epic):** the listing this PRD unblocks; its other gates stay open.
- **OSAC-1959 (consolidated release):** the CRD package version must appear in the release
  manifest and notes.
- **Disconnected installation work:** carries out the mirror-list requirement.
