# Supply-chain evidence for public downloads

**Check evidence for the exact artifact you downloaded.** A workflow badge,
source scan or document about future tooling is not proof about that binary.

## What is available

Inspect the [latest public release](https://github.com/bhakthan/tokn-dist/releases/latest)
for the current platform binaries, `SHA256SUMS` and `SHA256SUMS.sig`.
The release inspected for this guide, **v0.3.153**, lists five platform binaries
and those two verification files, with no SBOM assets. That version is audit
metadata, not a download pin. This guide does not claim public build-provenance
coverage for those downloads.

Start with the [checksum and signature procedure](../../README.md#2-verify-what-you-downloaded).
That verifies the actual downloaded bytes against the signed manifest.

## Different evidence answers different questions

| Evidence | What it helps establish | What it does not establish |
|---|---|---|
| Checksum | Bytes match a stated digest | Who published those bytes |
| Release signature | The manifest was signed by the trusted release key | A code audit or a safe result for every task |
| SBOM, if provided | A declared component inventory for an artifact | Complete vulnerability coverage or correct behaviour |
| Build attestation, if provided | A verifiable relationship between an artifact and its build | That the source or dependencies are defect-free |
| Independent audit report, if provided | Findings for the stated scope and date | A permanent guarantee for later releases |

Only claim an SBOM or attestation applies when it identifies the same binary
and its verification material is accessible to you. A source-only workflow
does not establish provenance for the public binary you downloaded.

## Inspect a release

With GitHub CLI installed:

```sh
gh release view --repo bhakthan/tokn-dist --json tagName,assets
gh api repos/bhakthan/tokn-dist/releases/latest --jq '{tag: .tag_name, immutable: .immutable}'
```

Alternatively, open the
[latest release page](https://github.com/bhakthan/tokn-dist/releases/latest).
Read the API's `immutable` field rather than assuming a tag cannot change.
A new version tag is useful identification, but is not itself an immutability
or authenticity guarantee. Retain the verified digest with your installation
record.
Only the ten most recent releases are retained. Keep a local verified copy and
its signed manifest if you need that exact build later; do not rely on an old
release URL remaining available.

## Operational use

Inventory the version, platform and verified checksum you deploy. Reassess
updates against your environment, restrict executable permissions and keep a
recovery path. Where a procurement policy requires an SBOM, attestation or
independent audit, request that evidence rather than treating this guide as
an equivalent certification.

See [update behaviour](update-process.md), [release-key verification](key-management.md)
and [private vulnerability reporting](../../SECURITY.md).
