#!/usr/bin/env python3
"""Run the private compatibility sweep and guard its inputs, outputs and ratchet (COMP-01/03/05).

The sweep reads a fixed private corpus, measures one cart per process, classifies each measurement
on the nine-rung ladder and writes an aggregate-only public report plus a private per-cart ledger.
Neither the corpus path nor the salt is ever printed, and the public report never carries a cart
filename, title, path, unsalted digest or per-cart row.

Three contracts live here:

* Config and registry: a minimal `KEY=VALUE` parser (no `source`, no expansion), a salted corpus
  registry under the ignored state directory, and a fail-closed comparison that refuses an added,
  removed or changed cart or a salt change unless `--new-baseline` is passed.
* Bounded sweep: `require_private_output` runs before any write, one child process per cart with a
  hard timeout and a temporary save directory, an aggregate report validated by
  `verify-compat-report`'s pure checker and moved into place atomically, and the private ledger
  written only on a complete run.
* Ratchet: `compare_ledgers` reads a previous and a current private ledger and fails with a named
  outcome on a salt change, a corpus date or digest change, a removed or added cart, a lost rung or
  a malformed ledger. The checker is committed; the ledger is not.

Usage:
  compat_sweep.py --core CORE --out OUT [--new-baseline]
  compat_sweep.py --ratchet PREVIOUS --current CURRENT
  compat_sweep.py --self-test [--config] [--sweep] [--ratchet] [--privacy] [--pipeline]
"""
import argparse, concurrent.futures, copy, datetime, hashlib, importlib.util, json, os, pathlib
import re, subprocess, sys, tempfile

