---
title: multiple-ssh-public-keys
authors:
  - ygalblum
creation-date: 2026-12-14
last-updated: 2026-12-29
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8917
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-51-ssh-key-registry"
---

# Support multiple SSH public keys at provisioning

Fulfillment validates every SSH public-key line when a tenant registers a Secret.
For VMaaS, Ansible Automation Platform retrieves the referenced Secret and writes one Kubernetes Secret value per public key for KubeVirt.
BMaaS renders validated lines as individual ConfigDrive keys.
CaaS supplies the validated lines to Assisted Installer discovery and HyperShift worker provisioning.

## High-Level Design

```mermaid
flowchart LR
    subgraph Fulfillment
        Write[Secret validation] --> Store[Secret store]
        Store --> Ref[Scoped Secret resolution]
    end
    subgraph Hub and provisioning jobs
        VM[ComputeInstance Secret ID]
        BM[BareMetalInstance key list]
        C[ClusterOrder Secret ID]
        VM --> AAP[AAP workload Secret]
        BM --> Ironic[Ironic ConfigDrive metadata]
        C --> I[Assisted Installer InfraEnv]
        C --> H[HyperShift worker Ignition]
    end
    Ref --> VM
    Ref --> BM
    Ref --> C
    Store -->|Private Secret Get via Fulfillment| AAP
    AAP --> Guest[KubeVirt ConfigDrive]
```

Fulfillment resolves the tenant's reference to a canonical Secret ID using Secret metadata. Provisioning reads the data at the point of use. The VM job reads the map directly from Fulfillment.

On registration and data updates, Fulfillment requires a nonempty map and a key in every entry. It splits entries on LF, accepts CRLF, and ignores whitespace-only lines. It parses each nonblank line separately with `ssh.ParseAuthorizedKey` and verifies the full record. It accepts plain OpenSSH public-key records with optional trailing comments. It rejects standalone comments, authorization options, certificate records, and malformed lines in new writes. This keeps registration focused on public keys and avoids stripping restrictions from authorized-key records.

Provisioning trusts the key syntax checked at the registered Secret's write boundary. Each path sorts source entries by name, splits their values into lines in order, trims line edges, and skips blank lines.

For VMaaS, AAP writes each extracted line to its own workload Secret entry under a generated name such as `key-0`. The VM uses the existing `configDrive` access credential. KubeVirt maps each mounted Secret value to one ConfigDrive `public_keys` record, so cloud-init can apply the guest's SSH policy to each key. [KubeVirt ConfigDrive Secret reader](https://github.com/kubevirt/kubevirt/blob/v1.9.1/pkg/cloud-init/cloud-init.go#L170-L211)

