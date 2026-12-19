# Software Bill of Materials (CycloneDX SBOM)

To make every release transparent for self-hosters, security reviewers, and campus IT teams, **AI Campus Placement Agent** publishes a **CycloneDX 1.5 JSON SBOM** (`sbom.cdx.json`) along with a companion SHA-256 checksum (`sbom.cdx.json.sha256`).

---

## 1. Where to Find the SBOM

1. **GitHub Releases**: Every published release attaches `sbom.cdx.json` and `sbom.cdx.json.sha256` directly to the release assets (via [`.github/workflows/release-sbom.yml`](../.github/workflows/release-sbom.yml)).
2. **CI Workflow Runs & On-Demand Runs**:
   - Every push/PR to `main` and every manual `workflow_dispatch` trigger on **Release & CI CycloneDX SBOM** uploads the `cyclonedx-sbom` workflow artifact.
   - Maintainers can also trigger `workflow_dispatch` with a `release_tag` input (for example `v1.0.0`) to regenerate and attach SBOM assets to an existing release.

Download from a release with the GitHub CLI:

```bash
gh release download <tag> --pattern "sbom.cdx.json*"
sha256sum -c sbom.cdx.json.sha256
```

---

## 2. What the SBOM Contains

- **Format**: CycloneDX `1.5` JSON (`bomFormat: "CycloneDX"`, `specVersion: "1.5"`).
- **Source of Truth**: Pinned dependency versions and SHA-256 distribution hashes parsed directly from [`requirements-lock.txt`](../requirements-lock.txt) and [`requirements.txt`](../requirements.txt).
- **Default Scope**: Runtime dependencies (`scope: "required"`), with Package URLs (`pkg:pypi/<name>@<version>`), classification properties, and SHA-256 package hashes.
- **Offline Generation**: [`scripts/generate_sbom.py`](../scripts/generate_sbom.py) uses only the Python standard library and local repository metadata (`pyproject.toml`, `requirements-lock.txt`, `requirements.txt`, plus optional local `importlib.metadata` when packages are installed), requiring **no network access**.

---

## 3. Generating & Inspecting Locally

Generate and validate the runtime SBOM locally without internet access:

```bash
python scripts/generate_sbom.py --output dist/sbom.cdx.json --validate
```

Useful options:
- `--include-dev`: Also include development/testing tools (`pytest`, `hypothesis`, `flake8`, `black`) with `scope: "optional"`.
- `--release-version v1.2.0`: Set the root `metadata.component.version`.
- `--deterministic`: Produce a fixed timestamp and UUIDv5 `serialNumber` for reproducible artifact comparisons.

### Inspecting Components & Scanning for Advisories

List all runtime packages and pinned versions with `jq`:

```bash
jq -r '.components[] | "\(.name)==\(.version) (\(.purl))"' dist/sbom.cdx.json
```

Scan a release SBOM directly against vulnerability databases with **Grype** or **Trivy**:

```bash
grype sbom:dist/sbom.cdx.json
# or
trivy sbom dist/sbom.cdx.json
```

See also [DEPENDENCY_SECURITY.md](./DEPENDENCY_SECURITY.md) for the project's vulnerability triage workflow and hashed lockfile policy.
