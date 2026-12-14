# Clarification Log — OSAC-8917

## Status

- Rounds completed 2
- Open gaps 0
- Exit criteria met Yes

## Round 1 — SSH Secret validation and entry points

### R1.Q1 — Malformed keys

If a Secret contains both valid and malformed SSH public keys, when does the
tenant see a failure and what operation fails?

#### Answer

If OSAC validates the key when the Secret is created today, reject creation
when any submitted SSH public key is malformed.

#### Impact

Fulfillment validates tenant-managed SSH Secret data during creation before
storing it. It also validates data changes and rechecks Secret references when
they are used in provisioning requests. The acceptance criterion should verify
that creation fails for a Secret containing both valid and malformed keys.
[Secret validation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/servers/private_secrets_server.go)
· [Reference validation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/servers/ssh_key_reference_validation.go)

#### Decision (D1)

Reject creation of a tenant-managed SSH public-key Secret if any submitted key
is malformed.

---

### R1.Q2 — Extra Secret entries

Should every populated entry be treated as SSH key material, and can a tenant
keep unrelated data in the same Secret?

#### Answer

Treat every entry in a `SECRET_TYPE_SSH_PUBLIC_KEY` Secret as SSH key material.

#### Impact

The supported formats and acceptance criteria apply key validation across all
submitted entries, including entries containing several newline-separated
keys. Round 2 confirms entry naming and compatibility for existing Secrets.

#### Decision (D2)

Every entry submitted when creating an SSH public-key Secret is key material.
Unrelated data is invalid in a newly created SSH public-key Secret.

---

### R1.Q3 — Error details

What information should the tenant see when OSAC rejects a malformed key?

#### Answer

The creation error may identify the failing entry by its name. The error must
omit the entry value.

#### Impact

The PRD should require an understandable creation error and specify that it
omits Secret values. Identifying the entry by name is permitted.

#### Decision (D3)

Validation errors must omit Secret values. The error may include the failing
entry's name.

---

### R1.Q4 — CLI and web console

How should tenants create and select multi-key SSH Secrets through the existing
user interfaces?

#### Answer

The CLI should allow the new formats. Change the CLI if it blocks them.

#### Impact

The current `osac create secret` command accepts repeated `--from-file` flags
and submits each file's bytes intact. It can supply separate entries,
newline-separated values, and a mix. The current server-side check still
requires `public_key` and validates it as one key. Round 2 records which
formats the existing web console can submit.
[CLI Secret creation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/cmd/cli/create/secret/create_secret_cmd.go)
· [Current key validation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/sshkey/validation.go)
· [Console Secret form](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/osac-ui/libs/ui-components/src/components/Secret/CreatePage/validation.ts)
· [OSAC-8917](https://redhat.atlassian.net/browse/OSAC-8917)

#### Decision (D4)

Tenants must be able to create SSH public-key Secrets in each supported format
through the CLI. Change the CLI if its existing command blocks a supported
format.

## Round 2 — Entry names and existing Secrets

### R2.Q1 — Secret entry names

Should OSAC accept an SSH public-key Secret containing valid keys under entry
names other than `public_key` when there is no `public_key` entry?

#### Answer

Yes. The tenant chooses the names of the Secret entries.

#### Impact

An acceptance scenario should use a valid Secret with user-chosen entry names.
Single-key Secrets using `public_key` continue to work.

#### Decision (D5)

Accept user-chosen entry names for SSH public-key Secrets. The `public_key`
entry name is optional.

---

### R2.Q2 — Existing Secrets with unrelated entries

Should a previously accepted Secret with a valid `public_key` and an unrelated
entry still work for provisioning? Does KubeVirt write the entries directly to
the guest's `authorized_keys` file?

#### Answer

The user wants existing Secrets to keep working if unrelated entries can be
tolerated. In OSAC today, Fulfillment reads only the `public_key` entry, and
VMaaS places that resolved key in a separate workload Secret. KubeVirt reads
the workload Secret into ConfigDrive metadata, which guest cloud-init uses
to set up SSH access. OSAC can preserve access by continuing to omit unrelated
entries from the SSH keys it supplies. BMaaS uses the same Fulfillment key
resolution when it reads a referenced Secret.
[Fulfillment key resolution](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/controllers/ssh_key_resolution.go)
· [VM workload Secret](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/osac-aap/collections/ansible_collections/osac/templates/roles/ocp_virt_vm/tasks/prepare_linux_config_drive.yaml)
· [VM ConfigDrive propagation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/osac-aap/collections/ansible_collections/osac/templates/roles/ocp_virt_vm/tasks/configure_linux_config_drive.yaml)
· [BMaaS key resolution](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/internal/controllers/baremetalinstance/baremetalinstance_reconciler_function.go)

#### Impact

Verify that a previously accepted SSH public-key Secret containing a valid
`public_key` and an unrelated entry still provides first-boot SSH access with
its valid key. New Secret creation must validate every submitted entry.

#### Decision (D6)

Previously accepted Secrets containing a valid `public_key` and unrelated
entries remain usable for provisioning. Supply only validated SSH public
keys to the instance.

---

### R2 — Existing web console behavior

The web console already supports adding separate entries through **Add key**.
Its SSH Secret form requires a valid single key in the first `public_key`
entry. Additional entries can hold further keys. The linked bug describes
selecting multiple Secrets during VM provisioning. The console source confirms
that a tenant can create one Secret with several entries.
[Console entry editor](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/osac-ui/libs/ui-components/src/components/Secret/CreatePage/fields/SecretDataField.tsx)
· [Console validation](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/osac-ui/libs/ui-components/src/components/Secret/CreatePage/validation.ts)
· [OSAC-8726](https://redhat.atlassian.net/browse/OSAC-8726)

## PR review — Existing Secrets with additional valid keys

The review asks whether a valid key in a previously ignored entry of an
existing SSH public-key Secret grants access once multi-key support ships.
[Review comment](https://github.com/osac-project/enhancement-proposals/pull/606#discussion_r4892546276)

#### Decision (D7)

Every valid SSH public key in an existing Secret grants first-boot access,
including keys in previously ignored entries. OSAC is pre-GA, so tenants can
use existing Secrets as stored without a migration or opt-in step. D6 still
applies to unrelated entries.

## Remaining Gaps

None identified for drafting.
