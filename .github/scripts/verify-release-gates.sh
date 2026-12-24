#!/usr/bin/env bash
set -euo pipefail

fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# The repository the gates read live state from. GH_REPO (set by the workflow, never by tagged code) wins, because some
# jobs (the evidence attacher) run in a workspace that is not a git work tree and `gh repo view` needs one.
repo_identity() {
  local repo=${GH_REPO:-}
  if [[ -z "$repo" ]]; then
    repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null) || fail 'repository identity could not be read'
  fi
  [[ "$repo" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]] || fail 'repository identity is malformed'
  printf '%s\n' "$repo"
}
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
mode=${1:-}
# One list for the draft inventory, the final inventory and the fixture the self-test builds from it.
# The v02 evidence family (corpus, performance, fuzz, source archive, consumer) is validated by its
# owner validators through tests/scripts/verify-v02-delivery.py; the names here only fix the inventory.
REQUIRED_ASSETS="candidate-receipt.json candidate-platform-manifest.json gabbaboy-core-linux-x64.tar.gz gabbaboy-notices.txt source-receipt.json build-receipt.json gabbaboy-core-macos-arm64.tar.gz gabbaboy-core-macos-arm64.tar.gz.sha256 gabbaboy-build-receipt-macos-arm64.json gabbaboy-preview-macos-arm64.tar.gz gabbaboy-preview-macos-arm64-build-receipt.json gabbaboy-core-windows-x64.tar.gz gabbaboy-core-windows-x64.tar.gz.sha256 gabbaboy-build-receipt-windows-x64.json support-ledger.json cgb-corpus-receipt.json v02-performance-receipt.json v02-fuzz-receipt.json source-archive-receipt.json v02-consumer-receipt.json"
export REQUIRED_ASSETS

release_assets() {
  printf '%s\n' "$REQUIRED_ASSETS"
  if [[ "$1" == v0.7.0 || "$1" == v0.7.1 ]]; then
    printf '%s\n' gabbaboy-libretro-linux-x64.tar.gz gabbaboy-libretro-linux-x64.tar.gz.sha256 gabbaboy-libretro-linux-x64-build-receipt.json
  fi
}

check_config() {
  python3 - "$ROOT" <<'PY' || return $?
import json, pathlib, re, sys
root = pathlib.Path(sys.argv[1])
config = json.loads((root / "release-please-config.json").read_text())
package = config.get("packages", {}).get(".", {})
if package.get("draft") is not True or package.get("force-tag-creation") is not True:
    raise SystemExit("release-please must create one unpublished draft and immediate tag")
excluded = package.get("exclude-paths", [])
expected_excluded = {".github/workflows", ".github/scripts"}
if set(excluded) != expected_excluded:
    raise SystemExit("release-please must exclude only the workflow and release-control script paths")
def excluded_path(path):
    return any(path == prefix or path.startswith(prefix + "/") for prefix in excluded)
if not excluded_path(".github/workflows/release.yml") or not excluded_path(".github/scripts/verify-release-gates.sh"):
    raise SystemExit("release-control-plane paths are not excluded from release parsing")
if excluded_path("src/gabbaboy.c") or excluded_path("CMakeLists.txt"):
    raise SystemExit("release-please exclusion incorrectly hides product source/version paths")
# The attach, manifest, final-gate and publication steps are bodies of the lifecycle script; the declarations and commands
# judged below are the text of both files, exactly as the hosted workflow runs them.
workflow = (root / ".github/workflows/release.yml").read_text() + "\n" + (root / ".github/scripts/release-evidence-lifecycle.sh").read_text()
entrypoint = (root / ".github/workflows/release-please.yml").read_text()
gate_source = (root / ".github/scripts/verify-release-gates.sh").read_text()
# Which gate runs which validator is proved by running the gates on defective fixtures in --self-test below,
# not by counting call strings in this script's own source.
def validate_verifier_invocations(text):
    if re.search(r"(?m)^\s*(?!bash\s)(?:python\S*\s+)?tests/scripts/verify-release-candidate\.sh\b", text):
        raise ValueError("release-candidate Bash verifier must be invoked explicitly with bash")
def validate_extractor_destinations(text):
    if re.search(r"(?m)^\s*mkdir(?:\s+-p)?\s+[^\n]*\bbuild/extracted(?:-core)?(?:\s|$)", text):
        raise ValueError("safe release extractor destination must not be pre-created")
# Executable wiring of the evidence producers, judges, attacher and gates (which job runs which command, with what
# authority, after which dependency) is judged by .github/scripts/verify-workflow-policy.py, not by counting text here.
V02_CONTRACTS = ("v02_game_claims", "v02_game_claims_controls", "v02_support_ledger", "v02_support_ledger_controls",
                 "v02_adoption_docs", "v02_adoption_docs_controls", "v02_consumer_controls_c", "v02_consumer_controls_cpp",
                 "v02_performance_controls",
                 "v02_fuzz_controls", "v02_source_archive_controls", "v02_delivery_controls")
def validate_v02_inventory(cmake_text, expected_text):
    registered = re.findall(r"(?m)^gbb_add_v02_contract\((v02_[a-z_]+) ", cmake_text)
    required = [line.strip() for line in expected_text.splitlines() if line.strip().startswith("v02_")]
    if sorted(registered) != sorted(V02_CONTRACTS):
        raise ValueError("the configured CTest set must register each of the twelve v0.2 contracts exactly once")
    if sorted(required) != sorted(V02_CONTRACTS):
        raise ValueError("the required inventory must name each of the twelve v0.2 contracts exactly once")
    if "-DGBB_EXPECT_CODE=0" not in cmake_text or "[1-9][0-9]*" not in cmake_text:
        raise ValueError("v0.2 contracts must require exit code 0 and a nonzero success count")
def validate_retained_platforms(text):
    # Downloaded-byte consumer and player smoke are required-call checks in verify-workflow-policy.py; only the
    # unsigned/not-notarized declaration literal is data and stays here.
    if text.count('"signed": False') < 2 or text.count('"notarized": False') < 2:
        raise ValueError("the unsigned and not-notarized declaration is not preserved")
def validate_downloaded_sidecars(text):
    required = (
        'bash "$RUNNER_TEMP/verify-release-gates.sh" --check-digest-sidecar \\\n            build/downloaded-core/gabbaboy-core-macos-arm64.tar.gz.sha256 \\\n            build/downloaded-core/gabbaboy-core-macos-arm64.tar.gz',
        'bash build/verify-release-gates.sh --check-digest-sidecar \\\n            build/downloaded/gabbaboy-core-windows-x64.tar.gz.sha256 \\\n            build/downloaded/gabbaboy-core-windows-x64.tar.gz',
        # the manifest step is the build-manifest body of the lifecycle script, two columns deep after the extraction
        'bash build/verify-release-gates.sh --check-digest-sidecar \\\n  build/downloaded/gabbaboy-core-macos-arm64.tar.gz.sha256 \\\n  build/downloaded/gabbaboy-core-macos-arm64.tar.gz',
    )
    if "sha256sum --check" in text or any(call not in text for call in required):
        raise ValueError("every downloaded Mac/Windows digest-only sidecar must use the strict byte-check helper")
try:
    validate_verifier_invocations(workflow)
    validate_extractor_destinations(workflow)
    validate_retained_platforms(workflow)
    cmake_tests = (root / "tests/CMakeLists.txt").read_text()
    required_inventory = (root / "tests/expected-tests.txt").read_text()
    validate_v02_inventory(cmake_tests, required_inventory)
    validate_downloaded_sidecars(workflow)
except ValueError as error:
    raise SystemExit(str(error))
mutated_workflow = workflow.replace("bash tests/scripts/verify-release-candidate.sh", "python tests/scripts/verify-release-candidate.sh", 1)
if mutated_workflow == workflow:
    raise SystemExit("release workflow self-test could not find a Bash verifier invocation")
try:
    validate_verifier_invocations(mutated_workflow)
except ValueError:
    pass
else:
    raise SystemExit("release workflow self-test accepted a Python invocation of a Bash verifier")
try:
    validate_extractor_destinations(workflow + "\n          mkdir -p build/extracted\n")
except ValueError:
    pass
else:
    raise SystemExit("release workflow self-test accepted a pre-created safe-extractor destination")
mutation_count = 0
inventory_mutations = {
    "unregistered contract": (cmake_tests.replace("gbb_add_v02_contract(v02_delivery_controls", "gbb_add_v02_contract(v02_delivery_gone", 1), required_inventory),
    "duplicated registration": (cmake_tests + "\ngbb_add_v02_contract(v02_game_claims 60 x y)\n", required_inventory),
    "missing required name": (cmake_tests, required_inventory.replace("v02_fuzz_controls\n", "", 1)),
    "duplicated required name": (cmake_tests, required_inventory + "v02_support_ledger\n"),
    "exit code not asserted": (cmake_tests.replace("-DGBB_EXPECT_CODE=0", "-DGBB_EXPECT_CODE=none"), required_inventory),
}
for label, (mutated_cmake, mutated_expected) in inventory_mutations.items():
    try:
        validate_v02_inventory(mutated_cmake, mutated_expected)
    except ValueError:
        mutation_count += 1
    else:
        raise SystemExit(f"release workflow self-test accepted a v0.2 inventory with {label}")
if mutation_count < len(inventory_mutations):
    raise SystemExit("release workflow self-test did not execute its v0.2 wiring controls")
print(f"workflow-wiring-controls={mutation_count}")
try:
    validate_downloaded_sidecars(workflow.replace("bash build/verify-release-gates.sh --check-digest-sidecar", "(cd build/downloaded && sha256sum --check", 1))
except ValueError:
    pass
else:
    raise SystemExit("release workflow self-test accepted sha256sum --check for a digest-only sidecar")
for output in ("release_created", "tag_name", "sha"):
    if f"${{{{ steps.release.outputs.{output} }}}}" not in workflow:
        raise SystemExit(f"same-workflow output is missing: {output}")
if "uses: ./.github/workflows/release.yml" not in entrypoint or "workflow_call:" not in workflow:
    raise SystemExit("release-please outputs are not routed through the same workflow run")
if 'git show "${GITHUB_SHA}:.github/scripts/verify-release-source-proof.py"' not in workflow:
    raise SystemExit("final lane does not load the trusted source-proof verifier from its workflow revision")
if not re.search(r'--check-merged-source "\$SOURCE_SHA" "\$RELEASE_TAG" "\$RELEASE_ID" \\\s+build/release-final/source-receipt\.json "\$RUNNER_TEMP/verify-release-source-proof\.py"', workflow):
    raise SystemExit("final lane does not validate its downloaded source receipt against live PR/check evidence")
source_mode_start = gate_source.find("\n  --check-merged-source)\n")
source_mode_end = gate_source.find("\n  --check-draft-final)\n", source_mode_start)
if source_mode_start < 0 or source_mode_end < 0:
    raise SystemExit("source-proof mode is missing")
source_mode = gate_source[source_mode_start + 1:source_mode_end]
def validate_source_proof_temp_paths(text):
    checks = [
        'tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-source-checks.XXXXXX")' in text,
        '"$tmp/pull-request.json"' in text,
        '"$tmp/check-runs.json"' in text,
        'trap \'rm -rf "$tmp"\' EXIT HUP INT TERM' in text,
        '"${receipt}.pull-request.json"' not in text,
        '"${receipt}.check-runs.json"' not in text,
    ]
    if not all(checks):
        raise ValueError("source-proof API responses must use a cleaned temporary directory outside the downloaded asset inventory")
try:
    validate_source_proof_temp_paths(source_mode)
except ValueError as error:
    raise SystemExit(str(error))
try:
    validate_source_proof_temp_paths(source_mode.replace('tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-source-checks.XXXXXX")', 'tmp="${receipt}.pull-request.json"', 1))
except ValueError:
    pass
else:
    raise SystemExit("release gate self-test accepted source-proof responses written into the asset inventory")
if 'branches/main/protection' in workflow[workflow.find('publish-qualified-release:'):]:
    raise SystemExit("final lane must not require admin-only branch protection API access")
if not re.search(r"googleapis/release-please-action@[0-9a-f]{40}", workflow):
    raise SystemExit("release-please action is not pinned to a full commit SHA")
if "pull_request_target:" in workflow:
    raise SystemExit("candidate workflow contains an untrusted privileged checkout")
if workflow.count("gh release edit") != 1:
    raise SystemExit("workflow must have exactly one durable publication transition")
publish = workflow.find("publish-qualified-release:")
transition = workflow.find("gh release edit", publish)
final_gate = workflow.find("--check-draft-final", publish)
if publish < 0 or final_gate < publish or transition < final_gate:
    raise SystemExit("publication is not downstream of the exact final downloaded-byte gate")
PY
}

