"""Exercise the production SDL download function without contacting release hosts."""
import argparse
import hashlib
import http.server
import os
from pathlib import Path
from pathlib import PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "tests/scripts/verify-phase3-player.sh"
PAYLOAD = b"controlled SDL archive bytes\n"
SOURCE = ""
CHECKSUM_HELPER = r"""import hashlib
import os
import sys

if sys.argv[1:] != ["-a", "256", "--check"]:
    raise SystemExit("unexpected test checksum invocation")
line = sys.stdin.buffer.readline()
expected, separator, filename = line.rstrip(b"\n").partition(b"  ")
if not separator or not expected or not filename:
    raise SystemExit("invalid test checksum input")
filename_text = os.fsdecode(filename)
with open(filename_text, "rb") as stream:
    actual = hashlib.sha256(stream.read()).hexdigest().encode("ascii")
matches = actual == expected
print(f"{filename_text}: {'OK' if matches else 'FAILED'}")
raise SystemExit(0 if matches else 1)
"""


def function(source):
    match = re.search(r"^download_sdl_archive\(\) \{\n.*?^\}\n", source, re.M | re.S)
    if not match:
        raise AssertionError("production download function is missing")
    return match.group()


def bash_executable(windows=None):
    """Avoid Windows' WSL launcher: use Bash bundled with the selected Git."""
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        return "bash"
    executable = shutil.which("git")
    if not executable:
        raise RuntimeError("SDL download test: Git for Windows is unavailable")
    git = Path(executable).resolve(strict=True)
    parent = git.parent
    if git.name.casefold() != "git.exe":
        raise RuntimeError(f"SDL download test: expected git.exe, got {git}")
    if parent.name.casefold() in ("cmd", "bin"):
        root = parent.parent
        if parent.name.casefold() == "bin" and root.name.casefold() in ("mingw64", "ucrt64", "usr"):
            root = root.parent
        for relative in ("bin/bash.exe", "usr/bin/bash.exe", "mingw64/bin/bash.exe"):
            candidate = root / relative
            if candidate.is_file() and candidate.resolve().is_relative_to(root):
                return str(candidate.resolve())
    raise RuntimeError(f"SDL download test: no bundled Bash for Git executable {git}")


def download_command(shell, script, archive, sha):
    # Bash parameter expansion splits archive paths on '/', including on Windows.
    return [shell, script.as_posix(), archive.as_posix(), sha]