REGISTRY_SCHEMA = "gabbaboy-compat-corpus-v1"
REGISTRY_NAME = "corpus-v1.json"
LEDGER_SCHEMA = "gabbaboy-compat-ledger-v1"
REPORT_SCHEMA = "gabbaboy-compat-report-v1"
SALT_RE = re.compile(r"[0-9a-fA-F]{64}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
MAX_CART_BYTES = 8 * 1024 * 1024
GB_OR_GBC = (0x80, 0xC0)


class PrivacyError(Exception):
    pass


class ConfigError(Exception):
    pass


class CorpusChanged(Exception):
    pass


class SweepError(Exception):
    pass


class RatchetError(Exception):
    pass


def _is_relative_to(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _work_tree(repo):
    """Return the resolved Git work tree for `repo`, or None when Git does not name one."""
    result = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return None
    top = result.stdout.strip()
    return pathlib.Path(top).resolve() if top else None


def require_private_output(path, repo):
    """Resolve an output path and refuse it when it is inside the work tree but not ignored."""
    resolved = pathlib.Path(path).resolve()
    repo = pathlib.Path(repo).resolve()
    work_tree = _work_tree(repo)
    if work_tree is None:
        # No Git means no ignore rules to prove the path private; refuse only inside the tree.
        if _is_relative_to(resolved, repo):
            raise PrivacyError("output path is inside a tree without Git ignore rules")
        return resolved
    if not _is_relative_to(resolved, work_tree):
        return resolved
    ignored = subprocess.run(["git", "-C", str(work_tree), "check-ignore", "-q", str(resolved)],
                             capture_output=True, check=False)
    if ignored.returncode != 0:
        raise PrivacyError("output path is inside the tracked tree and is not ignored")
    return resolved


def require_private_input(path, corpus_dir):
    """Resolve a corpus file and refuse a symlink, an escape or a non-regular file."""
    source = pathlib.Path(path)
    if source.is_symlink():
        raise PrivacyError("input path is a symlink")
    resolved = source.resolve()
    corpus = pathlib.Path(corpus_dir)
    if corpus.is_symlink():
        raise PrivacyError("corpus directory is a symlink")
    corpus_resolved = corpus.resolve()
    if not _is_relative_to(resolved, corpus_resolved):
        raise PrivacyError("input path is outside the corpus")
    if resolved == corpus_resolved or not resolved.is_file():
        raise PrivacyError("input path is not a regular file")
    return resolved


def parse_env_local(path):
    """Parse a minimal `KEY=VALUE` file without evaluation.

    Blank lines and lines whose first non-space character is `#` are skipped. Each remaining line
    splits on the first `=`; one matching pair of single or double quotes is stripped. No variable
    is expanded and no text is evaluated. A line without `=` is ignored, so a required variable it
    meant to set fails closed as unset.
    """
    text = pathlib.Path(path).read_text(encoding="utf-8")
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def load_config(repo):
    """Read the ignored `.env.local` and fail closed, naming a variable but never its value."""
    repo = pathlib.Path(repo).resolve()
    env_path = repo / ".env.local"
    if not env_path.is_file():
        raise ConfigError("GBB_PRIVATE_CORPUS_DIR is unset: .env.local is missing")
    values = parse_env_local(env_path)

    corpus_value = values.get("GBB_PRIVATE_CORPUS_DIR", "").strip()
    if not corpus_value:
        raise ConfigError("GBB_PRIVATE_CORPUS_DIR is unset or empty")
    salt_value = values.get("GBB_PRIVATE_CORPUS_SALT", "").strip()
    if not salt_value:
        raise ConfigError("GBB_PRIVATE_CORPUS_SALT is unset or empty")
    if not SALT_RE.fullmatch(salt_value):
        raise ConfigError("GBB_PRIVATE_CORPUS_SALT must be 64 hex characters")
    salt = bytes.fromhex(salt_value)

    corpus_path = pathlib.Path(corpus_value)
    if not corpus_path.is_absolute():
        corpus_path = repo / corpus_path
    if corpus_path.is_symlink():
        raise ConfigError("GBB_PRIVATE_CORPUS_DIR is a symlink")
    corpus_dir = corpus_path.resolve()
    if not corpus_dir.is_dir():
        raise ConfigError("GBB_PRIVATE_CORPUS_DIR is not an existing directory")

    state_value = values.get("GBB_PRIVATE_STATE_DIR", "").strip()
    if state_value:
        state_dir = pathlib.Path(state_value)
        if not state_dir.is_absolute():
            state_dir = repo / state_dir
    else:
        state_dir = repo / "private" / "corpus"
    state_dir = state_dir.resolve()

    return {
        "repo": repo,
        "corpus_dir": corpus_dir,
        "salt": salt,
        "salt_id": hashlib.sha256(salt).hexdigest()[:16],
        "state_dir": state_dir,
    }


def salt_id_of(salt):
    return hashlib.sha256(salt).hexdigest()[:16]


def salted_id(salt, rom):
    return hashlib.sha256(salt + b"\x00" + rom).hexdigest()[:16]


def _header_facts(rom):
    if len(rom) < 0x150:
        return {"mapper_type": None, "rom_size_code": None, "ram_size_code": None,
                "cgb_flag": None}
    return {"mapper_type": rom[0x147], "rom_size_code": rom[0x148],
            "ram_size_code": rom[0x149], "cgb_flag": rom[0x143]}


def cart_record(path, corpus_dir, salt):
    """Resolve one cart, refuse a symlink, an escape, a non-file or an oversized ROM."""
    source = pathlib.Path(path)
    if source.is_symlink():
        raise PrivacyError("cart is a symlink")
    resolved = source.resolve()
    corpus_resolved = pathlib.Path(corpus_dir).resolve()
    if not _is_relative_to(resolved, corpus_resolved):
        raise PrivacyError("cart is outside the corpus")
    if resolved == corpus_resolved or not resolved.is_file():
        raise PrivacyError("cart is not a regular file")
    size = resolved.stat().st_size
    if size > MAX_CART_BYTES:
        raise SweepError("cart exceeds the maximum ROM size")
    data = resolved.read_bytes()
    record = {
        "path": resolved,
        "file": source.name,
        "size_bytes": size,
        "id": salted_id(salt, data),
        "salt_id": salt_id_of(salt),
    }
    record.update(_header_facts(data))
    return record


def enumerate_corpus(corpus_dir, salt):
    """Return the regular `.gb`/`.gbc` carts sorted by name, with salted ids and header facts."""
    corpus = pathlib.Path(corpus_dir)
    if corpus.is_symlink():
        raise PrivacyError("corpus directory is a symlink")
    corpus_resolved = corpus.resolve()
    if not corpus_resolved.is_dir():
        raise SweepError("corpus is not a directory")
    carts = []
    for entry in sorted(corpus_resolved.iterdir(), key=lambda item: item.name):
        if entry.suffix.lower() not in (".gb", ".gbc"):
            continue
        carts.append(cart_record(entry, corpus_resolved, salt))
    return carts


def corpus_digest(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode("ascii")).hexdigest()


def build_registry(carts, salt_id):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema": REGISTRY_SCHEMA,
        "created_utc": now,
        "salt_id": salt_id,
        "carts": [
            {"id": cart["id"], "file": cart["file"], "size_bytes": cart["size_bytes"],
             "mapper_type": cart["mapper_type"], "rom_size_code": cart["rom_size_code"],
             "ram_size_code": cart["ram_size_code"], "cgb_flag": cart["cgb_flag"]}
            for cart in carts
        ],
    }


def load_registry(state_dir):
    path = pathlib.Path(state_dir) / REGISTRY_NAME
    if not path.exists():
        return None
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CorpusChanged("registry is unreadable; start a new baseline with --new-baseline: %s"
                            % error)
    if not isinstance(registry, dict) or registry.get("schema") != REGISTRY_SCHEMA:
        raise CorpusChanged("registry is malformed; start a new baseline with --new-baseline")
    return registry


def write_registry(state_dir, registry):
    state_dir = pathlib.Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / REGISTRY_NAME
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def compare_registry(previous, carts, salt_id):
    """Fail closed on an added, removed or changed cart or a salt change (T-37-15)."""
    if previous is None:
        return
    if previous.get("salt_id") != salt_id:
        raise CorpusChanged("corpus salt changed; start a new baseline with --new-baseline")
    prior = {cart["id"]: cart for cart in previous.get("carts", [])}
    current = {cart["id"]: cart for cart in carts}
    kinds = []
    if set(current) - set(prior):
        kinds.append("added")
    if set(prior) - set(current):
        kinds.append("removed")
    if any(prior[id].get("size_bytes") != current[id].get("size_bytes")
           for id in set(prior) & set(current)):
        kinds.append("changed")
    if kinds:
        raise CorpusChanged("corpus %s; start a new baseline with --new-baseline"
                            % "/".join(kinds))


def _load_sibling(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, pathlib.Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(repo, arguments):
    result = subprocess.run(["git", "-C", str(repo)] + arguments,
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SweepError("git %s failed" % arguments[0])
    return result.stdout


def _adapter_name(core):
    return "test" if "test" in pathlib.Path(core).name.lower() else "release"


def _normalize_measurement(result):
    """A crash, a timeout or a child without a boolean load_ok is a bounded no-rung record, never a
    loss. A crash stays distinct so it cannot be folded into the timeout count."""
    if not isinstance(result, dict):
        return {"status": "timeout"}
    if result.get("status") in ("timeout", "crash"):
        return result
    if not isinstance(result.get("load_ok"), bool):
        return {"status": "timeout"}
    return result


def _histogram_key(reason):
    """Drop the frame/PC detail; keep the refusal cause, fatal name, lockup opcode and slow ratio."""
    return reason.split("@", 1)[0]


def run_sweep(config, out, core, runner=None, max_workers=None, frames=600,
              sustained_frames=10751, timeout=300, repo=None, new_baseline=False):
    """Measure the fixed corpus, then write the aggregate report and the private ledger."""
    repo = pathlib.Path(repo) if repo is not None else pathlib.Path(__file__).resolve().parents[2]
    out = pathlib.Path(out)
    require_private_output(out, repo)
    # The registry carries each cart's private filename and the ledger carries salted per-cart rows,
    # so the private state directory gets the same guard as the public report before any write. A
    # misconfigured GBB_PRIVATE_STATE_DIR must not put either one inside the tracked tree.
    require_private_output(config["state_dir"] / REGISTRY_NAME, repo)
    require_private_output(config["state_dir"] / "ledger-probe.json", repo)

    carts = enumerate_corpus(config["corpus_dir"], config["salt"])
    if not carts:
        raise SweepError("empty corpus")
    if len({cart["id"] for cart in carts}) != len(carts):
        raise SweepError("duplicate cart identity in the corpus")
    salt_id = config["salt_id"]
    registry = load_registry(config["state_dir"])
    if registry is None or new_baseline:
        registry = build_registry(carts, salt_id)
        write_registry(config["state_dir"], registry)
    else:
        compare_registry(registry, carts, salt_id)
    date = registry["created_utc"][:10]
    digest = corpus_digest([cart["id"] for cart in carts])

    if runner is None:
        runner = _load_sibling("libretro_startup_lane", "libretro-startup-lane.py").run_child
    ladder = _load_sibling("compat_ladder", "compat_ladder.py")

    results = {}
    normalized = {}
    crashes = 0

    def measure(cart):
        with tempfile.TemporaryDirectory() as work:
            return runner(core, cart["path"], work, frames, timeout, sustained_frames)

    total = len(carts)
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(max_workers or 4, os.cpu_count() or 1)) as pool:
        futures = {pool.submit(measure, cart): cart for cart in carts}
        for future in concurrent.futures.as_completed(futures):
            cart = futures[future]
            measurement = _normalize_measurement(future.result())
            completed += 1
            print("sweep cart %d/%d" % (completed, total))
            if measurement.get("status") == "crash":
                crashes += 1
                continue
            normalized[cart["id"]] = measurement
            results[cart["id"]] = ladder.check_result(ladder.classify(measurement))

    if crashes:
        # A crashed child is not a timeout: fail closed rather than report a "successful"
        # all-timeout sweep. Only the count is named, never a private filename.
        raise SweepError("child crashed for %d cart(s); a crash is not a timeout" % crashes)

    ladder_results = [results[cart["id"]] for cart in carts]
    counts = ladder.aggregate(ladder_results)
    histogram = {}
    for cart in carts:
        result = results[cart["id"]]
        if result.get("timeout"):
            continue
        fault = result.get("first_fault")
        if fault:
            key = _histogram_key(fault["reason"])
            histogram[key] = histogram.get(key, 0) + 1
    ranked = sorted(histogram.items(), key=lambda item: (-item[1], item[0]))
    dominant_class = ranked[0][0] if ranked else None
    gate_count = ranked[0][1] if ranked else 0
    second = ranked[1][0] if len(ranked) > 1 else None

    gbc_count = sum(1 for cart in carts if cart.get("cgb_flag") in GB_OR_GBC)
    gb_count = len(carts) - gbc_count
    core_sha256 = hashlib.sha256(pathlib.Path(core).read_bytes()).hexdigest()
    report = {
        "schema": REPORT_SCHEMA,
        "corpus": {"date": date, "digest": digest, "cart_count": len(carts),
                   "salt_id": salt_id, "gb_count": gb_count, "gbc_count": gbc_count},
        "build": {"revision": _git(repo, ["rev-parse", "HEAD"]).strip(),
                  "core_sha256": core_sha256, "adapter": _adapter_name(core),
                  "dirty": bool(_git(repo, ["status", "--porcelain"]).strip())},
        "ladder": {"rungs": list(ladder.RUNGS)},
        "measurements": {"frame_window": frames, "sample_every": 15,
                         "sustained_frames": sustained_frames},
        "counts": {
            "highest_rung": {str(index): counts["highest_rung_counts"][index]
                             for index in range(8)},
            "passed_rung": {str(index): counts["passed_rung_counts"][index]
                            for index in range(8)},
            "timeout": counts["timeout"],
            "reference_unavailable": counts["reference_unavailable"],
            "playable_pending": counts["playable_pending"],
        },
        "first_fault_histogram": histogram,
        "phase38_gate": {"dominant_class": dominant_class, "count": gate_count,
                         "second": second},
    }

    errors = _load_sibling("verify_compat_report", "verify-compat-report.py").check_report(report)
    if errors:
        raise SweepError("report rejected: %s" % ", ".join(errors))

    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(out.name + ".tmp")
    try:
        temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
        os.replace(temporary, out)
    finally:
        if temporary.exists():
            temporary.unlink()

    ledger = {
        "schema": LEDGER_SCHEMA,
        "salt_id": salt_id,
        "corpus": {"date": date, "digest": digest},
        "carts": {cart["id"]: results[cart["id"]]["rungs_bitmap"] for cart in carts},
    }
    write_ledger(config["state_dir"], ledger, date,
                 measurements=ledger_measurements(normalized))
    print("compat-sweep pass carts=%d timeout=%d" % (len(carts), counts["timeout"]))
    return report


MEASUREMENT_FIELDS = ("peak_l", "peak_r", "changes", "coverage", "input_response",
                      "latency_frames", "wall_ratio", "distinct_values", "distinct_digests")


def ledger_measurements(measurements):
    """Per-cart evidence keyed by salted id, taken from the already-normalized measurement.

    The map is evidence only: `compare_ledgers` never reads it, so it can never change a verdict.
    A timeout record carries no measurement, so every field stays None rather than a fabricated
    zero. The keys are salted ids; no filename, title, path or unsalted digest enters the map.
    """
    evidence = {}
    for cart_id, measurement in measurements.items():
        audio = measurement.get("audio") if isinstance(measurement.get("audio"), dict) else {}
        evidence[cart_id] = {
            "peak_l": audio.get("peak_l"),
            "peak_r": audio.get("peak_r"),
            "changes": audio.get("changes"),
            "coverage": audio.get("coverage"),
            "input_response": measurement.get("input_response"),
            "latency_frames": measurement.get("latency_frames"),
            "wall_ratio": measurement.get("wall_ratio"),
            "distinct_values": measurement.get("distinct_values"),
            "distinct_digests": measurement.get("distinct_digests"),
        }
    return evidence


def write_ledger(state_dir, ledger, date, measurements=None):
    """Write a run's private ledger without overwriting an earlier run's ledger.

    The corpus date names the baseline, but a second sweep on the same date must not destroy the
    first sweep's per-cart evidence (the ratchet's previous ledger). A free `-N` suffix is chosen
    so the prior file is byte-identical after the run. The optional `measurements` map is written
    beside the bitmap as per-cart evidence; an older ledger without it still validates and
    ratchets exactly as before.
    """
    state_dir = pathlib.Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    ledger = dict(ledger)
    if measurements is not None:
        ledger["measurements"] = measurements
    base = "ledger-%s" % date
    path = state_dir / (base + ".json")
    suffix = 2
    while path.exists():
        path = state_dir / ("%s-%d.json" % (base, suffix))
        suffix += 1
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def _highest(bitmap):
    return int(bitmap).bit_length() - 1


def _validate_ledger(ledger, label):
    if not isinstance(ledger, dict) or ledger.get("schema") != LEDGER_SCHEMA:
        raise RatchetError("malformed-ledger:%s-schema" % label)
    if not isinstance(ledger.get("salt_id"), str):
        raise RatchetError("malformed-ledger:%s-salt" % label)
    corpus = ledger.get("corpus")
    if (not isinstance(corpus, dict) or not isinstance(corpus.get("date"), str)
            or not isinstance(corpus.get("digest"), str)):
        raise RatchetError("malformed-ledger:%s-corpus" % label)
    carts = ledger.get("carts")
    if not isinstance(carts, dict) or any(
            not isinstance(key, str) or not isinstance(value, int) or isinstance(value, bool)
            or value < 0 for key, value in carts.items()):
        raise RatchetError("malformed-ledger:%s-carts" % label)
    # The measurements map is optional evidence. An older ledger without it is valid; when present
    # it must be a mapping of salted ids to mappings. It is never consulted by the verdict.
    measurements = ledger.get("measurements")
    if measurements is not None:
        if not isinstance(measurements, dict) or any(
                not isinstance(key, str) or not isinstance(value, dict)
                for key, value in measurements.items()):
            raise RatchetError("malformed-ledger:%s-measurements" % label)
    return ledger


def compare_ledgers(previous, current):
    """Fail with a named outcome when the corpus or a cart's highest rung regresses."""
    previous = _validate_ledger(previous, "previous")
    current = _validate_ledger(current, "current")
    if previous["salt_id"] != current["salt_id"]:
        raise RatchetError("salt-change")
    if previous["corpus"]["date"] != current["corpus"]["date"]:
        raise RatchetError("corpus-date-change")
    if previous["corpus"]["digest"] != current["corpus"]["digest"]:
        raise RatchetError("corpus-digest-change")
    prior, now = previous["carts"], current["carts"]
    for cart in sorted(set(prior) - set(now)):
        raise RatchetError("cart-removed:%s" % cart)
    for cart in sorted(set(now) - set(prior)):
        raise RatchetError("cart-added:%s" % cart)
    for cart in sorted(set(prior) & set(now)):
        before, after = _highest(prior[cart]), _highest(now[cart])
        if after < before:
            raise RatchetError("lost-rung:%s:%d-to-%d" % (cart, before, after))
    return None


# --------------------------------------------------------------------------------------------
# Self-tests. Each group returns its control count and raises AssertionError on a failed control.
# --------------------------------------------------------------------------------------------

def self_test_privacy():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def refuses(call, label):
        nonlocal controls
        try:
            call()
        except PrivacyError:
            controls += 1
        else:
            raise AssertionError("%s was allowed" % label)

    def allows(call, label):
        nonlocal controls
        try:
            call()
        except PrivacyError as error:
            raise AssertionError("%s was refused: %s" % (label, error))
        controls += 1

    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        repo = root / "repo"
        repo.mkdir()
        (repo / ".gitignore").write_text("private/\n")
        (repo / "tracked.txt").write_text("tracked\n")
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
        (repo / "private").mkdir()
        corpus = root / "corpus"
        corpus.mkdir()
        cart = corpus / "cart.gb"
        cart.write_bytes(b"authored")
        outside = root / "outside.json"

        # 1. A tracked output path is refused.
        refuses(lambda: require_private_output(repo / "tracked.txt", repo),
                "a tracked output path")
        # 2. An ignored output path is allowed.
        ignored = repo / "private" / "out.json"
        require(require_private_output(ignored, repo) == ignored.resolve(),
                "an ignored output path did not resolve")
        # 3. An outside output path is allowed.
        require(require_private_output(outside, repo) == outside.resolve(),
                "an outside output path did not resolve")
        # 4. A symlink into the tracked tree is refused.
        link = repo / "link.json"
        try:
            link.symlink_to(repo / "tracked.txt")
        except OSError:
            link = None
        if link is not None:
            refuses(lambda: require_private_output(link, repo),
                    "a symlink into the tracked tree")
        else:
            print("compat-sweep symlink-unavailable: using the escaping path as the control")
            refuses(lambda: require_private_output(repo / "private" / ".." / "tracked.txt",
                                                   repo), "a symlink substitute")
        # 5. A `..` path that resolves into the tracked tree is refused.
        refuses(lambda: require_private_output(repo / "private" / ".." / "tracked.txt", repo),
                "a .. escape into the tracked tree")

        # Input controls: a regular corpus file is allowed; an escape, a symlink and a directory
        # are refused.
        allows(lambda: require_private_input(cart, corpus), "a regular corpus file")
        refuses(lambda: require_private_input(outside, corpus), "an input outside the corpus")
        refuses(lambda: require_private_input(corpus / ".." / "outside.json", corpus),
                "a .. input escape")
        refuses(lambda: require_private_input(corpus, corpus), "a corpus directory input")
        link_in = corpus / "link.gb"
        try:
            link_in.symlink_to(cart)
        except OSError:
            link_in = None
        if link_in is not None:
            refuses(lambda: require_private_input(link_in, corpus), "a symlinked input")
        else:
            print("compat-sweep symlink-unavailable: using the escaping input as the control")
            refuses(lambda: require_private_input(corpus / ".." / "outside.json", corpus),
                    "a symlinked input substitute")
    return controls


def self_test_config():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(call, label):
        nonlocal controls
        try:
            call()
        except (ConfigError, CorpusChanged, PrivacyError, SweepError):
            controls += 1
        else:
            raise AssertionError("%s was accepted" % label)

    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        repo = root / "repo"
        repo.mkdir()
        corpus = root / "corpus"
        corpus.mkdir()
        salt = "a" * 64
        env = repo / ".env.local"

        # A missing `.env.local` fails closed naming the variable.
        rejects(lambda: load_config(repo), "a missing .env.local")

        env.write_text("GBB_PRIVATE_CORPUS_DIR=%s\nGBB_PRIVATE_CORPUS_SALT=%s\n"
                       % (corpus, salt))
        config = load_config(repo)
        require(config["salt"] == bytes.fromhex(salt), "the salt did not parse")
        require(config["salt_id"] == hashlib.sha256(bytes.fromhex(salt)).hexdigest()[:16],
                "the salt id did not match")
        require(config["corpus_dir"] == corpus.resolve(), "the corpus path did not resolve")
        require(config["state_dir"] == (repo / "private" / "corpus").resolve(),
                "the default state dir is wrong")

        # Matching quotes are stripped; both quote styles are accepted.
        env.write_text("GBB_PRIVATE_CORPUS_DIR=\"%s\"\nGBB_PRIVATE_CORPUS_SALT='%s'\n"
                       % (corpus, "b" * 64))
        config = load_config(repo)
        require(config["salt"] == bytes.fromhex("b" * 64), "quoted values did not parse")

        # No expansion: `$HOME` stays literal and is not a directory.
        env.write_text("GBB_PRIVATE_CORPUS_DIR=$HOME\nGBB_PRIVATE_CORPUS_SALT=%s\n" % salt)
        rejects(lambda: load_config(repo), "an unexpanded variable path")

        # An unset or empty required variable fails closed.
        env.write_text("GBB_PRIVATE_CORPUS_SALT=%s\n" % salt)
        rejects(lambda: load_config(repo), "an unset corpus variable")
        env.write_text("GBB_PRIVATE_CORPUS_DIR=\nGBB_PRIVATE_CORPUS_SALT=%s\n" % salt)
        rejects(lambda: load_config(repo), "an empty corpus variable")

        # A 63-character salt is rejected.
        env.write_text("GBB_PRIVATE_CORPUS_DIR=%s\nGBB_PRIVATE_CORPUS_SALT=%s\n"
                       % (corpus, "c" * 63))
        rejects(lambda: load_config(repo), "a 63-character salt")

        # A corpus path that is not a directory is rejected.
        not_dir = root / "not-a-dir"
        not_dir.write_text("x")
        env.write_text("GBB_PRIVATE_CORPUS_DIR=%s\nGBB_PRIVATE_CORPUS_SALT=%s\n"
                       % (not_dir, salt))
        rejects(lambda: load_config(repo), "a non-directory corpus")

        # An optional state dir overrides the default.
        state = root / "state"
        env.write_text("GBB_PRIVATE_CORPUS_DIR=%s\nGBB_PRIVATE_CORPUS_SALT=%s\n"
                       "GBB_PRIVATE_STATE_DIR=%s\n" % (corpus, salt, state))
        config = load_config(repo)
        require(config["state_dir"] == state.resolve(), "the optional state dir did not resolve")

        # Enumeration: sorted, salted, header facts, and a symlink or an escape is refused.
        (corpus / "b.gbc").write_bytes(bytes(0x150))
        cart_bytes = bytearray(0x150)
        cart_bytes[0x143], cart_bytes[0x147], cart_bytes[0x148], cart_bytes[0x149] = (
            0x80, 0x1B, 0x05, 0x03)
        (corpus / "a.gb").write_bytes(bytes(cart_bytes))
        (corpus / "notes.txt").write_text("ignored")
        records = enumerate_corpus(corpus, bytes.fromhex(salt))
        require([record["file"] for record in records] == ["a.gb", "b.gbc"],
                "enumeration is not sorted or included a non-cart")
        require(all(re.fullmatch(r"[0-9a-f]{16}", record["id"]) for record in records),
                "a salted id is not 16 hex")
        require(records[0]["mapper_type"] == 0x1B and records[0]["cgb_flag"] == 0x80,
                "header facts did not parse")
        link = corpus / "link.gb"
        try:
            link.symlink_to(corpus / "a.gb")
        except OSError:
            link = None
        if link is not None:
            rejects(lambda: enumerate_corpus(corpus, bytes.fromhex(salt)), "a symlink cart")
            link.unlink()
        outside = root / "outside.gb"
        outside.write_bytes(b"x")
        rejects(lambda: cart_record(outside, corpus, bytes.fromhex(salt)),
                "a cart outside the corpus")

        # The registry round-trips and fails closed on an added, removed or changed cart or a
        # salt change.
        records = enumerate_corpus(corpus, bytes.fromhex(salt))
        salt_id = salt_id_of(bytes.fromhex(salt))
        registry = build_registry(records, salt_id)
        write_registry(config["state_dir"], registry)
        loaded = load_registry(config["state_dir"])
        require(loaded["schema"] == REGISTRY_SCHEMA and loaded["salt_id"] == salt_id
                and len(loaded["carts"]) == 2, "the registry did not round-trip")
        require(loaded["carts"][0]["file"] == "a.gb", "the registry lost the private filename")
        compare_registry(loaded, records, salt_id)
        controls += 1  # a clean comparison passes

        rejects(lambda: compare_registry(loaded, records + [dict(records[0], id="f" * 16)],
                                         salt_id), "an added cart")
        rejects(lambda: compare_registry(loaded, records[:1], salt_id), "a removed cart")
        changed = copy.deepcopy(records)
        changed[0]["size_bytes"] += 1
        rejects(lambda: compare_registry(loaded, changed, salt_id), "a changed cart")
        rejects(lambda: compare_registry(loaded, records, "0" * 16), "a salt change")
    return controls


def _fake_measurement():
    return {
        "status": "pass",
        "load_ok": True,
        "refusal_cause": None,
        "mode": "dmg",
        "frames_run": 600,
        "distinct_values": 4,
        "distinct_digests": 4,
        "samples": [{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                    {"frame": 45, "digest": "c"}, {"frame": 60, "digest": "d"}],
        "audio": {"peak_l": 4096, "peak_r": 4096, "changes": 9000, "coverage": 0.9},
        "input_response": {"start": 12},
        "latency_frames": 12,
        "wall_ratio": 0.5,
        "stop_reason": None,
        "lockup": None,
    }


def self_test_sweep():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def raises(call, exception, label):
        nonlocal controls
        try:
            call()
        except exception:
            controls += 1
        else:
            raise AssertionError("%s was allowed" % label)

    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        repo = root / "repo"
        repo.mkdir()
        (repo / ".gitignore").write_text("private/\n")
        (repo / "tracked.json").write_text("tracked\n")
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.com",
                        "-c", "user.name=Test", "commit", "-qm", "init"], check=True,
                       capture_output=True)
        core = root / "gabbaboy_libretro_test.dylib"
        core.write_bytes(b"core")
        salt = bytes(range(32))

        corpus = root / "corpus"
        corpus.mkdir()
        (corpus / "a.gb").write_bytes(bytes(0x150))
        distinct = bytearray(0x150)
        distinct[0x150 - 1] = 0xFF
        (corpus / "b.gb").write_bytes(bytes(distinct))

        def runner(core_path, rom_path, work, frames, timeout, sustained_frames):
            if pathlib.Path(rom_path).name == "b.gb":
                return {"status": "timeout"}
            return _fake_measurement()

        def config_for(state):
            return {"corpus_dir": corpus, "salt": salt, "salt_id": salt_id_of(salt),
                    "state_dir": state}

        # 1. A tracked output path is refused before any write.
        raises(lambda: run_sweep(config_for(root / "state-tracked"), repo / "tracked.json",
                                 core, runner, repo=repo), PrivacyError, "a tracked out path")
        require((repo / "tracked.json").read_text() == "tracked\n",
                "a tracked out path was written")

        # 1b. A tracked state directory is refused before the registry or ledger is written, so a
        # private cart filename cannot land in the tracked tree.
        tracked_state = repo / "state-tracked"
        tracked_state.mkdir()
        raises(lambda: run_sweep(config_for(tracked_state), root / "state-tracked-out.json",
                                 core, runner, repo=repo), PrivacyError, "a tracked state dir")
        require(not (tracked_state / REGISTRY_NAME).exists(),
                "a tracked state dir received a registry")
        require(not any(tracked_state.glob("ledger-*.json")),
                "a tracked state dir received a ledger")

        # 2. An ignored output path is accepted.
        ignored_out = repo / "private" / "out.json"
        run_sweep(config_for(root / "state-ignored"), ignored_out, core, runner, repo=repo)
        require(ignored_out.exists(), "an ignored out path was not written")

        # 3. An output path outside the repo is accepted.
        outside_out = root / "outside" / "report.json"
        run_sweep(config_for(root / "state-outside"), outside_out, core, runner, repo=repo)
        require(outside_out.exists(), "an outside out path was not written")

        # 4. Two deterministic runs produce identical bitmaps and counts.
        first = run_sweep(config_for(root / "state-a"), root / "report-a.json", core, runner,
                          repo=repo)
        second = run_sweep(config_for(root / "state-b"), root / "report-b.json", core, runner,
                           repo=repo)
        require(first["counts"] == second["counts"], "two runs disagreed on the counts")
        ledger_a = json.loads((root / "state-a" / ("ledger-%s.json" % first["corpus"]["date"]))
                              .read_text())
        ledger_b = json.loads((root / "state-b" / ("ledger-%s.json" % second["corpus"]["date"]))
                              .read_text())
        require(ledger_a["carts"] == ledger_b["carts"], "two runs disagreed on the bitmaps")

        # A second run in the same state dir leaves the prior ledger byte-identical and writes a
        # distinct ledger, so a same-date re-sweep cannot destroy the ratchet's baseline.
        first_ledger = root / "state-a" / ("ledger-%s.json" % first["corpus"]["date"])
        first_bytes = first_ledger.read_bytes()
        run_sweep(config_for(root / "state-a"), root / "report-a2.json", core, runner, repo=repo)
        require(first_ledger.read_bytes() == first_bytes,
                "a second run overwrote the prior ledger")
        require(any((root / "state-a").glob("ledger-*-2.json")),
                "a second run did not write a distinct ledger")

        # 5. A runner that raises leaves no report and no new ledger.
        def broken(core_path, rom_path, work, frames, timeout, sustained_frames):
            raise RuntimeError("planted failure")

        failed_state = root / "state-failed"
        failed_out = root / "failed.json"
        raises(lambda: run_sweep(config_for(failed_state), failed_out, core, broken, repo=repo),
               RuntimeError, "a raising runner")
        require(not failed_out.exists(), "a raising runner left a report")
        require(not any(failed_state.glob("ledger-*.json")), "a raising runner left a ledger")

        # 5b. A crashed child fails the sweep with a named error and leaves no report or ledger; it
        # is not silently counted as a timeout.
        def crashing(core_path, rom_path, work, frames, timeout, sustained_frames):
            return {"status": "crash", "error": "segfault"}

        crash_state = root / "state-crash"
        crash_out = root / "crash.json"
        raises(lambda: run_sweep(config_for(crash_state), crash_out, core, crashing, repo=repo),
               SweepError, "a crashing runner")
        require(not crash_out.exists(), "a crashing runner left a report")
        require(not any(crash_state.glob("ledger-*.json")), "a crashing runner left a ledger")

        # 6. A timeout cart is counted, not lost.
        require(first["counts"]["timeout"] == 1,
                "the timeout cart was not counted: %r" % first["counts"]["timeout"])

        # 7. An empty corpus is rejected.
        empty = root / "empty"
        empty.mkdir()
        raises(lambda: run_sweep({"corpus_dir": empty, "salt": salt,
                                  "salt_id": salt_id_of(salt), "state_dir": root / "state-empty"},
                                 root / "empty.json", core, runner, repo=repo),
               SweepError, "an empty corpus")

        # 8. The report carries no per-cart rows, filenames or unsalted digests.
        text = (root / "report-a.json").read_text()
        require("carts" not in first, "the report carries a per-cart map")
        require("a.gb" not in text and "b.gb" not in text, "the report names a cart file")
        require("rom_sha256" not in text, "the report carries the unsalted digest")
        require(first["corpus"]["gb_count"] + first["corpus"]["gbc_count"]
                == first["corpus"]["cart_count"], "the GB/GBC counts do not add up")
    return controls


def _pipeline_measurements():
    """Seven deterministic canonical lane records keyed by synthetic cart filename.

    A refused cart, a uniform picture, a frozen picture, a silent cart, a tone-only cart, a
    B-only input cart and a late-DAC pulse cart exercise rungs 0, 1, 2, 3, 4 and 7 respectively,
    so the aggregate, the histogram and the per-cart measurements map are covered without a core
    or a private byte.
    """
    picture = {
        "distinct_values": 4, "distinct_digests": 4,
        "samples": [{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                    {"frame": 45, "digest": "c"}, {"frame": 60, "digest": "d"}],
    }
    tone_audio = {"peak_l": 4096, "peak_r": 4096, "changes": 9000, "coverage": 0.9}
    return {
        "refused.gb": {"status": "pass", "load_ok": False, "refusal_cause": "invalid-rom"},
        "uniform.gb": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "dmg",
            "frames_run": 600, "distinct_values": 1, "distinct_digests": 1,
            "samples": [{"frame": 15, "digest": "u"}],
            "audio": {"peak_l": 0, "peak_r": 0, "changes": 0, "coverage": 0.0},
            "input_response": None, "latency_frames": None, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
        "frozen.gb": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "dmg",
            "frames_run": 600, "distinct_values": 4, "distinct_digests": 2,
            "samples": [{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                        {"frame": 45, "digest": "a"}],
            "audio": {"peak_l": 0, "peak_r": 0, "changes": 0, "coverage": 0.0},
            "input_response": None, "latency_frames": None, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
        "silent.gbc": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "cgb",
            "frames_run": 600, **picture,
            "audio": {"peak_l": 1024, "peak_r": 1024, "changes": 100, "coverage": 0.1},
            "input_response": None, "latency_frames": None, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
        "tone.gb": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "dmg",
            "frames_run": 600, **picture, "audio": dict(tone_audio),
            "input_response": None, "latency_frames": None, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
        "b_only.gb": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "dmg",
            "frames_run": 600, **picture, "audio": dict(tone_audio),
            "input_response": {"b": 12}, "latency_frames": 12, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
        "late_dac.gb": {
            "status": "pass", "load_ok": True, "refusal_cause": None, "mode": "dmg",
            "frames_run": 600, **picture, "audio": dict(tone_audio),
            "input_response": {"start": 12}, "latency_frames": 12, "wall_ratio": 0.5,
            "stop_reason": None, "lockup": None,
        },
    }


def self_test_pipeline():
    """Drive the real sweep-to-report path over a synthetic corpus with an injected runner.

    Seven authored carts exercise every non-reference rung. The control asserts the aggregate and
    histogram, then proves the written ledger's per-cart measurements map and the ratchet over it:
    the run against itself passes, a mutated lost-rung ledger fails, and no private field appears.
    """
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        repo = root / "repo"
        repo.mkdir()
        (repo / ".gitignore").write_text("private/\n")
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.com",
                        "-c", "user.name=Test", "commit", "-qm", "init"], check=True,
                       capture_output=True)

        core = root / "gabbaboy_libretro_test.dylib"
        core.write_bytes(b"synthetic-core")

        measurements = _pipeline_measurements()
        corpus = root / "corpus"
        corpus.mkdir()
        cgb_flags = {"b_only.gb": 0x00, "frozen.gb": 0x00, "late_dac.gb": 0x00,
                     "refused.gb": 0x00, "silent.gbc": 0x80, "tone.gb": 0x00,
                     "uniform.gb": 0x00}
        for index, (name, flag) in enumerate(sorted(cgb_flags.items())):
            rom = bytearray(0x150)
            rom[0x143] = flag
            rom[0x14F] = index + 1
            (corpus / name).write_bytes(bytes(rom))

        salt = bytes(range(32))

        def runner(core_path, rom_path, work, frames, timeout, sustained_frames):
            return copy.deepcopy(measurements[pathlib.Path(rom_path).name])

        config = {"corpus_dir": corpus, "salt": salt, "salt_id": salt_id_of(salt),
                  "state_dir": root / "state"}
        out = root / "selftest-report.json"
        report = run_sweep(config, out, core, runner, repo=repo)

        counts = report["counts"]
        expected_highest = {"0": 1, "1": 1, "2": 1, "3": 1, "4": 1,
                            "5": 0, "6": 0, "7": 2}
        expected_passed = {"0": 1, "1": 6, "2": 5, "3": 4, "4": 3,
                           "5": 2, "6": 0, "7": 2}
        expected_histogram = {"refusal:invalid-rom": 1, "uniform": 1, "frozen": 1,
                              "silent_audio": 1, "no_input_response": 1}

        require(counts["highest_rung"] == expected_highest,
                "highest-rung counts %r" % counts["highest_rung"])
        require(counts["passed_rung"] == expected_passed,
                "passed-rung counts %r" % counts["passed_rung"])
        require(counts["timeout"] == 0, "timeout count %r" % counts["timeout"])
        require(counts["reference_unavailable"] == 2,
                "reference_unavailable %r" % counts["reference_unavailable"])
        require(counts["playable_pending"] == 7,
                "playable_pending %r" % counts["playable_pending"])
        require(report["corpus"]["cart_count"] == 7,
                "cart_count %r" % report["corpus"]["cart_count"])
        require(report["corpus"]["gb_count"] == 6,
                "gb_count %r" % report["corpus"]["gb_count"])
        require(report["corpus"]["gbc_count"] == 1,
                "gbc_count %r" % report["corpus"]["gbc_count"])
        require(report["first_fault_histogram"] == expected_histogram,
                "histogram %r" % report["first_fault_histogram"])
        require(sum(counts["highest_rung"].values()) + counts["timeout"]
                == report["corpus"]["cart_count"],
                "highest-rung counts plus timeouts do not equal the cart count")
        require(report["corpus"]["gb_count"] + report["corpus"]["gbc_count"]
                == report["corpus"]["cart_count"],
                "the GB/GBC split does not equal the cart count")
        # A cart that reaches sustained has no first fault, so the histogram covers every other
        # cart: histogram total + sustained carts == corpus size.
        require(sum(report["first_fault_histogram"].values()) + counts["highest_rung"]["7"]
                == report["corpus"]["cart_count"],
                "the histogram does not cover every non-sustained cart")
        require(report["phase38_gate"]["dominant_class"] == "frozen"
                and report["phase38_gate"]["count"] == 1
                and report["phase38_gate"]["second"] == "no_input_response",
                "phase38 gate %r" % report["phase38_gate"])

        ladder = _load_sibling("compat_ladder", "compat_ladder.py")
        try:
            ladder.classify(True)
        except ladder.LadderError:
            controls += 1
        else:
            raise AssertionError("a boolean-only measurement was accepted")

        checker = _load_sibling("verify_compat_report", "verify-compat-report.py")
        private = copy.deepcopy(report)
        private["corpus"]["path"] = "private-cart.gb"
        errors = checker.check_report(private)
        require(any(error.startswith("forbidden-key:path") for error in errors),
                "a forbidden-key report was accepted: %r" % errors)

        text = out.read_text(encoding="utf-8")
        require("carts" not in report, "the report carries a per-cart map")
        require("b_only.gb" not in text and "late_dac.gb" not in text,
                "the report names a cart file")

        # The written ledger carries one measurements entry per salted id, taken from the
        # normalized measurement, and the ratchet still reads only the bitmap.
        ledger_path = root / "state" / ("ledger-%s.json" % report["corpus"]["date"])
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        expected_ids = {salted_id(salt, (corpus / name).read_bytes()) for name in measurements}
        require(set(ledger["measurements"]) == expected_ids,
                "the measurements map does not cover every salted id")
        require(len(ledger["measurements"]) == len(measurements) == 7,
                "the measurements map has %d entries" % len(ledger["measurements"]))
        require(all(set(entry) == set(MEASUREMENT_FIELDS)
                    for entry in ledger["measurements"].values()),
                "a measurements entry is missing a field")
        tone_id = salted_id(salt, (corpus / "tone.gb").read_bytes())
        require(ledger["measurements"][tone_id]["peak_l"] == 4096
                and ledger["measurements"][tone_id]["distinct_digests"] == 4,
                "the tone measurement was not carried")
        refused_id = salted_id(salt, (corpus / "refused.gb").read_bytes())
        require(all(value is None for value in ledger["measurements"][refused_id].values()),
                "a refused cart fabricated a measurement")
        require(compare_ledgers(ledger, copy.deepcopy(ledger)) is None,
                "the run did not ratchet against itself")

        mutated = copy.deepcopy(ledger)
        b_only_id = salted_id(salt, (corpus / "b_only.gb").read_bytes())
        mutated["carts"][b_only_id] = 0b00000010
        try:
            compare_ledgers(ledger, mutated)
        except RatchetError as error:
            require(str(error).startswith("lost-rung:"),
                    "a mutated ledger raised %r" % str(error))
        else:
            raise AssertionError("a mutated lost-rung ledger passed")

        ledger_text = ledger_path.read_text(encoding="utf-8")
        require("b_only.gb" not in ledger_text and "refused.gb" not in ledger_text,
                "the ledger names a cart file")
    return controls


def _ledger(salt_id, date, digest, carts):
    return {"schema": LEDGER_SCHEMA, "salt_id": salt_id,
            "corpus": {"date": date, "digest": digest}, "carts": dict(carts)}


def self_test_ratchet():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(previous, current, token, label):
        nonlocal controls
        before = copy.deepcopy(previous)
        try:
            compare_ledgers(previous, current)
        except RatchetError as error:
            if not str(error).startswith(token):
                raise AssertionError("%s raised %r, expected %r" % (label, str(error), token))
            if previous != before:
                raise AssertionError("%s mutated the previous ledger" % label)
            controls += 1
        else:
            raise AssertionError("%s was accepted" % label)

    base = _ledger("a" * 16, "2026-12-19", "b" * 64,
                   {"cart-one": 0b11111110, "cart-two": 0b00000011})
    clean = copy.deepcopy(base)
    before = copy.deepcopy(base)
    require(compare_ledgers(base, clean) is None, "a clean pair did not pass")
    require(base == before, "a clean comparison mutated the previous ledger")

    lost = copy.deepcopy(base)
    lost["carts"]["cart-one"] = 0b00000110
    rejects(base, lost, "lost-rung:cart-one:7-to-2", "a lost rung")

    removed = copy.deepcopy(base)
    del removed["carts"]["cart-two"]
    rejects(base, removed, "cart-removed:cart-two", "a removed cart")

    added = copy.deepcopy(base)
    added["carts"]["cart-three"] = 1
    rejects(base, added, "cart-added:cart-three", "an added cart")

    date_change = copy.deepcopy(base)
    date_change["corpus"]["date"] = "2026-12-20"
    rejects(base, date_change, "corpus-date-change", "a corpus date change")

    salt_change = copy.deepcopy(base)
    salt_change["salt_id"] = "c" * 16
    rejects(base, salt_change, "salt-change", "a salt change")

    digest_change = copy.deepcopy(base)
    digest_change["corpus"]["digest"] = "d" * 64
    rejects(base, digest_change, "corpus-digest-change", "a corpus digest change")

    malformed = copy.deepcopy(base)
    malformed["schema"] = "wrong"
    rejects(base, malformed, "malformed-ledger:", "a malformed ledger")

    # The measurements map is retained evidence, never a verdict input. A pair with measurements
    # passes exactly like a pair without one, and a changed map changes nothing.
    with_evidence = copy.deepcopy(base)
    with_evidence["measurements"] = {
        "cart-one": {"peak_l": 4096, "peak_r": 4096, "changes": 9000, "coverage": 0.9,
                     "input_response": {"start": 12}, "latency_frames": 12, "wall_ratio": 0.5,
                     "distinct_values": 4, "distinct_digests": 4},
        "cart-two": {"peak_l": 1024, "peak_r": 1024, "changes": 100, "coverage": 0.1,
                     "input_response": None, "latency_frames": None, "wall_ratio": 0.5,
                     "distinct_values": 4, "distinct_digests": 4},
    }
    clean_evidence = copy.deepcopy(with_evidence)
    require(compare_ledgers(with_evidence, clean_evidence) is None,
            "a pair with measurements did not pass")

    changed_evidence = copy.deepcopy(with_evidence)
    changed_evidence["measurements"]["cart-one"]["peak_l"] = 1
    require(compare_ledgers(with_evidence, changed_evidence) is None,
            "a changed measurements map changed the verdict")

    lost_with_evidence = copy.deepcopy(with_evidence)
    lost_with_evidence["carts"]["cart-one"] = 0b00000110
    rejects(with_evidence, lost_with_evidence, "lost-rung:cart-one:7-to-2",
            "a lost rung with measurements")

    malformed_evidence = copy.deepcopy(base)
    malformed_evidence["measurements"] = ["not-a-mapping"]
    rejects(base, malformed_evidence, "malformed-ledger:current-measurements",
            "a non-mapping measurements key")

    malformed_value = copy.deepcopy(base)
    malformed_value["measurements"] = {"cart-one": "not-a-mapping"}
    rejects(base, malformed_value, "malformed-ledger:current-measurements",
            "a non-mapping measurements value")

    # A comparison never rewrites the previous ledger on disk.
    with tempfile.TemporaryDirectory() as temporary:
        previous_path = pathlib.Path(temporary) / "previous.json"
        previous_path.write_text(json.dumps(with_evidence, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
        before_bytes = previous_path.read_bytes()
        compare_ledgers(json.loads(previous_path.read_text(encoding="utf-8")),
                        copy.deepcopy(clean_evidence))
        require(previous_path.read_bytes() == before_bytes,
                "a comparison rewrote the previous ledger")
    return controls


SELF_TEST_GROUPS = ("privacy", "config", "sweep", "ratchet", "pipeline")


def run_self_test(groups):
    controls = 0
    runners = {
        "privacy": self_test_privacy,
        "config": self_test_config,
        "sweep": self_test_sweep,
        "ratchet": self_test_ratchet,
        "pipeline": self_test_pipeline,
    }
    try:
        for group in groups:
            controls += runners[group]()
    except AssertionError as error:
        print("compat-sweep self-test FAIL %s" % error)
        return 1
    print("compat-sweep self-test pass controls=%d" % controls)
    return 0


def _load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--privacy", action="store_true",
                        help="with --self-test: the planted-path privacy controls")
    parser.add_argument("--config", action="store_true",
                        help="with --self-test: the env, enumeration and registry controls")
    parser.add_argument("--sweep", action="store_true",
                        help="with --self-test: the bounded sweep and report controls")
    parser.add_argument("--ratchet", nargs="?", const=True, metavar="PREVIOUS",
                        help="the previous private ledger (or, with --self-test, the ratchet group)")
    parser.add_argument("--pipeline", action="store_true",
                        help="with --self-test: the synthetic end-to-end sweep controls")
    parser.add_argument("--current", metavar="CURRENT",
                        help="with --ratchet: the current private ledger")
    parser.add_argument("--out", type=pathlib.Path, help="the aggregate report path")
    parser.add_argument("--core", help="the libretro core to measure")
    parser.add_argument("--new-baseline", action="store_true",
                        help="accept a changed corpus and start a new baseline")
    parser.add_argument("--frames", type=int, default=600)
    parser.add_argument("--sustained-frames", type=int, default=10751)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--max-workers", type=int)
    args = parser.parse_args(argv)

    try:
        if args.self_test:
            if isinstance(args.ratchet, str):
                parser.error("--self-test --ratchet takes no ledger path")
            groups = []
            if args.privacy:
                groups.append("privacy")
            if args.config:
                groups.append("config")
            if args.sweep:
                groups.append("sweep")
            if args.ratchet is True:
                groups.append("ratchet")
            if args.pipeline:
                groups.append("pipeline")
            return run_self_test(groups or list(SELF_TEST_GROUPS))

        if args.ratchet is not None:
            if args.ratchet is True or not args.current:
                parser.error("--ratchet requires PREVIOUS and --current CURRENT")
            try:
                compare_ledgers(_load_json(args.ratchet), _load_json(args.current))
            except RatchetError as error:
                print("compat-sweep ratchet-fail: %s" % error)
                return 1
            print("ratchet pass carts=%d" % len(_load_json(args.current)["carts"]))
            return 0

        if not args.out or not args.core:
            parser.error("--out and --core are required (or use --self-test / --ratchet)")
        repo = pathlib.Path(__file__).resolve().parents[2]
        config = load_config(repo)
        run_sweep(config, args.out, args.core, max_workers=args.max_workers,
                  frames=args.frames, sustained_frames=args.sustained_frames,
                  timeout=args.timeout, repo=repo, new_baseline=args.new_baseline)
        return 0
    except (ConfigError, CorpusChanged, PrivacyError, SweepError) as error:
        print("compat-sweep-invalid: %s" % error, file=sys.stderr)
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("compat-sweep tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
