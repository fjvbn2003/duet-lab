# Security

[Report a vulnerability privately](https://github.com/fjvbn2003/duet-lab/security/advisories/new).
Please include the commit, OS, Docker and Python versions, expected behavior
and a minimal reproducer with synthetic data. Keep secrets, private hostnames
and production records out of public reports. Fixes target the current main branch.

Use a separate, disposable development machine for live trials. Anyone who can
change the executable, lock file or selected Docker endpoint can run code with
the local account's permissions and Docker access. The pinned source and image
hashes make input changes auditable. They cannot establish that a contributor
or upstream image is trustworthy. Review changes before running them.

The offline player accepts a regular JSON file of up to 1 MiB and generates
a self-contained page with a fixed template. Only open HTML from a source you
trust. For third-party recordings prefer inspecting the JSON and rendering a
fresh copy with your checkout. Review evidence for sensitive values before sharing.

The collector runs a local program. Protect paths, configuration, the account
environment and the textfile directory against unauthorized changes. Choose a
dedicated account with read-only database permissions when the tool supports it.
Public pull requests use GitHub-hosted runners. The isolated private build
runner follows accepted default-branch revisions only.
