# Support multiple SSH public keys at provisioning

| Field | Value |
| --- | --- |
| Author(s) | Ygal Blum |
| Jira | [OSAC-8917](https://redhat.atlassian.net/browse/OSAC-8917) |
| Date | 2026-12-10 |

## Problem Statement

A Tenant User can use one SSH public key from a registered Secret to sign in
to a newly provisioned VM, bare-metal instance, or CaaS cluster worker. When
several people need first-boot access with their own keys, the Secret-based
workflow supplies only one of the keys they need.

## In Scope

First-boot SSH access on VMaaS virtual machines, BMaaS bare-metal instances,
and CaaS cluster workers expands from one public key to multiple public keys
in a single Secret. [User]

## Out of Scope

- Multiple SSH Secret references in a single provisioning request.
  [OSAC-8726](https://redhat.atlassian.net/browse/OSAC-8726)
- Changes to the public API contract or web console workflows.
- SSH private-key handling and key rotation after provisioning.

## User Stories

### Tenant User

- As a Tenant User, I want to reference one Secret containing multiple SSH
  public keys when I provision a VM, bare-metal instance, or cluster so that
  each intended user can sign in with their own key on first boot. For CaaS,
  each key in the Secret enables login to the workers provisioned for the
  cluster. Tenants can reference a Secret they are authorized to use through
  the existing web console, CLI, or API provisioning workflow. [User]
- As a Tenant User, I want to create an SSH Secret using the way my keys are
  already grouped so that I can reuse the same format across VMaaS, BMaaS, and
  CaaS. The CLI and API accept keys in separate named entries, multiple
  newline-separated keys within an entry, or a mix of both. Tenants choose the
  entry names. The existing web console form supports separate entries.
  [Clarify: R1.Q4] [Clarify: R2.Q1] [User]
- As a Tenant User, I want OSAC to tell me when an SSH Secret contains invalid
  data so that I can fix it before provisioning. Creation fails if any entry
  contains a malformed key or unrelated data, even if other keys are valid.
  The error explains the failure, may identify the entry by name, and omits
  all Secret values. [Clarify: R1.Q1] [Clarify: R1.Q2] [Clarify: R1.Q3]
- As a Tenant User, I want to use my existing SSH public-key Secrets as
  stored so that I can provision VMs, bare-metal instances, and clusters
  without migration or opt-in. Every valid SSH public key in an existing
  Secret grants first-boot access, including keys in entries OSAC previously
  ignored. OSAC continues to ignore unrelated entries in previously accepted
  Secrets. [Clarify: R2.Q2] [User]
- As a Tenant User, I want the Secret guide to describe the supported formats
  and validation behavior so that I can prepare a Secret for first-boot SSH
  access. The guide explains that valid keys in previously ignored entries
  grant first-boot access when an existing Secret is used for provisioning.

---

## Provenance

Authored: draft @ prd 0.13.0 - 88d2544, workspace main @ 094210ffd
Final: respond @ prd 0.13.0 - 88d2544, workspace main @ 09ce83c6e

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"09ce83c6e","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