check_required_checks() {
  local rules_json=$1 runs_json=$2 expected_sha=$3
  python3 - "$rules_json" "$runs_json" "$expected_sha" <<'PY' || return $?
import json, pathlib, re, sys
rules = json.loads(pathlib.Path(sys.argv[1]).read_text())
runs = json.loads(pathlib.Path(sys.argv[2]).read_text())
expected = sys.argv[3]
if not re.fullmatch(r"[0-9a-f]{40}", expected):
    raise SystemExit("expected PR head is not a full commit SHA")
# The same App identity verify-release-source-proof.py requires at release time (IN-02). The branch rule's own app_id may
# be null, which GitHub reads as "any source"; the evidence is then still held to this identity, so a wildcard rule can
# never let a check posted by another App satisfy a recorded context.
TRUSTED_APP_ID, TRUSTED_APP_SLUG = 15368, "github-actions"
checks = rules.get("required_status_checks", {}).get("checks")
if checks is None:
    checks = [{"context": name} for name in rules.get("required_status_checks", {}).get("contexts", [])]
required = {item.get("context"): item.get("app_id") for item in checks if item.get("context")}
if not {"required-native", "fixture-repro", "preview-package-smoke"}.issubset(required):
    raise SystemExit("repository branch rules omit one of the three recorded required contexts")
for context in ("required-native", "fixture-repro", "preview-package-smoke"):
    rule_app = required[context]
    if rule_app is not None and (type(rule_app) is not int or rule_app != TRUSTED_APP_ID):
        raise SystemExit(f"branch rule for {context!r} does not trust the recorded GitHub App")
observed = {}
for run in runs.get("check_runs", []):
    if run.get("name") in required:
        observed.setdefault(run.get("name"), []).append(run)
for context in required:
    matches = observed.get(context, [])
    if not matches:
        raise SystemExit(f"required context {context!r} has no check-run evidence")
    for run in matches:
        if run.get("head_sha") != expected:
            raise SystemExit(f"required context {context!r} has stale check evidence")
        if run.get("status") != "completed" or run.get("conclusion") != "success":
            raise SystemExit(f"required context {context!r} is incomplete or concluded {run.get('conclusion')!r}")
        app = run.get("app") if isinstance(run.get("app"), dict) else {}
        if type(app.get("id")) is not int or app["id"] != TRUSTED_APP_ID or app.get("slug") != TRUSTED_APP_SLUG:
            raise SystemExit(f"required context {context!r} came from the wrong GitHub App")
PY
}