class ShellHarnessTests(unittest.TestCase):
    def test_git_install_layouts_select_bundled_bash(self):
        with tempfile.TemporaryDirectory(prefix="gbb-sdl-shell-") as directory:
            root = Path(directory)
            for layout in ("cmd", "bin", "mingw64/bin", "ucrt64/bin", "usr/bin"):
                with self.subTest(layout=layout):
                    install = root / layout.replace("/", "-")
                    git = install / layout / "git.exe"
                    bash = install / "bin/bash.exe"
                    for path in (git, bash):
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.touch()
                    with patch.object(shutil, "which", return_value=str(git)) as lookup:
                        self.assertEqual(bash_executable(windows=True), str(bash.resolve()))
                    lookup.assert_called_once_with("git")

    def test_missing_bundled_shell_does_not_fall_back_to_path_bash(self):
        with tempfile.TemporaryDirectory(prefix="gbb-sdl-no-shell-") as directory:
            git = Path(directory) / "cmd/git.exe"
            git.parent.mkdir()
            git.touch()
            with patch.object(shutil, "which", return_value=str(git)) as lookup:
                with self.assertRaisesRegex(RuntimeError, "no bundled Bash"):
                    bash_executable(windows=True)
            lookup.assert_called_once_with("git")
        with patch.object(shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Git for Windows is unavailable"):
                bash_executable(windows=True)

    def test_posix_keeps_existing_shell_lookup(self):
        with patch.object(shutil, "which") as lookup:
            self.assertEqual(bash_executable(windows=False), "bash")
        lookup.assert_not_called()

    def test_windows_shell_arguments_keep_spaces_and_forward_slashes(self):
        self.assertEqual(download_command(
            "bundled-bash", PureWindowsPath("C:/test fixtures/run.sh"),
            PureWindowsPath("C:/test fixtures/archive.tar.gz"), "digest"),
            ["bundled-bash", "C:/test fixtures/run.sh", "C:/test fixtures/archive.tar.gz", "digest"])


class DownloadTests(unittest.TestCase):
    def test_download_invokes_selected_shell_and_preserves_diagnostics(self):
        def child(command, **kwargs):
            self.assertEqual(command[0], "selected-git-bash")
            self.assertNotIn(b"\r", Path(command[1]).read_bytes())
            return subprocess.CompletedProcess(command, 1, "launcher diagnostic", "")

        with patch.dict(self.run_download.__globals__,
                        bash_executable=lambda: "selected-git-bash"), \
                patch.object(subprocess, "run", side_effect=child):
            result, data, partial, calls = self.run_download(self.stub(0))
        self.assertEqual(result.returncode, 1)
        self.assertIn("selected-git-bash", result.stderr)
        self.assertIn("launcher diagnostic", result.stderr)
        self.assertIsNone(data)
        self.assertFalse(partial)
        self.assertEqual(calls, "")

    def test_generated_script_bypasses_windows_newline_translation(self):
        original_write_text = Path.write_text

        def windows_text(path, text, *args, **kwargs):
            return original_write_text(path, text.replace("\n", "\r\n"), *args, **kwargs)

        with patch.object(Path, "write_text", windows_text):
            result, data, partial, calls = self.run_download(self.stub(0))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(data, PAYLOAD)
        self.assertFalse(partial)
        self.assertEqual(calls, "call\n")

    def run_download(self, prelude, sha=None, source=None, env=None):
        with tempfile.TemporaryDirectory(prefix="gbb-sdl-download-") as directory:
            root = Path(directory)
            archive = root / "archive.tar.gz"
            script = root / "run.sh"
            checksum_helper = root / "shasum.py"
            checksum_helper.write_bytes(CHECKSUM_HELPER.encode("utf-8"))
            script.write_bytes((
                "set -euo pipefail\n"
                + 'shasum() { "$GBB_TEST_PYTHON" "$GBB_TEST_SHASUM" "$@"; }\n'
                + function(SOURCE if source is None else source)
                + '\nSDL_ARCHIVE="$1"\nSDL_SHA256="$2"\n'
                + 'SDL_URL="https://example.invalid/pinned-archive"\n'
                + prelude + "\ndownload_sdl_archive\n"
            ).encode("utf-8"))
            shell = bash_executable()
            child_env = dict(os.environ)
            child_env.update(env or {})
            # Direct Git Bash invocation does not guarantee host utilities such as
            # shasum are on PATH. Use the Python interpreter running this test.
            child_env["GBB_TEST_PYTHON"] = Path(sys.executable).as_posix()
            child_env["GBB_TEST_SHASUM"] = checksum_helper.as_posix()
            result = subprocess.run(
                download_command(shell, script, archive, sha or hashlib.sha256(PAYLOAD).hexdigest()),
                capture_output=True, text=True, timeout=35,
                env=child_env,
            )
            # unittest previously hid stdout, including Windows launcher errors.
            result.stderr = (f"shell={shell!r}; exit={result.returncode}; "
                             f"stdout={result.stdout!r}; stderr={result.stderr!r}")
            return (result, archive.read_bytes() if archive.exists() else None,
                    Path(str(archive) + ".partial").exists(),
                    (root / "calls").read_text() if (root / "calls").exists() else "")

    def stub(self, failures, code=56, connect="502"):
        # Assert real invocation arguments; simulate only the transport response.
        return r'''
curl() {
  [[ "$*" == *"--retry 3"* && "$*" == *"--write-out %{http_connect}"* &&
     "$*" == *"--connect-timeout 30 --max-time 120 --retry-max-time 120"* &&
     "$*" != *"--retry-all-errors"* ]] || return 97
  local calls_file="${SDL_ARCHIVE%/*}/calls" count=0
  [[ ! -f "$calls_file" ]] || count=$(wc -l < "$calls_file")
  printf 'call\n' >> "$calls_file"
  # The helper must clear failed output before each fresh invocation.
  [[ ! -f "$SDL_ARCHIVE.partial" ]] || return 98
  printf 'controlled SDL archive bytes\n' > "$SDL_ARCHIVE.partial"
''' + f'''
  if [[ "$count" -lt {failures} ]]; then
    printf '%s' '{connect}'
    return {code}
  fi
  printf '200'
}}
sleep() {{ :; }}
'''

    def test_retryable_proxy_failure_recovers_on_each_boundary(self):
        for code in (22, 56):
            for failures in (0, 1, 3):
                with self.subTest(code=code, failures=failures):
                    result, data, partial, calls = self.run_download(self.stub(failures, code))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(data, PAYLOAD)
                    self.assertFalse(partial)
                    self.assertEqual(len(calls.splitlines()), failures + 1)

    def test_exhaustion_and_unrelated_errors_refuse_without_publishing(self):
        for code, connect, attempts in ((56, "502", 4), (22, "502", 4),
                                        (56, "000", 1), (56, "200", 1),
                                        (56, "503", 1), (22, "000", 1),
                                        (60, "502", 1)):
            with self.subTest(code=code, connect=connect):
                result, data, partial, calls = self.run_download(self.stub(10, code, connect))
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIsNone(data)
                self.assertFalse(partial)
                self.assertEqual(len(calls.splitlines()), attempts)

    def test_digest_failure_is_terminal_and_removes_partial(self):
        result, data, partial, calls = self.run_download(self.stub(0), sha="0" * 64)
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(data)
        self.assertFalse(partial)
        self.assertEqual(len(calls.splitlines()), 1)

    def test_revert_negative_control_catches_original_missing_retry(self):
        original = SOURCE.replace('"$connect_status" != 502', '"$connect_status" != 999')
        self.assertNotEqual(original, SOURCE)
        result, data, partial, calls = self.run_download(self.stub(1), source=original)
        self.assertEqual(result.returncode, 56)
        self.assertIsNone(data)
        self.assertFalse(partial)
        self.assertEqual(len(calls.splitlines()), 1)

    def test_real_curl_proxy_and_origin_have_separate_retry_budgets(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            connects = 0
            gets = 0

            def do_CONNECT(self):
                type(self).connects += 1
                self.send_response(502)
                self.end_headers()

            def do_GET(self):
                type(self).gets += 1
                self.send_response(502)
                self.end_headers()

            def log_message(self, *args):
                pass

        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            proxy = f"http://127.0.0.1:{server.server_port}"
            try:
                # Existing command is the negative control: no CONNECT retry.
                baseline = subprocess.run(
                    ["curl", "--proxy", proxy, "--noproxy", "", "--fail",
                     "--retry", "3", "--silent", "--show-error", "--write-out",
                     "%{http_connect}", "https://example.invalid/"],
                    capture_output=True, text=True, timeout=10)
                self.assertIn(baseline.returncode, (22, 56))
                self.assertEqual(baseline.stdout, "502")
                self.assertEqual(Handler.connects, 1)
                result, data, partial, _ = self.run_download(
                    f'curl() {{ command curl --proxy {proxy} --noproxy "" "$@"; }}\n'
                    'sleep() { :; }')
                self.assertIn(result.returncode, (22, 56))
                self.assertEqual(Handler.connects, 5)  # one baseline + four bounded calls
                self.assertIsNone(data)
                self.assertFalse(partial)
                result, data, partial, _ = self.run_download(
                    f'SDL_URL="{proxy}/archive"\n'
                    'curl() { command curl --proxy "" "$@"; }')
                self.assertEqual(result.returncode, 22)
                self.assertEqual(Handler.gets, 4)  # built-in retries only, no outer retries
                self.assertIsNone(data)
                self.assertFalse(partial)
            finally:
                server.shutdown()
                thread.join(timeout=5)

    def test_production_call_keeps_pin_and_uses_helper(self):
        self.assertIn('SDL_VERSION="3.4.18"', SOURCE)
        self.assertIn('SDL_SHA256="9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3"', SOURCE)
        self.assertIn('  download_sdl_archive\nfi\nprintf', SOURCE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rev", help="read production script from this immutable Git commit")
    options = parser.parse_args()
    if options.rev:
        revision = subprocess.check_output(
            ["git", "rev-parse", "--verify", options.rev + "^{commit}"], cwd=ROOT, text=True).strip()
        SOURCE = subprocess.check_output(["git", "show", revision + ":" + SCRIPT], cwd=ROOT, text=True)
    else:
        SOURCE = (ROOT / SCRIPT).read_text()
    unittest.main(argv=[__file__], verbosity=2)
