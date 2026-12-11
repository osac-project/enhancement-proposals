# Install Check: Verify an OSAC Environment Before and After Installation

| Field       | Value                                              |
|-------------|----------------------------------------------------|
| Author(s)   | Elior Erez                                         |
| Jira        | [OSAC-8477](https://redhat.atlassian.net/browse/OSAC-8477) |
| Date        | 2026-12-10                                         |

## Problem Statement

A Cloud Infrastructure Admin installs OSAC with Helm. The chart's **install
preflight** (shipped in chart 0.0.64 and later) runs inside `helm install` and
`helm upgrade` and stops the install with a report when the cluster is missing
something it can see, such as an unsupported OpenShift version, a missing
operator or CRD, or an absent required Secret. That is the end-to-end
experience today, and it covers what the Kubernetes API can show at install
time.

Three gaps remain:

- **No way to ask before installing.** The install preflight cannot run on its
  own. An admin learns that an environment cannot work only after starting an
  install, and often only after a Helm timeout.
- **Nothing outside the cluster is checked.** An external PostgreSQL, Kafka,
  Vault, identity provider, or the image registry or mirror can be unreachable
  or misconfigured, and the admin finds out from a crash-looping pod.
- **No answer after the install.** "Is this deployment ready?" means reading
  pods and logs by hand. Enclave, CI and support each keep their own partial
  checks.

When this is not addressed, installs keep failing late with causes buried in
logs, and nobody can say how often or why, because neither the first-attempt
install success rate nor the time to diagnose a failed install is measured
today.

The **install check** introduced by this PRD closes these gaps: an on-demand
check of one OSAC environment, run outside an install, before OSAC is
installed and after.

**How success is measured.** Two measures: the share of installs that succeed
on the first attempt (no retry caused by a prerequisite problem), and the time
from a failed install to its identified cause. Neither has a baseline. The
baseline is taken from the last 15 to 20 failed or retried installs (CI lanes,
Enclave runs, support threads), classified by what failed, how it was found,
how long it took, and whether a before-install or after-install check would
have caught it. Targets are set once that baseline is attached to this PRD.

## In Scope

- A Cloud Infrastructure Admin or Cloud Provider Admin checks one OSAC
  environment on demand, without installing OSAC, in two situations: before
  installation (prerequisites) and after installation (readiness).
- Both situations apply to connected and disconnected environments, and cover
  the services the admin enables (BMaaS, CaaS, VMaaS, MaaS) together with Core.
- The result lists what the check found in the environment, to the extent the
  checks need it. It is not a separate inventory.

## Out of Scope

- Continuous or scheduled monitoring, alerting, availability and SLA metrics,
  and tenant-facing health. These belong to OSAC-6986.
- A standalone environment inventory view. A later Feature, if the result
  proves insufficient for troubleshooting.
- Checking readiness for upgrading an existing deployment.
- Automated remediation, root-cause analysis and runbooks.
- Replacing the install preflight. It remains the gate inside `helm install`
  and `helm upgrade`.
- Making each OSAC service expose metrics and health endpoints, and collecting
  metrics (OSAC-6980).
- Checks run on behalf of tenants, and the health of tenant-provisioned
  resources.

## User Stories

### Before installation

- As a Cloud Infrastructure Admin, I want to check an environment against the
  prerequisites of the services I plan to enable without installing anything,
  so that an unsupported OpenShift version, a missing operator or CRD, or a
  missing Secret is found and fixed before I start an install.
- As a Cloud Infrastructure Admin, I want the check to cover only the services
  I enable, so that I am not blocked by requirements of services I do not use.
- As a Cloud Infrastructure Admin, I want the check to confirm that the
  external services OSAC will use (PostgreSQL, Kafka, Vault, the identity
  provider, and the image registry or mirror) are reachable from my
  environment, so that I do not discover a bad endpoint from a crash-looping
  pod.
- As a Cloud Infrastructure Admin, I want a problem the install preflight would
  report to appear under the same name and with the same fix, so that I learn
  one vocabulary.

### After installation

- As a Cloud Infrastructure Admin or Cloud Provider Admin, I want to verify an
  installed deployment on demand and get one verdict (ready, degraded or not
  ready) with each failing item and what to do about it, so that I can tell
  whether OSAC is usable without reading pods and logs.

### Both situations

- As a Cloud Infrastructure Admin, I want to run both checks in a disconnected
  environment, so that I can use them where installs are hardest.
- As a Cloud Infrastructure Admin, I want the result as a readable summary and
  also in a machine-readable form, so that I can attach it to a support request
  and so that CI and installation tooling can act on it.
- As a Cloud Infrastructure Admin, I want the check to change nothing in the
  environment and never show secret values, so that I can run it on a
  production cluster and share the output.

### Acceptance scenarios

- A prepared cluster with all prerequisites passes before-install verification
  with no blocking problems.
- A cluster missing a required operator fails before installation, names the
  operator, and states how to fix it. The same problem is reported under the
  same name by the install preflight.
- An unreachable external PostgreSQL fails before installation and names that
  service and the endpoint that could not be reached.
- With only VMaaS enabled, a requirement that applies only to BMaaS is not
  reported.
- After a successful install, verification reports ready. After a component is
  scaled to zero, it reports degraded or not ready and names the component.
- On a cluster with no internet access and a mirrored registry, both checks run
  and produce a result.
- Two runs against the same environment leave no resource changed, and no
  Secret value appears in the result.

## Assumptions

- The admin can run the check from a place that reaches the cluster and the
  external services OSAC will use. Not yet verified for disconnected sites.
- The prerequisites the install preflight already knows are the starting set;
  external-service reachability and the after-install verdict are new.
- OSAC-6986 needs health and install state from this work, not tenant-facing
  views. To be confirmed with that Feature's owner, who must also say whether it
  needs only metrics or also a queryable interface.
- The baseline analysis of failed installs is not done yet and may change which
  prerequisites matter most.

## Dependencies

- **Install preflight (OSAC-6561):** defines the problem names and fixes this
  check reuses; it remains the install-time gate.
- **Health and Availability Monitoring (OSAC-6986):** consumes install and
  environment health. The boundary in terms of what an admin sees: this
  Feature answers "can I install, and did it install correctly"; OSAC-6986
  answers "is it available now, and for which tenant".
- **Enclave, e2e CI lanes and support:** consumers of the result. Enclave is one
  consumer of an OSAC installation among several. Enclave's own schema check of
  installer values stays separate.
- **Service-specific prerequisites tracked elsewhere:** registry access as a
  provisioning gate (OSAC-6653) and access to BMC virtual media (OSAC-6796).