check_asset_inventory() {
  local api_json=$1 downloaded_dir=$2 tag=$3 source_sha=$4 release_id=$5
  REQUIRED_ASSETS=$(release_assets "$tag") python3 - "$api_json" "$downloaded_dir" "$tag" "$source_sha" "$release_id" <<'PY' || return $?
import hashlib, json, os, pathlib, re, sys
api_path, directory, tag, source_sha, release_id = sys.argv[1:]
assets = json.loads(pathlib.Path(api_path).read_text())
root = pathlib.Path(directory)
required = set(os.environ["REQUIRED_ASSETS"].split())
names = [asset.get("name") for asset in assets]
actual_names = set(names)
if len(names) != len(actual_names) or actual_names not in (required, required | {"SHA256SUMS", "release-receipt.json"}):
    raise SystemExit(f"draft asset inventory differs: missing={sorted(required-actual_names)}, extra={sorted(actual_names-required)}")
if not re.fullmatch(r"v\d+\.\d+\.\d+", tag) or not re.fullmatch(r"[0-9a-f]{40}", source_sha):
    raise SystemExit("release tag/source identity is malformed")
for asset in assets:
    path = root / asset["name"]
    if not path.is_file():
        raise SystemExit(f"downloaded draft asset is missing: {asset['name']}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    api_digest = asset.get("digest")
    if api_digest and api_digest != "sha256:" + digest:
        raise SystemExit(f"GitHub API digest differs from downloaded bytes: {asset['name']}")
    if not isinstance(asset.get("id"), int):
        raise SystemExit(f"GitHub API asset ID is missing: {asset['name']}")
for name in ("source-receipt.json", "candidate-receipt.json"):
    receipt = json.loads((root / name).read_text())
    for field, value in (("tag_name", tag), ("source_sha", source_sha), ("release_id", release_id), ("draft", True)):
        if receipt.get(field) != value:
            raise SystemExit(f"{name} has mismatched {field}")
sidecar = json.loads((root / "support-ledger.json").read_text())
if sidecar.get("schema_version") != 2:
    raise SystemExit("v0.2 release requires the schema-2 support sidecar")
if sidecar.get("tag") != tag or sidecar.get("source_sha") != source_sha:
    raise SystemExit("support sidecar is not bound to the exact tag/source")
if not re.fullmatch(r"[0-9a-f]{40}", sidecar.get("ledger", {}).get("git_blob_oid", "")):
    raise SystemExit("support sidecar is missing its tagged ledger blob identity")
if tag in ("v0.7.0", "v0.7.1"):
    archive = "gabbaboy-libretro-linux-x64.tar.gz"
    digest = hashlib.sha256((root / archive).read_bytes()).hexdigest()
    if (root / (archive + ".sha256")).read_bytes() != f"{digest}  {archive}\n".encode("ascii"):
        raise SystemExit("libretro checksum does not bind the downloaded archive")
    libretro = json.loads((root / "gabbaboy-libretro-linux-x64-build-receipt.json").read_text())
    if (libretro.get("source_revision"), libretro.get("version"), libretro.get("archive"),
            libretro.get("archive_sha256"), libretro.get("result")) != (source_sha, tag[1:], archive, digest, "passed"):
        raise SystemExit("libretro receipt does not bind the exact release source and archive")
manifest = json.loads((root / "candidate-platform-manifest.json").read_text())
if manifest.get("source_sha") != source_sha:
    raise SystemExit("platform manifest source SHA differs from candidate")
# The manifest is parsed strictly before any name-keyed map is built (WR-03): a repeated name cannot hide a wrong digest
# behind a right one, and a path-like name, a wrong-length or upper-case digest, or a missing key is a named refusal.
rows = manifest.get("assets")
if not isinstance(rows, list):
    raise SystemExit("platform manifest has a malformed asset list")
listed = {}
for item in rows:
    if (not isinstance(item, dict) or set(item) != {"name", "sha256"} or not isinstance(item["name"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item["name"])
            or not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
        raise SystemExit(f"platform manifest has a malformed asset entry: {str(item)[:80]!r}")
    if item["name"] in listed:
        raise SystemExit(f"platform manifest names {item['name']} more than once")
    listed[item["name"]] = item["sha256"]
if set(listed) != required - {"candidate-platform-manifest.json"}:
    raise SystemExit("platform manifest asset set differs from the release inventory")
for name in required - {"candidate-platform-manifest.json"}:
    if name not in listed or listed[name] != hashlib.sha256((root / name).read_bytes()).hexdigest():
        raise SystemExit(f"platform manifest does not bind downloaded bytes: {name}")
PY
  check_required_asset_sidecars "$downloaded_dir"
}

check_final_receipt() {
  local assets_json=$1 directory=$2 tag=$3 source_sha=$4 release_id=$5
  REQUIRED_ASSETS=$(release_assets "$tag") python3 - "$assets_json" "$directory" "$tag" "$source_sha" "$release_id" <<'PY' || return $?
import hashlib, json, os, pathlib, re, sys
assets = json.loads(pathlib.Path(sys.argv[1]).read_text())
root = pathlib.Path(sys.argv[2])
tag, source, release_id = sys.argv[3:]
expected_count = len(os.environ["REQUIRED_ASSETS"].split()) + 2
if len(assets) != expected_count or len({a.get("name") for a in assets}) != expected_count:
    raise SystemExit(f"published candidate must contain exactly {expected_count} unique assets including final receipts")
receipt = json.loads((root / "release-receipt.json").read_text())
if receipt.get("tag") != tag or receipt.get("source_sha") != source or str(receipt.get("release_id")) != release_id:
    raise SystemExit("release receipt tag, source SHA, or release ID mismatch")
manifest_sha = hashlib.sha256((root / "SHA256SUMS").read_bytes()).hexdigest()
if receipt.get("sha256sums_sha256") != manifest_sha:
    raise SystemExit("release receipt does not bind the final SHA256SUMS manifest")
# The manifest is parsed strictly before any map is built, so a repeated name cannot collapse into one entry and a
# malformed, path-like or differently spaced line cannot be read as something else. The producer writes exactly
# "<64 hex>  <asset name>\n" per asset.
try:
    sums_text = (root / "SHA256SUMS").read_bytes().decode("utf-8")
except UnicodeDecodeError:
    raise SystemExit("SHA256SUMS is not UTF-8")
sums_lines = sums_text.split("\n")
if sums_lines.pop() != "":
    raise SystemExit("SHA256SUMS must end with a newline")
listed = {}
for line in sums_lines:
    entry = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9._-]*)", line)
    if not entry:
        raise SystemExit(f"SHA256SUMS has a malformed or path-like line: {line[:80]!r}")
    digest, name = entry.groups()
    if name in listed:
        raise SystemExit(f"SHA256SUMS names {name} more than once")
    listed[name] = digest
for name, digest in listed.items():
    if name not in {asset["name"] for asset in assets}:
        raise SystemExit(f"SHA256SUMS names an absent API asset: {name}")
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
        raise SystemExit(f"SHA256SUMS differs from downloaded bytes: {name}")
if set(listed) != {asset["name"] for asset in assets} - {"SHA256SUMS", "release-receipt.json"}:
    raise SystemExit("SHA256SUMS must cover every candidate asset and omit its own/final receipt digest")
for asset in assets:
    path = root / asset["name"]
    if not path.is_file():
        raise SystemExit(f"final downloaded asset missing: {asset['name']}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if asset.get("digest") and asset["digest"] != "sha256:" + digest:
        raise SystemExit(f"GitHub API digest differs from final downloaded bytes: {asset['name']}")
PY
}

check_runner_evidence() {
  local receipt_path=$1 build_path=$2 tag=$3 source_sha=$4 smoke_runner=$5
  python3 - "$receipt_path" "$build_path" "$tag" "$source_sha" "$smoke_runner" <<'PY' || return $?
import hashlib, json, pathlib, re, sys
receipt_path, build_path, expected_tag, expected_source, expected_smoke_runner = sys.argv[1:]
receipt = json.loads(pathlib.Path(receipt_path).read_text())
build_receipt_bytes = pathlib.Path(build_path).read_bytes()
build_receipt = json.loads(build_receipt_bytes)
if receipt.get("tag_name") != expected_tag or receipt.get("source_sha") != expected_source:
    raise SystemExit("candidate runner evidence has a mismatched tag or source SHA")
if not re.fullmatch(r"v\d+\.\d+\.\d+", expected_tag) or not re.fullmatch(r"[0-9a-f]{40}", expected_source):
    raise SystemExit("expected tag/source identity is malformed")
if receipt.get("build_receipt_sha256") != hashlib.sha256(build_receipt_bytes).hexdigest():
    raise SystemExit("candidate does not bind the exact downloaded build receipt bytes")
candidate_build_runner = receipt.get("build", {}).get("runner")
recorded_build_runner = build_receipt.get("build", {}).get("runner")
if not recorded_build_runner or candidate_build_runner != recorded_build_runner:
    raise SystemExit("candidate build runner differs from the build receipt provenance")
if receipt.get("smoke", {}).get("runner") != expected_smoke_runner or not expected_smoke_runner:
    raise SystemExit("candidate smoke runner differs from the downloaded-byte smoke environment")
PY
}

check_digest_sidecar() {
  local sidecar=$1 archive=$2
  python3 - "$sidecar" "$archive" <<'PY' || return $?
import hashlib, pathlib, re, sys
sidecar_path, archive_path = map(pathlib.Path, sys.argv[1:])
contents = sidecar_path.read_bytes()
match = re.fullmatch(rb"([0-9a-fA-F]{64})\r?\n?", contents)
if not match:
    raise SystemExit("digest sidecar must contain exactly one 64-hex digest line")
expected = match.group(1).decode("ascii").lower()
actual = hashlib.sha256(archive_path.read_bytes()).hexdigest().lower()
if expected != actual:
    raise SystemExit("digest sidecar does not match downloaded archive bytes")
PY
}

# The independent tamper check for evidence a failed earlier attempt already attached (IN-01). It reads only the attachments
# and the live asset list, never the producer's regenerated copies, so it runs BEFORE those copies are replaced and its
# verdict cannot depend on them. It binds identity (tag, version, source SHA), the sidecar to the attached corpus receipt
# bytes, each attachment to the digest GitHub reports for it, and the draft to the allowed inventory. Semantic owner
# validation of the same bytes still follows in --check-v02-evidence before any publication.
check_attached_evidence() {
  local tag=$1 source_sha=$2 api_json=$3 root=$4
  REQUIRED_ASSETS=$(release_assets "$tag") python3 - "$tag" "$source_sha" "$api_json" "$root" <<'PY' || return $?
import hashlib, json, os, pathlib, re, sys
tag, source, api_path, root = sys.argv[1:]
MAX = 8 * 1024 * 1024
EVIDENCE = ("support-ledger.json", "cgb-corpus-receipt.json", "v02-fuzz-receipt.json", "v02-performance-receipt.json")
if not re.fullmatch(r"v\d+\.\d+\.\d+", tag) or not re.fullmatch(r"[0-9a-f]{40}", source):
    raise SystemExit("attached-evidence check: the tag or source SHA is malformed")
allowed = set(os.environ["REQUIRED_ASSETS"].split()) | {"SHA256SUMS", "release-receipt.json"}
try:
    rows = json.loads(pathlib.Path(api_path).read_text(encoding="utf-8"))
except (OSError, UnicodeDecodeError, json.JSONDecodeError):
    raise SystemExit("attached-evidence check: the live asset list is unreadable")
if not isinstance(rows, list) or len(rows) > 100 or any(not isinstance(row, dict) or not isinstance(row.get("name"), str) for row in rows):
    raise SystemExit("attached-evidence check: the live asset list is malformed")
names = [row["name"] for row in rows]
if len(names) != len(set(names)) or not set(names) <= allowed:
    raise SystemExit(f"draft carries an unknown or duplicated asset: unknown={sorted(set(names) - allowed)}")
live = {row["name"]: row for row in rows}
# The retry downloads each attached evidence asset to <root>/attached-<name>/<name>; an asset that was not attached has no file.
paths = [pathlib.Path(root) / f"attached-{name}" / name for name in EVIDENCE if (pathlib.Path(root) / f"attached-{name}" / name).is_file()]
got = {}
for path in paths:
    data = path.read_bytes()
    if not data or len(data) > MAX:
        raise SystemExit(f"attached {path.name} is empty or exceeds the {MAX}-byte bound")
    row = live.get(path.name)
    if row is None or row.get("digest") != "sha256:" + hashlib.sha256(data).hexdigest():
        raise SystemExit(f"attached {path.name} differs from the digest GitHub reports for it")
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise SystemExit(f"attached {path.name} is not valid UTF-8 JSON")
    if not isinstance(document, dict):
        raise SystemExit(f"attached {path.name} is not a JSON object")
    got[path.name] = (data, document)
sidecar, corpus = got.get("support-ledger.json"), got.get("cgb-corpus-receipt.json")
if (sidecar is None) != (corpus is None):
    raise SystemExit("the support sidecar and the corpus receipt must be attached together")
if sidecar is not None:
    if (sidecar[1].get("schema_version") != 2 or sidecar[1].get("tag") != tag or sidecar[1].get("source_sha") != source
            or sidecar[1].get("version") != tag[1:]):
        raise SystemExit("attached support sidecar is not the schema-2 sidecar of this exact tag and source")
    if sidecar[1].get("corpus_receipt_sha256") != hashlib.sha256(corpus[0]).hexdigest():
        raise SystemExit("attached support sidecar does not bind the attached corpus receipt bytes")
fuzz = got.get("v02-fuzz-receipt.json")
if fuzz is not None and fuzz[1].get("source_sha") != source:
    raise SystemExit("attached fuzz receipt is not bound to the exact source revision")
performance = got.get("v02-performance-receipt.json")
if performance is not None:
    candidate = (performance[1].get("source") or {}).get("candidate") or {}
    if performance[1].get("result") != "passed" or not re.fullmatch(r"[0-9a-f]{40}", str(candidate.get("sha", ""))):
        raise SystemExit("attached performance receipt is not a passed receipt with a candidate source revision")
print(f"PASS: {len(got)} attached evidence assets are bound to {tag} before any reuse")
PY
}

# Owner validators for the sidecar, performance, fuzz and source-archive receipts run from this script's own
# checkout (the judge, $ROOT). The exact tag checkout the caller is standing in is data: it is passed to the
# delivery checker as --source-root, and the performance and fuzz receipts bind that checkout's HEAD.
check_v02_evidence() {
  local directory=$1 tag=$2 source_sha=$3 archive=$4 rehearsal=${5:-} repo_root
  [[ -z "$rehearsal" || "$rehearsal" == --rehearsal ]] || fail 'the only optional argument is --rehearsal (pre-merge rehearsal)'
  repo_root=$(git rev-parse --show-toplevel 2>/dev/null) || fail 'v0.2 evidence validation must run in the exact tag checkout'
  [[ $(git -C "$repo_root" rev-parse HEAD) == "$source_sha" ]] || fail 'checkout HEAD differs from the frozen source SHA'
  # The entry point and every delegated validator come from this script's own checkout (the judge); the exact
  # tag checkout in the current directory is only the subject whose bytes are judged (Plan 05 separation).
  python3 -I "$ROOT/tests/scripts/verify-v02-delivery.py" --check-evidence "$directory" \
    --tag "$tag" --source-sha "$source_sha" --source-archive "$archive" \
    --judge-root "$ROOT" --source-root "$repo_root" ${rehearsal:+"$rehearsal"}
}

fetch_source_archive() {
  local repo=$1 tag=$2 destination=$3
  python3 -I "$ROOT/.github/scripts/download-release-artifact.py" "https://github.com/$repo/archive/refs/tags/$tag.tar.gz" "$destination" \
    --max-bytes 1073741824 --total-timeout 600
}

# Recovery after a publication or readback error. Live release state is read BEFORE any decision, and
# the only outcomes are: verify a published release, reuse an identical draft, or upload only the
# missing assets. Nothing here writes to GitHub. Only runs of the release workflow can block it; unrelated
# CI on the same commit never does. Runs in a subshell so the scratch directory trap is scoped to this call.
RELEASE_WORKFLOW_PATH=.github/workflows/release-please.yml
recovery_decision() (
  local release_id=$1 tag=$2 source_sha=$3 expected=$4 run_id=$5 run_attempt=$6 scope=$7 repo
  [[ "$release_id" =~ ^[0-9]+$ && "$run_id" =~ ^[0-9]+$ && "$run_attempt" =~ ^[0-9]+$ ]] || fail 'release, run and attempt identifiers must be numeric'
  [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ && "$source_sha" =~ ^[0-9a-f]{40}$ ]] || fail 'release tag or source SHA is malformed'
  [[ "$scope" == full || "$scope" == subset ]] || fail 'recovery scope must be full or subset'
  [[ -s "$expected" ]] || fail 'the trusted expected inventory is missing'
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-recovery.XXXXXX")
  trap 'rm -rf "$tmp"' EXIT HUP INT TERM
  repo=$(repo_identity) || exit 1
  gh api "repos/$repo/releases/$release_id" > "$tmp/release.json" || fail 'live release state could not be read'
  [[ $(jq -r .tag_name "$tmp/release.json") == "$tag" ]] || fail 'live release tag differs from the frozen tag'
  gh api "repos/$repo/releases/$release_id/assets?per_page=100" > "$tmp/assets.json" || fail 'live release assets could not be read'
  [[ $(gh api "repos/$repo/commits/$tag" --jq .sha) == "$source_sha" ]] || fail 'live tag does not resolve to the frozen source SHA'
  gh api "repos/$repo/actions/workflows/${RELEASE_WORKFLOW_PATH##*/}/runs?per_page=100" \
    --jq '[.workflow_runs[] | {id, run_attempt, status, head_sha, path, event}]' > "$tmp/runs.json" || fail 'live workflow runs could not be read'
  python3 -I "$ROOT/.github/scripts/verify-published-release-assets.py" --decide \
    "$tmp/release.json" "$tmp/assets.json" "$expected" "$tmp/runs.json" "$run_id" "$run_attempt" \
    "$RELEASE_WORKFLOW_PATH" "$source_sha" "$scope"
)

check_required_asset_sidecars() {
  local directory=$1 platform
  for platform in macos-arm64 windows-x64; do
    check_digest_sidecar \
      "$directory/gabbaboy-core-$platform.tar.gz.sha256" \
      "$directory/gabbaboy-core-$platform.tar.gz" || return $?
  done
}

# expect_reject LABEL REASON COMMAND...: the command must fail and its message must contain REASON.
expect_reject() {
  local label=$1 reason=$2 output
  shift 2
  if output=$("$@" 2>&1); then
    fail "gate accepted $label"
  fi
  [[ "$output" == *"$reason"* ]] || fail "gate rejected $label for the wrong reason: $output"
}

# Fixture for the attached-evidence check: four consistent attachments and the live asset list that reports their digests.
# $2 names one defect to build in.
attached_fixture() {
  local dir=$1 defect=${2:-}
  python3 - "$dir" "$defect" <<'PY' || return $?
import hashlib, json, pathlib, sys
root, defect = pathlib.Path(sys.argv[1]), sys.argv[2]
root.mkdir(parents=True)
source, tag = "c" * 40, "v0.2.0"
def digest(data): return hashlib.sha256(data).hexdigest()
corpus = b'{"corpus": "complete"}\n'
files = {
    "cgb-corpus-receipt.json": corpus,
    "v02-fuzz-receipt.json": json.dumps({"source_sha": "d" * 40 if defect == "fuzz-stale" else source, "status": "complete"}).encode(),
    "v02-performance-receipt.json": json.dumps({"result": "passed", "source": {"candidate": {"sha": source}}}).encode(),
}
sidecar = {"schema_version": 2, "tag": "v9.9.9" if defect == "sidecar-tag" else tag, "version": "0.2.0", "source_sha": source,
           "corpus_receipt_sha256": digest(b"altered\n" if defect == "sidecar-binding" else corpus)}
files["support-ledger.json"] = json.dumps(sidecar).encode()
if defect == "partial":
    del files["cgb-corpus-receipt.json"]
rows = [{"name": name, "id": 100 + i, "digest": "sha256:" + ("0" * 64 if defect == "digest" and name == "v02-fuzz-receipt.json" else digest(data))}
        for i, (name, data) in enumerate(sorted(files.items()))]
if defect == "unknown":
    rows.append({"name": "unknown-extra-asset.bin", "id": 999, "digest": "sha256:" + "0" * 64})
if defect == "duplicate":
    rows.append(dict(rows[0], id=998))
for name, data in files.items():
    (root / f"attached-{name}").mkdir()
    (root / f"attached-{name}" / name).write_bytes(data)
(root / "api-assets.json").write_text(json.dumps(rows))
PY
}

attached_self_test() {
  local base=$1 defect good
  good=$(printf 'c%.0s' {1..40})
  attached_fixture "$base/good"
  check_attached_evidence v0.2.0 "$good" "$base/good/api-assets.json" "$base/good" > /dev/null
  rm -rf "$base"/good/attached-*
  check_attached_evidence v0.2.0 "$good" "$base/good/api-assets.json" "$base/good" > /dev/null
  for defect in sidecar-binding sidecar-tag fuzz-stale digest unknown duplicate partial; do
    attached_fixture "$base/$defect" "$defect"
  done
  expect_reject 'a sidecar that binds other corpus bytes' 'does not bind the attached corpus receipt bytes' \
    check_attached_evidence v0.2.0 "$good" "$base/sidecar-binding/api-assets.json" "$base/sidecar-binding"
  expect_reject 'a sidecar of another tag' 'not the schema-2 sidecar of this exact tag and source' \
    check_attached_evidence v0.2.0 "$good" "$base/sidecar-tag/api-assets.json" "$base/sidecar-tag"
  expect_reject 'a fuzz receipt of another source' 'not bound to the exact source revision' \
    check_attached_evidence v0.2.0 "$good" "$base/fuzz-stale/api-assets.json" "$base/fuzz-stale"
  expect_reject 'bytes that differ from the digest GitHub reports' 'differs from the digest GitHub reports' \
    check_attached_evidence v0.2.0 "$good" "$base/digest/api-assets.json" "$base/digest"
  expect_reject 'an unknown extra asset in the draft' 'unknown or duplicated asset' \
    check_attached_evidence v0.2.0 "$good" "$base/unknown/api-assets.json" "$base/unknown"
  expect_reject 'a duplicated asset name in the draft' 'unknown or duplicated asset' \
    check_attached_evidence v0.2.0 "$good" "$base/duplicate/api-assets.json" "$base/duplicate"
  expect_reject 'a sidecar attached without its corpus receipt' 'must be attached together' \
    check_attached_evidence v0.2.0 "$good" "$base/partial/api-assets.json" "$base/partial"
  expect_reject 'a source SHA that is not full' 'malformed' check_attached_evidence v0.2.0 abc "$base/good/api-assets.json" "$base/good"
  printf 'PASS: attached evidence is bound to the tag, its digests and the allowed inventory; rejected: stale, mismatched, partial and unknown attachments\n'
}

# Build one draft (or final) inventory from REQUIRED_ASSETS. $5 omits an asset, $6 breaks one binding.
inventory_fixture() {
  local dir=$1 tag=$2 sha=$3 release_id=$4 omit=${5:-} defect=${6:-} final=${7:-}
  REQUIRED_ASSETS=$(release_assets "$tag") python3 - "$dir" "$tag" "$sha" "$release_id" "$omit" "$defect" "$final" <<'PY' || return $?
import hashlib, json, os, pathlib, sys
root, tag, sha, release_id, omit, defect, final = sys.argv[1:]
directory = pathlib.Path(root) / "dir"
directory.mkdir(parents=True)
names = os.environ["REQUIRED_ASSETS"].split()
def digest(data): return hashlib.sha256(data).hexdigest()
content = {name: f"bytes of {name}\n".encode() for name in names}
if tag in ("v0.7.0", "v0.7.1"):
    archive = "gabbaboy-libretro-linux-x64.tar.gz"
    archive_digest = digest(content[archive])
    checksum = archive_digest if defect != "libretro-checksum" else "0" * 64
    content[archive + ".sha256"] = f"{checksum}  {archive}\n".encode("ascii")
    content["gabbaboy-libretro-linux-x64-build-receipt.json"] = json.dumps({
        "source_revision": sha if defect != "libretro-source" else "0" * 40,
        "version": tag[1:], "archive": archive, "archive_sha256": archive_digest, "result": "passed",
    }).encode()
for name in ("source-receipt.json", "candidate-receipt.json"):
    content[name] = json.dumps({"tag_name": tag, "source_sha": sha, "release_id": release_id, "draft": True}).encode()
content["support-ledger.json"] = json.dumps({"schema_version": 1 if defect == "schema1" else 2, "tag": tag, "source_sha": sha,
                                             "ledger": {"git_blob_oid": "d" * 40}}).encode()
for platform in ("macos-arm64", "windows-x64"):
    content[f"gabbaboy-core-{platform}.tar.gz.sha256"] = (digest(content[f"gabbaboy-core-{platform}.tar.gz"]) + "\n").encode()
if defect == "sidecar":
    content["gabbaboy-core-macos-arm64.tar.gz.sha256"] = ("0" * 64 + "\n").encode()
manifest_rows = [{"name": n, "sha256": digest(content[n])} for n in names if n != "candidate-platform-manifest.json"]
if defect == "manifest-duplicate":
    # A wrong digest first and the right one last: a name-keyed map keeps only the last entry and would pass.
    manifest_rows.insert(0, dict(manifest_rows[0], sha256="0" * 64))
elif defect == "manifest-malformed-name":
    manifest_rows[0] = dict(manifest_rows[0], name="../" + manifest_rows[0]["name"])
elif defect == "manifest-short-digest":
    manifest_rows[0] = dict(manifest_rows[0], sha256=manifest_rows[0]["sha256"][:63])
elif defect == "manifest-upper-digest":
    manifest_rows[0] = dict(manifest_rows[0], sha256=manifest_rows[0]["sha256"].upper())
elif defect == "manifest-no-digest":
    manifest_rows[0] = {"name": manifest_rows[0]["name"]}
elif defect == "manifest-not-a-list":
    manifest_rows = {"name": "x"}
content["candidate-platform-manifest.json"] = json.dumps({"source_sha": sha, "assets": manifest_rows}).encode()
if defect == "stale":
    content["v02-fuzz-receipt.json"] = b"altered after the platform manifest\n"
if final:
    lines = [f"{digest(content[n])}  {n}\n" for n in sorted(names)]
    if defect == "sums-duplicate":
        lines.append(lines[0])
    elif defect == "sums-malformed":
        lines[0] = lines[0].replace("  ", " ", 1)
    elif defect == "sums-pathlike":
        lines[0] = lines[0].replace("  ", "  ../", 1)
    elif defect == "sums-no-newline":
        lines[-1] = lines[-1].rstrip("\n")
    elif defect == "sums-short-digest":
        lines[0] = lines[0][1:]
    elif defect == "sums-upper-digest":
        lines[0] = lines[0][:64].upper() + lines[0][64:]
    elif defect == "sums-blank-line":
        lines.insert(1, "\n")
    elif defect == "sums-crlf":
        lines = [line[:-1] + "\r\n" for line in lines]
    elif defect == "sums-extra-space":
        lines[0] = lines[0].replace("  ", "   ", 1)
    content["SHA256SUMS"] = "".join(lines).encode()
    content["release-receipt.json"] = json.dumps({"tag": tag, "source_sha": sha, "release_id": release_id,
                                                  "sha256sums_sha256": digest(content["SHA256SUMS"])}).encode()
    if final == "final-short":
        del content["release-receipt.json"]
if omit:
    del content[omit]
api = []
for index, (name, data) in enumerate(sorted(content.items()), start=1):
    (directory / name).write_bytes(data)
    api.append({"id": index, "name": name, "digest": "sha256:" + digest(data)})
(pathlib.Path(root) / "api.json").write_text(json.dumps(api))
PY
}

# Drive the real --check-recovery CLI with an executable fake gh on PATH. The fake serves raw API-shaped documents and
# applies the caller's --jq, so the production queries are exercised; every call is logged to prove that live release
# state is read first, that nothing writes to GitHub, and that the scratch directory is removed on every exit path.
recovery_self_test() {
  local dir=$1 sha
  sha=$(printf 'c%.0s' {1..40})
  mkdir -p "$dir/bin" "$dir/tmp"
  python3 - "$dir" "$sha" <<'PY' || return $?
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
sha = sys.argv[2]
other = "d" * 40
rows, expected = [], []
for index, name in enumerate(("a.tar.gz", "b.json"), 1):
    data = f"{name} bytes".encode()
    digest = hashlib.sha256(data).hexdigest()
    rows.append({"id": index, "name": name, "size": len(data), "digest": "sha256:" + digest})
    expected.append({"name": name, "size": len(data), "sha256": digest})
final = []
for index, name in ((90, "SHA256SUMS"), (91, "release-receipt.json")):
    data = f"{name} bytes".encode()
    final.append({"id": index, "name": name, "size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()})
def dump(name, value): (root / name).write_text(json.dumps(value))
dump("assets-complete.json", rows)
dump("assets-changed.json", [dict(rows[0], digest="sha256:" + "0" * 64), rows[1]])
dump("assets-partial.json", rows[:1])
dump("assets-published.json", rows + final)
dump("assets-published-changed.json", [dict(rows[0], digest="sha256:" + "0" * 64), rows[1]] + final)
dump("expected.json", expected)
dump("commit.json", {"sha": sha})
dump("repo.json", {"nameWithOwner": "szTheory/gabbaboy"})
dump("release-draft.json", {"tag_name": "v0.2.0", "draft": True})
dump("release-published.json", {"tag_name": "v0.2.0", "draft": False})
RP = ".github/workflows/release-please.yml"
def run(index, status="completed", attempt=1, path=RP, head=sha, event="push"):
    return {"id": index, "run_attempt": attempt, "status": status, "path": path, "head_sha": head, "event": event}
def runs(*items): return {"total_count": len(items), "workflow_runs": list(items)}
dump("runs-quiet.json", runs(run(7)))
dump("runs-ci.json", runs(run(7), run(8, "in_progress", path=".github/workflows/ci.yml"), run(9, "queued", path=".github/workflows/ci.yml")))
dump("runs-other-push.json", runs(run(7), run(10, "in_progress", head=other)))
dump("runs-active.json", runs(run(7), run(11, "in_progress")))
dump("runs-dispatch.json", runs(run(7), run(12, "queued", head=other, event="workflow_dispatch")))
dump("runs-stale.json", runs(run(7, attempt=2)))
dump("runs-absent.json", runs(run(13)))
PY
  cat > "$dir/bin/gh" <<'GH'
#!/usr/bin/env bash
# Fake GitHub CLI: serves fixture documents and applies --jq, like the real one.
printf '%s\n' "$*" >> "$FAKE_LOG"
args=("$@"); jq_filter=''
for ((i = 0; i < ${#args[@]}; i++)); do [[ ${args[i]} == --jq ]] && jq_filter=${args[i+1]}; done
[[ -z "${FAKE_FAIL:-}" || "$*" != *"$FAKE_FAIL"* ]] || exit 1
case "$*" in
  'repo view'*) file=repo.json ;;
  *"/releases/424242/assets"*) file="$FAKE_ASSETS.json" ;;
  *"/releases/424242") file="release-$FAKE_RELEASE.json" ;;
  *"/commits/v0.2.0"*) file=commit.json ;;
  *"/actions/workflows/release-please.yml/runs"*) file="$FAKE_RUNS.json" ;;
  *) exit 1 ;;
esac
# Like gh --jq: strings print raw, other values print as compact JSON.
if [[ -n "$jq_filter" ]]; then jq -r "($jq_filter) | if type == \"string\" then . else tojson end" "$FAKE_DIR/$file"; else cat "$FAKE_DIR/$file"; fi
GH
  chmod +x "$dir/bin/gh"
  local row release assets runs outcome reason status log="$dir/gh-calls.log" fail_on
  # release | assets | runs | outcome (decision text or REJECT) | reason fragment | gh call that fails
  for row in "draft|assets-complete|runs-quiet|draft-reuse||" "draft|assets-complete|runs-quiet|draft-reuse||" \
             "draft|assets-complete|runs-ci|draft-reuse||" "draft|assets-complete|runs-other-push|draft-reuse||" \
             "draft|assets-partial|runs-quiet|draft-upload-missing:b.json||" \
             "published|assets-published|runs-quiet|published-verified||" \
             "draft|assets-changed|runs-quiet|REJECT|never overwritten|" \
             "draft|assets-complete|runs-active|REJECT|concurrent publication|" \
             "draft|assets-complete|runs-dispatch|REJECT|concurrent publication|" \
             "draft|assets-complete|runs-stale|REJECT|stale|" \
             "draft|assets-complete|runs-absent|REJECT|not in the live|" \
             "published|assets-published-changed|runs-quiet|REJECT|published release does not carry|" \
             "draft|assets-complete|runs-quiet|REJECT|live release assets could not be read|/releases/424242/assets" \
             "draft|assets-complete|runs-quiet|REJECT|live workflow runs could not be read|/actions/workflows/"; do
    IFS='|' read -r release assets runs outcome reason fail_on <<<"$row"
    : > "$log"
    rm -rf "$dir/tmp" && mkdir -p "$dir/tmp"
    output=$(PATH="$dir/bin:$PATH" FAKE_DIR="$dir" FAKE_LOG="$log" FAKE_RELEASE="$release" FAKE_ASSETS="$assets" FAKE_RUNS="$runs" \
             FAKE_FAIL="$fail_on" TMPDIR="$dir/tmp" \
             bash "$ROOT/.github/scripts/verify-release-gates.sh" --check-recovery 424242 v0.2.0 "$sha" "$dir/expected.json" 7 1 full 2>&1) && status=0 || status=$?
    if [[ $outcome == REJECT ]]; then
      [[ $status -ne 0 && "$output" == *"$reason"* && "$output" != *PASS* ]] || fail "recovery accepted or mis-diagnosed $row: $output"
    else
      [[ $status -eq 0 && "$output" == "$outcome" ]] || fail "recovery decided wrongly for $row: $output"
    fi
    [[ $(sed -n 2p "$log") == *'/releases/424242' ]] || fail "recovery did not read live release state first for $row"
    ! grep -Eq 'release (upload|edit|delete|create)|-X |--method|-f |--field|-F ' "$log" || fail "recovery wrote to GitHub for $row"
    ! compgen -G "$dir/tmp/*" >/dev/null || fail "recovery left scratch files behind for $row"
  done
  # The evidence attacher's workspace root is not a git work tree. With GH_REPO set the repository comes from it and
  # `gh repo view` is never called; without GH_REPO (or with a malformed one) the decision refuses.
  local nongit="$dir/not-a-work-tree" repo_case
  mkdir -p "$nongit"
  for repo_case in 'szTheory/gabbaboy|ok' '|REJECT repository identity could not be read' 'not a repo|REJECT repository identity is malformed'; do
    : > "$log"
    rm -rf "$dir/tmp" && mkdir -p "$dir/tmp"
    output=$(cd "$nongit" && PATH="$dir/bin:$PATH" FAKE_DIR="$dir" FAKE_LOG="$log" FAKE_RELEASE=draft FAKE_ASSETS=assets-complete \
             FAKE_RUNS=runs-quiet FAKE_FAIL='repo view' TMPDIR="$dir/tmp" GH_REPO="${repo_case%%|*}" \
             bash "$ROOT/.github/scripts/verify-release-gates.sh" --check-recovery 424242 v0.2.0 "$sha" "$dir/expected.json" 7 1 full 2>&1) && status=0 || status=$?
    if [[ ${repo_case#*|} == ok ]]; then
      [[ $status -eq 0 && "$output" == draft-reuse ]] || fail "recovery from a non-git directory with GH_REPO set failed: $output"
      ! grep -q 'repo view' "$log" || fail 'recovery asked gh to resolve the repository although GH_REPO was set'
      [[ $(sed -n 1p "$log") == *'/releases/424242' ]] || fail 'recovery did not read live release state first from a non-git directory'
    else
      [[ $status -ne 0 && "$output" == *"${repo_case#*|REJECT }"* && "$output" != *PASS* ]] || fail "recovery from a non-git directory accepted or mis-diagnosed GH_REPO='${repo_case%%|*}': $output"
    fi
  done
  printf 'PASS: recovery reads the repository from GH_REPO in a non-git directory; rejected: GH_REPO unset or malformed\n'
  printf 'PASS: recovery CLI reads live release state first, writes nothing, ignores unrelated CI and cleans up on every exit\n'
  printf 'rejected: changed attachment, concurrent eligible release, concurrent retry dispatch, stale and absent attempt, changed published assets, unreadable live state\n'
}

# The gate's own source-archive fetch must go through the bounded helper with the byte and time caps. A shim python3
# records what the real fetch_source_archive runs; nothing here touches the network.
fetch_source_archive_self_test() {
  local dir=$1 log expect_text
  mkdir -p "$dir/bin"
  log="$dir/fetch-calls.log"
  cat > "$dir/bin/python3" <<'SHIM'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$FETCH_LOG"
SHIM
  chmod +x "$dir/bin/python3"
  : > "$log"
  PATH="$dir/bin:$PATH" FETCH_LOG="$log" fetch_source_archive szTheory/gabbaboy v0.2.0 "$dir/source.tar.gz"
  [[ $(wc -l < "$log") -eq 1 ]] || fail 'source archive fetch did not run exactly one download'
  expect_text=$(cat "$log")
  [[ "$expect_text" == "-I $ROOT/.github/scripts/download-release-artifact.py https://github.com/szTheory/gabbaboy/archive/refs/tags/v0.2.0.tar.gz $dir/source.tar.gz --max-bytes 1073741824 --total-timeout 600" ]] \
    || fail "source archive fetch bypassed the bounded helper: $expect_text"
  printf 'PASS: source archive fetch runs the bounded download helper with byte and time caps\n'
}

case "$mode" in
  --list-assets)
    [[ $# -eq 2 && "$2" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail 'usage: verify-release-gates.sh --list-assets VERSION_TAG'
    release_assets "$2"
    ;;
  --self-test)
    [[ $# -eq 1 ]] || fail 'usage: verify-release-gates.sh --self-test'
    check_config
    policy_build_dir=${GBB_WORKFLOW_POLICY_BUILD_DIR:-"$ROOT/build"}
    if [[ "$policy_build_dir" != /* ]]; then policy_build_dir="$ROOT/$policy_build_dir"; fi
    # Executable privilege/trust wiring is judged by the bounded policy reader, not by counting text above.
    python3 -I "$ROOT/.github/scripts/verify-workflow-policy.py" --check --root "$ROOT" --build-dir "$policy_build_dir"
    python3 -I "$ROOT/.github/scripts/verify-workflow-policy.py" --self-test --build-dir "$policy_build_dir"
    bash "$ROOT/.github/scripts/produce-release-evidence.sh" --self-test
    python3 -I "$ROOT/.github/scripts/download-release-artifact.py" --self-test
    python3 "$ROOT/.github/scripts/verify-release-source-proof.py" --self-test
    temp=$(mktemp -d "${TMPDIR:-/tmp}/gb-release-gates.XXXXXX")
    trap 'rm -rf "$temp"' EXIT HUP INT TERM
    fetch_source_archive_self_test "$temp/fetch"
    # The release-candidate data contract runs standalone (no cmake): positive on this tree, negative on a fixture
    # tree whose release-please package is not a draft.
    bash "$ROOT/tests/scripts/verify-release-candidate.sh" --check-config
    config_root="$temp/check-config"
    for file in release-please-config.json .release-please-manifest.json CMakeLists.txt \
        .github/workflows/release.yml .github/workflows/release-please.yml \
        tests/scripts/verify-phase3-player.sh .github/scripts/verify-published-release-assets.py \
        tests/scripts/verify-release-candidate.sh; do
      mkdir -p "$config_root/$(dirname "$file")"
      cp "$ROOT/$file" "$config_root/$file"
    done
    bash "$config_root/tests/scripts/verify-release-candidate.sh" --check-config >/dev/null
    python3 - "$config_root/release-please-config.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
config = json.loads(path.read_text())
config["packages"]["."]["draft"] = False
path.write_text(json.dumps(config))
PY
    if config_output=$(bash "$config_root/tests/scripts/verify-release-candidate.sh" --check-config 2>&1); then
      fail 'release candidate config contract accepted a release-please package that is not a draft'
    fi
    [[ "$config_output" == *'plus draft and immediate tag'* ]] || fail "release candidate config contract rejected the non-draft package for the wrong reason: $config_output"
    printf 'rejected: release-please package that is not a draft (--check-config)\n'
    python3 - "$temp" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
head = "a" * 40
rules = {"required_status_checks": {"checks": [
    {"context": "required-native", "app_id": 15368},
    {"context": "fixture-repro", "app_id": 15368},
    {"context": "preview-package-smoke", "app_id": None}]}}
runs = {"check_runs": [{"name": name, "head_sha": head, "status": "completed", "conclusion": "success",
                         "app": {"id": app_id, "slug": "github-actions"}}
                        for name, app_id in (("required-native", 15368), ("fixture-repro", 15368),
                                             ("preview-package-smoke", 15368))]}
(root / "rules.json").write_text(json.dumps(rules))
(root / "runs.json").write_text(json.dumps(runs))
PY
    check_required_checks "$temp/rules.json" "$temp/runs.json" "$(printf 'a%.0s' {1..40})"
    cp "$temp/runs.json" "$temp/duplicate-success.json"
    python3 - "$temp/duplicate-success.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data["check_runs"].append(dict(data["check_runs"][0]))
path.write_text(json.dumps(data))
PY
    check_required_checks "$temp/rules.json" "$temp/duplicate-success.json" "$(printf 'a%.0s' {1..40})"
    cp "$temp/duplicate-success.json" "$temp/mixed-duplicate.json"
    python3 - "$temp/mixed-duplicate.json" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data["check_runs"][-1]["conclusion"] = "failure"
path.write_text(json.dumps(data))
PY
    if check_required_checks "$temp/rules.json" "$temp/mixed-duplicate.json" "$(printf 'a%.0s' {1..40})" >/dev/null 2>&1; then
      fail 'exact-head gate accepted mixed successful and failing duplicate check evidence'
    fi
    printf 'rejected: mixed duplicate required-check evidence\n'
    for mutation in stale failed omitted wrong-app; do
      cp "$temp/runs.json" "$temp/$mutation.json"
      python3 - "$temp/$mutation.json" "$mutation" <<'PY'
import json, pathlib, sys
path, kind = pathlib.Path(sys.argv[1]), sys.argv[2]
data = json.loads(path.read_text())
if kind == "stale": data["check_runs"][0]["head_sha"] = "b" * 40
elif kind == "failed": data["check_runs"][0]["conclusion"] = "failure"
elif kind == "omitted": data["check_runs"].pop()
elif kind == "wrong-app": data["check_runs"][0]["app"]["id"] = 1
path.write_text(json.dumps(data))
PY
      if check_required_checks "$temp/rules.json" "$temp/$mutation.json" "$(printf 'a%.0s' {1..40})" >/dev/null 2>&1; then
        fail "exact-head gate accepted $mutation required-check evidence"
      fi
      printf 'rejected: %s required-check evidence\n' "$mutation"
    done
    # IN-02: the same trusted GitHub App identity (id 15368, slug github-actions) is required of every recorded context at
    # PR time as at release time, whatever the branch rule says. A wildcard rule (app_id null) still gets the identity check on
    # the run itself, and a rule that names another App is refused outright.
    python3 - "$temp" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
rules = json.loads((root / "rules.json").read_text())
runs = json.loads((root / "runs.json").read_text())
def variant(name, mutate_rules=None, mutate_runs=None):
    r, c = json.loads(json.dumps(rules)), json.loads(json.dumps(runs))
    if mutate_rules: mutate_rules(r)
    if mutate_runs: mutate_runs(c)
    (root / f"in02-{name}-rules.json").write_text(json.dumps(r))
    (root / f"in02-{name}-runs.json").write_text(json.dumps(c))
# The wildcard context (preview-package-smoke) is the last run; its App is replaced.
variant("wildcard-other-app", mutate_runs=lambda c: c["check_runs"][2]["app"].update(id=1))
variant("wildcard-other-slug", mutate_runs=lambda c: c["check_runs"][2]["app"].update(slug="other-app"))
variant("wildcard-no-slug", mutate_runs=lambda c: c["check_runs"][2]["app"].pop("slug"))
variant("wildcard-no-app", mutate_runs=lambda c: c["check_runs"][2].pop("app"))
variant("rule-other-app", mutate_rules=lambda r: r["required_status_checks"]["checks"][0].update(app_id=1),
        mutate_runs=lambda c: c["check_runs"][0]["app"].update(id=1))
variant("rule-string-app", mutate_rules=lambda r: r["required_status_checks"]["checks"][1].update(app_id="15368"))
PY
    expect_reject 'a wildcard rule whose run came from another App' 'wrong GitHub App' \
      check_required_checks "$temp/in02-wildcard-other-app-rules.json" "$temp/in02-wildcard-other-app-runs.json" "$(printf 'a%.0s' {1..40})"
    expect_reject 'a wildcard rule whose run has another App slug' 'wrong GitHub App' \
      check_required_checks "$temp/in02-wildcard-other-slug-rules.json" "$temp/in02-wildcard-other-slug-runs.json" "$(printf 'a%.0s' {1..40})"
    expect_reject 'a wildcard rule whose run has no App slug' 'wrong GitHub App' \
      check_required_checks "$temp/in02-wildcard-no-slug-rules.json" "$temp/in02-wildcard-no-slug-runs.json" "$(printf 'a%.0s' {1..40})"
    expect_reject 'a wildcard rule whose run has no App at all' 'wrong GitHub App' \
      check_required_checks "$temp/in02-wildcard-no-app-rules.json" "$temp/in02-wildcard-no-app-runs.json" "$(printf 'a%.0s' {1..40})"
    expect_reject 'a branch rule that trusts another App' 'does not trust the recorded GitHub App' \
      check_required_checks "$temp/in02-rule-other-app-rules.json" "$temp/in02-rule-other-app-runs.json" "$(printf 'a%.0s' {1..40})"
    expect_reject 'a branch rule whose App id is not the integer id' 'does not trust the recorded GitHub App' \
      check_required_checks "$temp/in02-rule-string-app-rules.json" "$temp/in02-rule-string-app-runs.json" "$(printf 'a%.0s' {1..40})"
    printf 'rejected: required-check evidence from an untrusted App, whether the branch rule is a wildcard or names another App\n'
    mkdir -p "$temp/runner"
    python3 - "$temp/runner" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
build = {"tag_name": "v0.1.0", "source_sha": "a" * 40,
         "build": {"runner": "ubuntu-22.04/ubuntu22/20261004.315.1"}}
(root / "build.json").write_text(json.dumps(build))
candidate = {"tag_name": "v0.1.0", "source_sha": "a" * 40,
             "build_receipt_sha256": hashlib.sha256((root / "build.json").read_bytes()).hexdigest(),
             "build": {"runner": build["build"]["runner"]},
             "smoke": {"runner": "Linux smoke-host 6.8.0 x86_64 GNU/Linux"}}
(root / "candidate.json").write_text(json.dumps(candidate))
PY
    check_runner_evidence "$temp/runner/candidate.json" "$temp/runner/build.json" \
      v0.1.0 "$(printf 'a%.0s' {1..40})" 'Linux smoke-host 6.8.0 x86_64 GNU/Linux'
    for mutation in tag source digest; do
      cp "$temp/runner/candidate.json" "$temp/runner/$mutation.json"
      python3 - "$temp/runner/$mutation.json" "$mutation" <<'PY'
import json, pathlib, sys
path, kind = pathlib.Path(sys.argv[1]), sys.argv[2]
data = json.loads(path.read_text())
if kind == "tag": data["tag_name"] = "v0.1.1"
elif kind == "source": data["source_sha"] = "b" * 40
elif kind == "digest": data["build_receipt_sha256"] = "0" * 64
path.write_text(json.dumps(data))
PY
      if check_runner_evidence "$temp/runner/$mutation.json" "$temp/runner/build.json" \
        v0.1.0 "$(printf 'a%.0s' {1..40})" 'Linux smoke-host 6.8.0 x86_64 GNU/Linux' >/dev/null 2>&1; then
        fail "runner evidence gate accepted $mutation mismatch"
      fi
      printf 'rejected: runner evidence %s mismatch\n' "$mutation"
    done
    printf 'PASS: distinct build/smoke runner identities and bound release evidence\n'
    printf 'release archive bytes\n' > "$temp/archive.tar.gz"
    python3 - "$temp" <<'PY'
import hashlib, pathlib, sys
root = pathlib.Path(sys.argv[1])
digest = hashlib.sha256((root / "archive.tar.gz").read_bytes()).hexdigest()
(root / "digest.sha256").write_text(digest + "\n")
PY
    check_digest_sidecar "$temp/digest.sha256" "$temp/archive.tar.gz"
    cp "$temp/digest.sha256" "$temp/digest-mismatch.sha256"
    printf '%064d\n' 0 > "$temp/digest-mismatch.sha256"
    if check_digest_sidecar "$temp/digest-mismatch.sha256" "$temp/archive.tar.gz" >/dev/null 2>&1; then
      fail 'digest sidecar gate accepted a mismatched archive digest'
    fi
    printf 'rejected: mismatched digest-only sidecar\n'
    for malformed in multiline malformed; do
      if [[ "$malformed" == multiline ]]; then
        printf '%s\n%s\n' "$(cat "$temp/digest.sha256")" "$(cat "$temp/digest.sha256")" > "$temp/$malformed.sha256"
      else
        printf '%064d\n' 0 > "$temp/$malformed.sha256"
      fi
      if check_digest_sidecar "$temp/$malformed.sha256" "$temp/archive.tar.gz" >/dev/null 2>&1; then
        fail "digest sidecar gate accepted $malformed sidecar"
      fi
      printf 'rejected: %s digest-only sidecar\n' "$malformed"
    done
    mkdir -p "$temp/aggregate"
    for platform in macos-arm64 windows-x64; do
      printf '%s archive bytes\n' "$platform" > "$temp/aggregate/gabbaboy-core-$platform.tar.gz"
      python3 - "$temp/aggregate" "$platform" <<'PY'
import hashlib, pathlib, sys
root, platform = pathlib.Path(sys.argv[1]), sys.argv[2]
archive = root / f"gabbaboy-core-{platform}.tar.gz"
(root / (archive.name + ".sha256")).write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "\n")
PY
    done
    check_required_asset_sidecars "$temp/aggregate"
    printf 'PASS: aggregate gate accepts Mac and Windows digest-only sidecars\n'
    printf '%064d\n' 0 > "$temp/aggregate/gabbaboy-core-macos-arm64.tar.gz.sha256"
    if check_required_asset_sidecars "$temp/aggregate" >/dev/null 2>&1; then
      fail 'aggregate release gate accepted a mismatched Mac digest sidecar'
    fi
    printf 'rejected: aggregate gate detects mismatched platform sidecar\n'
    # Restore the valid sidecar first so the next rejection can only come from the sidecar being absent.
    python3 - "$temp/aggregate" <<'PY'
import hashlib, pathlib, sys
root = pathlib.Path(sys.argv[1])
archive = root / "gabbaboy-core-macos-arm64.tar.gz"
(root / (archive.name + ".sha256")).write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "\n")
PY
    check_required_asset_sidecars "$temp/aggregate"
    rm "$temp/aggregate/gabbaboy-core-windows-x64.tar.gz.sha256"
    if check_required_asset_sidecars "$temp/aggregate" >/dev/null 2>&1; then
      fail 'aggregate release gate accepted a missing platform sidecar'
    fi
    printf 'rejected: aggregate gate detects missing platform sidecar\n'
    printf 'PASS: one-line downloaded archive digest sidecar verification\n'
    inventory_fixture "$temp/inventory" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    check_asset_inventory "$temp/inventory/api.json" "$temp/inventory/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    printf 'PASS: complete v0.2 draft inventory reaches the aggregate gate\n'
    for defect in '' libretro-checksum libretro-source; do
      deck_fixture="$temp/deck-${defect:-valid}"
      deck_source=$(printf 'e%.0s' {1..40})
      inventory_fixture "$deck_fixture" v0.7.1 "$deck_source" 424242 '' "$defect"
      if [[ "$defect" == libretro-checksum ]]; then
        expect_reject 'a libretro checksum for the wrong archive' 'libretro checksum does not bind' \
          check_asset_inventory "$deck_fixture/api.json" "$deck_fixture/dir" v0.7.1 "$deck_source" 424242
      elif [[ "$defect" == libretro-source ]]; then
        expect_reject 'a libretro receipt for the wrong source' 'libretro receipt does not bind' \
          check_asset_inventory "$deck_fixture/api.json" "$deck_fixture/dir" v0.7.1 "$deck_source" 424242
      else
        check_asset_inventory "$deck_fixture/api.json" "$deck_fixture/dir" v0.7.1 "$deck_source" 424242
      fi
    done
    inventory_fixture "$temp/deck-missing" v0.7.1 "$deck_source" 424242 gabbaboy-libretro-linux-x64.tar.gz
    expect_reject 'an omitted libretro archive' 'draft asset inventory differs' \
      check_asset_inventory "$temp/deck-missing/api.json" "$temp/deck-missing/dir" v0.7.1 "$deck_source" 424242
    inventory_controls=0
    for asset in $REQUIRED_ASSETS; do
      inventory_fixture "$temp/omit-$asset" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "$asset"
      expect_reject "omission of $asset" 'draft asset inventory differs' \
        check_asset_inventory "$temp/omit-$asset/api.json" "$temp/omit-$asset/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
      inventory_controls=$((inventory_controls + 1))
    done
    printf 'rejected: %s single-asset omissions from the draft inventory\n' "$inventory_controls"
    inventory_fixture "$temp/stale-manifest" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" stale
    expect_reject 'evidence bytes altered after the platform manifest' 'platform manifest does not bind downloaded bytes' \
      check_asset_inventory "$temp/stale-manifest/api.json" "$temp/stale-manifest/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    printf 'rejected: evidence bytes altered after the platform manifest\n'
    inventory_fixture "$temp/schema1" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" schema1
    expect_reject 'a schema-1 support sidecar' 'schema-2 support sidecar' \
      check_asset_inventory "$temp/schema1/api.json" "$temp/schema1/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    printf 'rejected: schema-1 support sidecar\n'
    # WR-03: the platform manifest is parsed strictly before a name-keyed map exists, so a repeated name cannot hide a wrong
    # digest behind a right one and a malformed row is a named refusal, never a traceback.
    inventory_fixture "$temp/manifest-duplicate" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" manifest-duplicate
    expect_reject 'a platform manifest that lists one name twice' 'platform manifest names' \
      check_asset_inventory "$temp/manifest-duplicate/api.json" "$temp/manifest-duplicate/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    for defect in manifest-malformed-name manifest-short-digest manifest-upper-digest manifest-no-digest manifest-not-a-list; do
      inventory_fixture "$temp/$defect" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" "$defect"
      expect_reject "a platform manifest with $defect" 'platform manifest has a malformed' \
        check_asset_inventory "$temp/$defect/api.json" "$temp/$defect/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    done
    printf 'rejected: duplicate and malformed platform manifest entries before any map is built\n'
    # The draft and final gates reach the sidecar helper through the inventory check: a defective platform sidecar
    # must stop the real inventory gate, and the same fixture without the defect must pass it.
    inventory_fixture "$temp/bad-sidecar" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" sidecar
    expect_reject 'a platform sidecar that does not match its archive' 'digest sidecar does not match downloaded archive bytes' \
      check_asset_inventory "$temp/bad-sidecar/api.json" "$temp/bad-sidecar/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    printf 'rejected: inventory gate routes platform sidecars through the strict byte check\n'
    # The v0.2 evidence gate delegates to the owner validators from the judge checkout. Run its CLI from a real
    # checkout on evidence missing one owner receipt, and prove the control bites: with the receipt present the
    # failure must move past the missing-receipt reason.
    evidence="$temp/v02-evidence"
    mkdir -p "$evidence"
    for receipt in cgb-corpus-receipt.json support-ledger.json v02-performance-receipt.json v02-fuzz-receipt.json source-archive-receipt.json v02-consumer-receipt.json; do
      printf '{}\n' > "$evidence/$receipt"
    done
    printf 'archive stand-in\n' > "$temp/v02-source.tar.gz"
    head_sha=$(git -C "$ROOT" rev-parse HEAD)
    if v02_output=$(cd "$ROOT" && bash "$ROOT/.github/scripts/verify-release-gates.sh" --check-v02-evidence "$evidence" v0.2.0 "$head_sha" "$temp/v02-source.tar.gz" 2>&1); then
      fail 'v0.2 evidence gate accepted placeholder evidence'
    fi
    [[ "$v02_output" != *'v02-fuzz-receipt.json is absent or empty'* ]] || fail 'v0.2 evidence control reported a receipt that is present as missing'
    rm "$evidence/v02-fuzz-receipt.json"
    if v02_output=$(cd "$ROOT" && bash "$ROOT/.github/scripts/verify-release-gates.sh" --check-v02-evidence "$evidence" v0.2.0 "$head_sha" "$temp/v02-source.tar.gz" 2>&1); then
      fail 'v0.2 evidence gate accepted evidence without the fuzz owner receipt'
    fi
    [[ "$v02_output" == *'v02-fuzz-receipt.json is absent or empty'* ]] || fail "v0.2 evidence gate rejected the missing fuzz receipt for the wrong reason: $v02_output"
    printf 'rejected: v0.2 evidence gate detects a missing owner receipt\n'
    inventory_fixture "$temp/final" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" "" final
    check_final_receipt "$temp/final/api.json" "$temp/final/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    inventory_fixture "$temp/final-short" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" "" final-short
    expect_reject 'an incomplete final inventory' 'must contain exactly' \
      check_final_receipt "$temp/final-short/api.json" "$temp/final-short/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    for defect in sums-duplicate sums-malformed sums-pathlike sums-no-newline sums-short-digest sums-upper-digest sums-blank-line sums-crlf sums-extra-space; do
      inventory_fixture "$temp/final-$defect" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242 "" "$defect" final
    done
    expect_reject 'a SHA256SUMS name listed twice' 'more than once' \
      check_final_receipt "$temp/final-sums-duplicate/api.json" "$temp/final-sums-duplicate/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    expect_reject 'a malformed SHA256SUMS line' 'malformed or path-like line' \
      check_final_receipt "$temp/final-sums-malformed/api.json" "$temp/final-sums-malformed/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    expect_reject 'a path-like SHA256SUMS name' 'malformed or path-like line' \
      check_final_receipt "$temp/final-sums-pathlike/api.json" "$temp/final-sums-pathlike/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    expect_reject 'a SHA256SUMS without its final newline' 'must end with a newline' \
      check_final_receipt "$temp/final-sums-no-newline/api.json" "$temp/final-sums-no-newline/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    for defect in sums-short-digest sums-upper-digest sums-blank-line sums-crlf sums-extra-space; do
      expect_reject "a SHA256SUMS line that is $defect" 'malformed or path-like line' \
        check_final_receipt "$temp/final-$defect/api.json" "$temp/final-$defect/dir" v0.2.0 "$(printf 'c%.0s' {1..40})" 424242
    done
    printf 'PASS: final inventory binds every asset; rejected: incomplete final inventory, duplicate, malformed, path-like, wrongly sized, upper-case, blank, CRLF and unterminated SHA256SUMS\n'
    python3 -I "$ROOT/tests/scripts/verify-v02-delivery.py" --self-test
    python3 -I "$ROOT/.github/scripts/verify-published-release-assets.py" --self-test
    recovery_self_test "$temp/recovery"
    attached_self_test "$temp/attached"
    printf 'PASS: release configuration and exact-head required-check gate\n'
    ;;
  --check-pr)
    [[ $# -eq 3 ]] || fail 'usage: verify-release-gates.sh --check-pr PR_NUMBER EXPECTED_HEAD_SHA'
    command -v gh >/dev/null || fail 'GitHub CLI is required'
    gh auth status >/dev/null 2>&1 || fail 'GitHub CLI authentication is unavailable'
    repo=$(repo_identity)
    rules=$(gh api "repos/$repo/branches/main/protection")
    pr=$(gh api "repos/$repo/pulls/$2")
    [[ $(jq -r .base.ref <<<"$pr") == main && $(jq -r .state <<<"$pr") == open ]] || fail 'version PR is not open against main'
    [[ $(jq -r .head.sha <<<"$pr") == "$3" ]] || fail 'version PR head differs from the expected final revision'
    [[ $(jq -r .draft <<<"$pr") == false ]] || fail 'version PR remains a draft'
    [[ $(jq -r .mergeable_state <<<"$pr") == clean ]] || fail 'GitHub does not report current merge eligibility'
    checks=$(gh api "repos/$repo/commits/$3/check-runs?per_page=100")
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-required-checks.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT HUP INT TERM
    printf '%s\n' "$rules" > "$tmp/rules.json"
    printf '%s\n' "$checks" > "$tmp/checks.json"
    check_required_checks "$tmp/rules.json" "$tmp/checks.json" "$3"
    printf 'PASS: PR #%s exact head is eligible under current required checks\n' "$2"
    ;;
  --check-draft)
    [[ $# -eq 4 ]] || fail 'usage: verify-release-gates.sh --check-draft RELEASE_ID TAG SOURCE_SHA'
    command -v gh >/dev/null || fail 'GitHub CLI is required'
    repo=$(repo_identity)
    release=$(gh api "repos/$repo/releases/$2")
    [[ $(jq -r .draft <<<"$release") == true ]] || fail 'release is already published'
    [[ $(jq -r .tag_name <<<"$release") == "$3" ]] || fail 'draft release tag differs'
    [[ $(gh api "repos/$repo/commits/$3" --jq .sha) == "$4" ]] || fail 'release tag target differs from the frozen source SHA'
    assets=$(gh api "repos/$repo/releases/$2/assets?per_page=100")
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-release-assets.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT HUP INT TERM
    gh release download "$3" --repo "$repo" --dir "$tmp"
    printf '%s\n' "$assets" > "$tmp/api-assets.json"
    check_asset_inventory "$tmp/api-assets.json" "$tmp" "$3" "$4" "$2"
    src=$(mktemp -d "${TMPDIR:-/tmp}/gb-source-archive.XXXXXX")
    trap 'rm -rf "$tmp" "$src"' EXIT HUP INT TERM
    fetch_source_archive "$repo" "$3" "$src/source.tar.gz"
    check_v02_evidence "$tmp" "$3" "$4" "$src/source.tar.gz"
    printf 'PASS: draft bytes and IDs match the frozen tag/source; no publication performed\n'
    ;;
  --check-merged-source)
    [[ $# -eq 6 ]] || fail 'usage: verify-release-gates.sh --check-merged-source SOURCE_SHA TAG RELEASE_ID SOURCE_RECEIPT PROOF_VERIFIER'
    command -v gh >/dev/null || fail 'GitHub CLI is required'
    repo=$(repo_identity)
    source_sha=$2 tag=$3 release_id=$4 receipt=$5 proof_verifier=$6
    proof=$(jq -er '.prior_pr_proof | select(.pr_number > 0 and (.head_sha | test("^[0-9a-f]{40}$")))' "$receipt")
    pr_number=$(jq -r .pr_number <<<"$proof")
    pr_head=$(jq -r .head_sha <<<"$proof")
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-source-checks.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT HUP INT TERM
    gh api "repos/$repo/pulls/$pr_number" > "$tmp/pull-request.json"
    gh api "repos/$repo/commits/$pr_head/check-runs?per_page=100" > "$tmp/check-runs.json"
    python3 "$proof_verifier" --receipt "$receipt" --pull-request "$tmp/pull-request.json" \
      --check-runs "$tmp/check-runs.json" --tag "$tag" --source-sha "$source_sha" --release-id "$release_id"
    ;;
  --check-draft-final)
    [[ $# -eq 4 ]] || fail 'usage: verify-release-gates.sh --check-draft-final RELEASE_ID TAG SOURCE_SHA'
    command -v gh >/dev/null || fail 'GitHub CLI is required'
    repo=$(repo_identity)
    release=$(gh api "repos/$repo/releases/$2")
    [[ $(jq -r .draft <<<"$release") == true ]] || fail 'release is already published'
    [[ $(jq -r .tag_name <<<"$release") == "$3" ]] || fail 'draft release tag differs'
    [[ $(gh api "repos/$repo/commits/$3" --jq .sha) == "$4" ]] || fail 'release tag target differs from frozen source SHA'
    assets=$(gh api "repos/$repo/releases/$2/assets?per_page=100")
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/gb-release-final.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT HUP INT TERM
    gh release download "$3" --repo "$repo" --dir "$tmp"
    printf '%s\n' "$assets" > "$tmp/api-assets.json"
    check_asset_inventory "$tmp/api-assets.json" "$tmp" "$3" "$4" "$2"
    src=$(mktemp -d "${TMPDIR:-/tmp}/gb-source-archive.XXXXXX")
    trap 'rm -rf "$tmp" "$src"' EXIT HUP INT TERM
    fetch_source_archive "$repo" "$3" "$src/source.tar.gz"
    check_v02_evidence "$tmp" "$3" "$4" "$src/source.tar.gz"
    check_final_receipt "$tmp/api-assets.json" "$tmp" "$3" "$4" "$2"
    printf 'PASS: final draft receipt and all downloaded bytes qualify; no publication performed\n'
    ;;
  --check-v02-evidence)
    [[ $# -eq 5 || $# -eq 6 ]] || fail 'usage: verify-release-gates.sh --check-v02-evidence EVIDENCE_DIR TAG SOURCE_SHA SOURCE_ARCHIVE [--rehearsal]'
    check_v02_evidence "$2" "$3" "$4" "$5" "${6:-}"
    ;;
  --check-recovery)
    [[ $# -eq 8 ]] || fail 'usage: verify-release-gates.sh --check-recovery RELEASE_ID TAG SOURCE_SHA EXPECTED_INVENTORY_JSON RUN_ID RUN_ATTEMPT full|subset'
    command -v gh >/dev/null || fail 'GitHub CLI is required'
    command -v jq >/dev/null || fail 'jq is required'
    recovery_decision "$2" "$3" "$4" "$5" "$6" "$7" "$8"
    ;;
  --check-runner-evidence)
    [[ $# -eq 6 ]] || fail 'usage: verify-release-gates.sh --check-runner-evidence CANDIDATE_RECEIPT BUILD_RECEIPT TAG SOURCE_SHA SMOKE_RUNNER'
    check_runner_evidence "$2" "$3" "$4" "$5" "$6"
    printf 'PASS: build and download-smoke runner evidence is independently bound\n'
    ;;
  --check-attached-evidence)
    [[ $# -eq 5 ]] || fail 'usage: verify-release-gates.sh --check-attached-evidence TAG SOURCE_SHA LIVE_ASSETS_JSON ATTACHED_ROOT'
    check_attached_evidence "$2" "$3" "$4" "$5"
    ;;
  --check-digest-sidecar)
    [[ $# -eq 3 ]] || fail 'usage: verify-release-gates.sh --check-digest-sidecar SIDECAR ARCHIVE'
    check_digest_sidecar "$2" "$3"
    printf 'PASS: downloaded archive matches its one-line digest sidecar\n'
    ;;
  *) fail 'usage: verify-release-gates.sh --self-test | --check-pr PR_NUMBER EXPECTED_HEAD_SHA | --check-merged-source SOURCE_SHA TAG RELEASE_ID SOURCE_RECEIPT PROOF_VERIFIER | --check-draft RELEASE_ID TAG SOURCE_SHA | --check-draft-final RELEASE_ID TAG SOURCE_SHA | --check-v02-evidence EVIDENCE_DIR TAG SOURCE_SHA SOURCE_ARCHIVE | --check-recovery RELEASE_ID TAG SOURCE_SHA EXPECTED_INVENTORY_JSON RUN_ID RUN_ATTEMPT full|subset | --check-runner-evidence CANDIDATE_RECEIPT BUILD_RECEIPT TAG SOURCE_SHA SMOKE_RUNNER | --check-attached-evidence TAG SOURCE_SHA LIVE_ASSETS_JSON ATTACHED_ROOT | --check-digest-sidecar SIDECAR ARCHIVE' ;;
esac
