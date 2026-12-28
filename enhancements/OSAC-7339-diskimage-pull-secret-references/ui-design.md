# DiskImage pull-secret UI

The DiskImage create form adds a **Pull secret** selector below Source
reference. It lists discoverable `SECRET_TYPE_PULL_SECRET` Secrets and permits
an empty selection. A `?` help icon explains that the selected Secret
authenticates the image pull and that a change affects only newly created VMs.

The details page adds a Pull secret row. A discoverable reference displays its
name; no reference displays **Not configured**; a redacted reference with
`pull_secret_set=true` displays non-linking **Configured**. A pencil icon opens
the editor.

For a visible reference, the editor selects the current name and permits
replacement or clear. For **Configured**, it starts at **Keep current pull
secret**, never a preselected hidden Secret. The user can keep it without a
request, clear it, or choose another discoverable Secret. The editor maps
`pull_secret` validation errors to the selector; a failed Secret list disables
the selector and shows the shared inline error.

The UI uses `DiskImageSpec.pull_secret` and
`DiskImageStatus.pull_secret_set`; it never exposes a hidden Secret identity
or grants selection permission.
