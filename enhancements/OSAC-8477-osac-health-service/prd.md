# Install Check: Verify an OSAC Environment Before and After Installation

| Field       | Value                                              |
|-------------|----------------------------------------------------|
| Author(s)   | Elior Erez                                         |
| Jira        | [OSAC-8477](https://redhat.atlassian.net/browse/OSAC-8477) |
| Date        | 2026-12-10                                         |

## Problem Statement

A Cloud Infrastructure Admin installs OSAC with Helm. Since chart 0.0.64 the
chart has an **install preflight**: it runs inside `helm install` and
`helm upgrade`, and stops the install with a report if the cluster lacks
something the Kubernetes API can show, like a supported OpenShift version, an
operator or CRD, or a required Secret. That works, but only at install time and
only for what the API can see.

So three things are missing today.

The admin can't ask before installing. The preflight can't run on its own, so
an admin finds out an environment can't work after starting an install, often
after a Helm timeout.

Nothing outside the cluster is checked. An external PostgreSQL, Kafka, Vault,
identity provider, or the image registry or mirror can be unreachable or
misconfigured, and the admin hears about it from a crash-looping pod.

And there's no answer after the install. "Is this deployment ready?" means
reading pods and logs by hand, and Enclave, CI and support each keep their own
partial checks.

If we leave this alone, installs keep failing late with causes buried in logs.
We also can't say how often or why, because nobody measures the first-attempt
install success rate or the time it takes to diagnose a failed install.

The **install check** is the same set of checks run on demand against one OSAC
environment, outside an install, both before OSAC is installed and after.

**How we'll know it worked.** Two measures: the share of installs that succeed
on the first attempt (no retry caused by a prerequisite problem), and the time
from a failed install to its identified cause. Neither has a baseline yet, and
each needs its own data.

For the first-attempt share we count each install once, including those that
never succeed, and divide the ones that succeeded first time by that count, over
the same period. The sources are the run history of the CaaS, VMaaS and BMaaS
e2e lanes and the Enclave installs. The 90-day window and the 15-to-20 sample
size are provisional: 90 days spans several chart releases, and 15 to 20 is what
one person can analyze by hand. We keep them unless the first data shows too few
installs. For the diagnosis time we take the last 15 to 20 failed or retried
installs (CI lanes, Enclave runs, support threads) and record what failed, how
it was found, how long that took, and whether a before-install or
after-install check would have caught it. The sample is the most recent
failures, not a random one, so it shows what fails today and doesn't claim to
represent every install. After release the same record notes whether the check
report was used, so a drop in diagnosis time is credited to the check only for
those installs. Targets get set once both baselines are attached here.

## In Scope

- A Cloud Infrastructure Admin or Cloud Provider Admin checks one OSAC
  environment on demand, without installing OSAC, in two situations: before
  installation (prerequisites) and after installation (readiness).
- Both work in connected and disconnected environments, and cover the services
  the admin enables (BMaaS, CaaS, VMaaS) plus the Core and metering parts. No
  MaaS-specific check exists today, so for MaaS the Core checks are what apply.
- The result lists what the check found in the environment, as far as the
  checks need it. It is not a separate inventory.
- The Feature ships in three increments, in this order, and each is usable on
  its own: first, the existing install preflight checks run on demand before
  installation; second, reachability checks for the external services; third,
  the after-installation verdict. They are one Feature because they use the
  same checks, the same result and the same way of running it.

## Out of Scope

- Continuous or scheduled monitoring, alerting, availability and SLA metrics,
  and tenant-facing health. These belong to OSAC-6986.
- A standalone environment inventory view. That can be a later Feature if the
  result isn't enough for troubleshooting.
- Checking whether an existing deployment is ready to upgrade.
- Checking that the credentials OSAC is configured with are accepted by an
  external service. The check shows that the service is reachable and that its
  certificate is trusted, not that a login would work.
- Automated remediation, root-cause analysis and runbooks.
- Replacing the install preflight. It stays the gate inside `helm install` and
  `helm upgrade`.
- Making each OSAC service expose metrics and health endpoints, and collecting
  metrics (OSAC-6980).
- Checks run on behalf of tenants, and the health of resources tenants
  provisioned.

## User Stories

### Before installation

- As a Cloud Infrastructure Admin, I want to check an environment against the
  prerequisites of the services I plan to enable, and only those, without
  installing anything, so that I find and fix an unsupported OpenShift version,
  a missing operator or CRD, or a missing Secret before I start an install, and
  requirements of services I don't use don't block me. A problem the install
  preflight would report shows up under the same name and with the same fix, so
  that I learn one vocabulary. On a cluster missing a required operator, the
  check fails before installation and names the operator.
- As a Cloud Infrastructure Admin, I want the check to confirm that the
  external services OSAC will use (PostgreSQL, Kafka, Vault, the identity
  provider, and the image registry or mirror) can be reached, that their
  certificates are trusted and match the host name, and that something answers
  with the expected protocol, so that a bad endpoint doesn't first show up as a
  crash-looping pod. A failure names the service and the endpoint. A pass means
  the service is reachable, not that OSAC's credentials work.
- As a Cloud Infrastructure Admin, I want the result to say where the external
  service was tested from, so that I know whether it was my machine or the
  cluster. A service that my machine can reach but the cluster can't is never
  reported as passing for OSAC.

### After installation

- As a Cloud Infrastructure Admin or Cloud Provider Admin (both have the cluster
  access the check needs), I want to verify an installed deployment on demand
  and get one verdict with each failing item and what to do about it, so that I
  can tell whether OSAC is usable without reading pods and logs. The verdict is:
  - **ready** when every check that applies to the enabled services passes;
  - **not ready** when at least one check that an enabled service requires
    fails. A required component that is missing or scaled to zero is not ready,
    and the result names the component;
  - **degraded** otherwise: nothing required fails, but some check warns, can't
    be determined, or fails without blocking. A component that is still rolling
    out is degraded for up to 10 minutes after its rollout started, then not
    ready. The 10 minutes is a wall-clock limit of this check, provisional and
    chosen near the Kubernetes default progress deadline; it applies to each
    component on its own and the admin can change it. A rollout that is still
    progressing after it is reported as not ready.

### Both situations

- As a Cloud Infrastructure Admin, I want to run both checks in a disconnected
  environment with a mirrored registry and no internet access, because that is
  where installs are hardest.
- As a Cloud Infrastructure Admin, I want the result as a readable summary and
  also in a machine-readable form, so that I can attach it to a support request
  and CI and installation tooling can act on it.
- As a Cloud Infrastructure Admin, I want the check to leave the environment as
  it found it and never show secret values, so that I can run it on a
  production cluster and share the output. Anything temporary the check needs is
  removed when it finishes, and running it twice leaves every resource
  unchanged.

## Assumptions

- The admin can run the check from somewhere that reaches the cluster and the
  external services OSAC will use. We haven't verified this for disconnected
  sites.
- The prerequisites the install preflight already knows are the starting set.
  External-service reachability and the after-install verdict are new.
- OSAC-6986 needs health and install state from this work, not tenant-facing
  views. We still have to confirm that with the Feature's owner, and ask
  whether they need only metrics or also a queryable interface.
- The baseline analysis of failed installs isn't done and may change which
  prerequisites matter most.

## Dependencies

- **Install preflight (OSAC-6561):** defines the problem names and fixes this
  check reuses. It remains the install-time gate.
- **Health and Availability Monitoring (OSAC-6986):** consumes install and
  environment health. Seen from the admin's side, this Feature answers "can I
  install, and did it install correctly", and OSAC-6986 answers "is it
  available now, and for which tenant".
- **Enclave, e2e CI lanes and support:** consumers of the result. Enclave is one
  consumer of an OSAC installation among several, and its own schema check of
  installer values stays separate.
- **Service-specific prerequisites tracked elsewhere:** registry access as a
  provisioning gate (OSAC-6653) and access to BMC virtual media (OSAC-6796).