BMaaS writes the extracted records as `sshPublicKeys` in the BareMetalInstance template parameters. The Metal3 and OpenStack roles each put one record per `public_keys` value. CaaS joins extracted records with LF and omits the final LF. The operator supplies that string in `ssh_public_key` for HostedCluster `id_rsa.pub` and in `InfraEnv.spec.sshAuthorizedKey`. HyperShift supplies the installed worker keys through the NodePool Ignition payload. The InfraEnv serves the earlier discovery boot. [Ironic ConfigDrive](https://docs.openstack.org/ironic/latest/user/deploy.html#deploying-with-a-config-drive) · [HyperShift SSH key API](https://github.com/openshift/hypershift/blob/adc46abba51c/api/hypershift/v1beta1/hostedcluster_types.go#L734-L742) · [Assisted discovery renderer](https://github.com/openshift/assisted-service/blob/1661f69e95d5/internal/ignition/discovery.go#L534-L563)

### Definitions

- A registered Secret is a Fulfillment-managed Secret of type `SECRET_TYPE_SSH_PUBLIC_KEY` that supplies SSH keys to a workload.
- A workload Secret is the Kubernetes Secret that KubeVirt reads in the VM namespace.
- ConfigDrive provides first-boot metadata and user data to the guest.

### Guard Rails

1. Fulfillment rejects the entire Secret data write before persistence if any entry fails validation.
2. Provisioning resolves exactly one authorized Secret using the existing tenant, project, type, and lifecycle checks.
3. AAP verifies the referenced Secret's tenant and type before creating the VM workload copy.
4. A VM retry reuses the same workload copy after verifying the source ID, tenant, and owning ComputeInstance UID.
5. BMaaS reuses the key material already written to the BareMetalInstance on subsequent reconciliations.
6. Provisioning keeps Secret values out of errors and job logs.
7. Each VM workload Secret value contains exactly one SSH public-key record.
8. AAP verifies the tenant and ComputeInstance UID before deleting a VM SSH workload Secret, and uses delete preconditions from the inspected Secret.

## API and Access Changes

| Interface | Change | Permissions |
| --- | --- | --- |
| IC-1 · `Secrets.Create` | Validate every submitted SSH key entry. Entry names are caller-chosen. | Existing tenant Secret create grant |
| IC-2 · `Secrets.Update` | Apply write validation to the effective replacement map when updating `data`. | Existing tenant Secret update grant |
| IC-3 · Private `Secrets.Get` | The VM job consumes the full map for a registered Secret. | Existing private Secret readers, including the AAP reader |
| IC-4 · `ComputeInstances.Create` | Resolve an eligible multi-key `spec.ssh_key` reference. | Existing workload create and reference scope |
| IC-5 · `BareMetalInstances.Create` | Resolve an eligible multi-key `spec.ssh_key` reference. | Existing workload create and reference scope |
| IC-6 · `Clusters.Create` | Resolve an eligible multi-key `spec.ssh_key` reference. | Existing workload create and reference scope |
| IC-7 · Hub ComputeInstance | Add immutable optional `spec.sshKeyFulfillmentSecretRef.id` using `FulfillmentSecretReference`. | Fulfillment controller writes, VM provisioning job reads |
| IC-8 · KubeVirt access-credential Secret | One `Opaque` Secret at `<compute-instance>-ssh-public-key` holds one SSH public-key record per data entry and carries workload ownership annotations. | AAP writes and deletes in the VM namespace, KubeVirt reads |
| IC-9 · BareMetalInstance `spec.templateParameters` | Add `sshPublicKeys` as a JSON array of strings. | Fulfillment writes, bare-metal operator forwards, AAP reads |
| IC-10 · Metal3 BMH metadata Secret | `metaData.public_keys` contains one map value per key. | AAP writes, Metal3 reads |
| IC-11 · OpenStack ConfigDrive | `meta_data.public_keys` contains one map value per key. | AAP passes metadata to Ironic |
| IC-12 · Cluster launch variable | `ssh_public_key` accepts an LF-separated string. | OSAC operator supplies the launch value, AAP reads |
| IC-13 · HostedCluster SSH Secret | `data["id_rsa.pub"]` carries the LF-separated records. | AAP writes, HyperShift reads |
| IC-14 · Assisted Installer InfraEnv | `spec.sshAuthorizedKey` carries the LF-separated records. | Worker controller writes, Assisted Installer reads |
| IC-15 · Private `ClusterTemplates.Create` and `Update` | Resolve multi-key defaults in `spec_defaults.ssh_key` on create or when updating defaults. | Existing template permissions and reference scope |

## Observability

N/A: Existing API status, provisioning conditions, and AAP job results cover this flow.

## Security

A VM job fetches one canonical ID with the existing private API credential. AAP uses the same ownership annotations for SSH workload Secrets as for user-data Secrets. It sets `osac.openshift.io/owner-reference` from the ComputeInstance's `metadata.uid` and copies `osac.openshift.io/tenant` from the ComputeInstance. Fulfillment-backed SSH copies also record the source ID. Suppress tasks that carry values with `no_log`. Return fixed error text, with an entry name and line number where useful. Use the existing role and namespace permissions. [AAP private REST lookup](https://github.com/osac-project/osac/blob/09ce83c6e/osac-aap/collections/ansible_collections/osac/service/plugins/lookup/fulfillment_secret_data.py) · [User-data ownership annotations](https://github.com/osac-project/osac/blob/09ce83c6e/osac-aap/collections/ansible_collections/osac/templates/roles/ocp_virt_vm/defaults/main.yaml#L15-L21)

Cleanup reads the SSH workload Secret in the VM namespace and requires both ownership annotations to be present and match the ComputeInstance. An absent Secret is already cleaned up. A missing or mismatched annotation leaves the Secret in place. The API-ID label sweep sends SSH workload Secrets through the same check. AAP passes the inspected Secret's own `metadata.uid` and `metadata.resourceVersion` as Kubernetes delete preconditions. On a precondition conflict, AAP re-reads the Secret and checks ownership again before retrying.

## Scale

Provisioning scans the Secret bytes and sorts the entry names to format provider input. AAP creates one Kubernetes Secret per VM, with one data entry per SSH public key. The workload Secret is subject to the Kubernetes Secret size limit. AAP reports a rejected write as a provisioning failure.

## Upgrade and Compatibility

OSAC lacks in-place upgrades. The single-key `public_key` layout remains supported. Installed guests retain their first-boot configuration.

New consumers accept a VM `spec.sshKey` and a BM `sshPublicKey` already written by a legacy producer. OpenStack continues to accept its existing `sshKeys` input alongside registered keys. New Fulfillment producers require the corresponding CRD and AAP consumers before using the new fields. A VM retry uses its existing snapshot after creation. Before that point, it reads the current Secret. CaaS resolves each of its existing creation handoffs at the time it runs.

## Deployment

Deploy the ComputeInstance CRD and updated AAP job roles with the matching Fulfillment and operator versions. The feature uses the existing credential, endpoints, and installation profiles.

## Implementation

- **New** ComputeInstance Secret reference and BM template key list. Regenerate operator manifests, DeepCopy code, and chart CRDs.
- **Changed** Fulfillment validates registered SSH data before storage. Workload and cluster-template admission use Secret metadata. Direct private reads of externally managed HUB-backed Secrets retain their separate validation path.
- **Changed** VM role lookup, workload Secret rendering and cleanup, Metal3 and OpenStack ConfigDrive rendering, and both operator CaaS key readers. Preserve existing Linux user-data handling and the registered-key restriction for Windows.
- **Changed** Secret guide and VM/BM developer guides. Document all three layouts, validation errors, optional `public_key`, and the supported single-key layout.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
| --- | --- | --- | --- |
| Invalid new Secret data | Fulfillment rejects the write atomically. | Fix the indicated entry and resubmit. | `InvalidArgument` with a sanitized reason. |
| Reference is out of scope or is ineligible | Fulfillment rejects workload admission. | Select an eligible registered Secret in scope. | Existing scope or eligibility error. |
| Referenced data is missing at provisioning | The provisioning step stops. The no-reference default applies to requests without a reference. | Restore the Secret data and retry through the existing provisioning path. | A sanitized provisioning failure or pending condition. |
| Source read or workload copy fails before VM creation | AAP stops before it creates the VM. A copy owned by a different source or UID is left intact. | Restore access or resolve the destination conflict, then retry through the existing provisioning path. | Provisioning failure with a sanitized reason. |
| SSH workload Secret ownership cannot be verified during cleanup | AAP leaves the Secret in place and continues cleanup of the ComputeInstance. | Inspect the retained Secret before removing it. | Sanitized skip reason in the job log. |
| A CaaS read fails before launch or InfraEnv creation | The operator holds the affected creation step. | Restore the referenced Secret and let reconciliation retry. | `SSHKeyResolutionPending`. |

### Gotchas

- Generate stable, Kubernetes-safe names from the extracted record order. Tenant-chosen entry names and grouping are preserved in Fulfillment's registered Secret.
- The public `data` map remains byte-preserving. Metadata-only edits and unrelated Secret types follow their existing validation paths.
- The bare-metal disk-image flow supplies ConfigDrive metadata. CaaS discovery uses its existing Ignition flow. Child BareMetalInstances keep the cluster's canonical Secret reference.
- The console's existing form supplies a single key in `public_key` and can add separate entries. The existing CLI forwards file bytes as supplied.

## Validation Strategy

Fulfillment unit and component integration tests cover write validation, atomic rejection, single-key compatibility, and reference scope. Operator Envtest and AAP component integration cover provider inputs, retries, and ownership-safe cleanup. The deployed VMaaS, BMaaS, and CaaS tests require independent SSH authentication with each submitted key and rejection of an unlisted key. For CaaS, test the installed workers in every NodeSet. The detailed cases and environment gaps are in the companion test plan.

The deployed test baseline covers three environments.

- VMaaS uses KubeVirt and the Fedora cloud-init image from the VM SSH regression. Check that the guest's `disable_root` policy applies to each registered key.
- BMaaS uses Metal3/Ironic with the Fedora Cloud disk image. Include the OpenStack/Ironic path where that provider is supported.
- CaaS uses OpenShift 4.22 with RHCOS and two NodeSets. Include 4.20 where it supports this provisioning path.

## Alternatives

- Copy VM Secret values as stored. A multiline value becomes one ConfigDrive metadata record, which prevents cloud-init from handling its keys independently.
- Inject keys into guest user data. This ties key delivery to the caller's user-data document and duplicates the provider's first-boot path.
- Add a separate NodePool MachineConfig for SSH. This creates a second owner for worker SSH configuration and leaves discovery to a separate path.

## Tech debt management

None.

## Open questions

---

## Provenance

Authored: draft @ design 0.17.0 - 88d2544, workspace main @ 09ce83c6e
Final: respond @ design 0.19.0 - 65f7773, workspace OSAC-8968-catalog-boot-disk-minimum @ fce9c47bc

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"fce9c47bc","source_repo_branch":"OSAC-8968-catalog-boot-disk-minimum","commits_behind_main":0,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise","revise","revise","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
