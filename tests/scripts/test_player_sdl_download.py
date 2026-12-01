"""Exercise the production SDL download function without contacting release hosts."""
import argparse
import hashlib
import http.server
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "tests/scripts/verify-phase3-player.sh"
PAYLOAD = b"controlled SDL archive bytes\n"
SOURCE = ""


def function(source):
    match = re.search(r"^download_sdl_archive\(\) \{\n.*?^\}\n", source, re.M | re.S)
    if not match:
        raise AssertionError("production download function is missing")
    return match.group()


class DownloadTests(unittest.TestCase):
    def run_download(self, prelude, sha=None, source=None, env=None):
        with tempfile.TemporaryDirectory(prefix="gbb-sdl-download-") as directory:
            root = Path(directory)
            archive = root / "archive.tar.gz"
            script = root / "run.sh"
            script.write_text(
                "set -euo pipefail\n"
                + function(SOURCE if source is None else source)
                + '\nSDL_ARCHIVE="$1"\nSDL_SHA256="$2"\n'
                + 'SDL_URL="https://example.invalid/pinned-archive"\n'
                + prelude + "\ndownload_sdl_archive\n"
            )
            result = subprocess.run(
                ["bash", str(script), str(archive), sha or hashlib.sha256(PAYLOAD).hexdigest()],
                capture_output=True, text=True, timeout=35,
                env=dict(os.environ, **(env or {})),
            )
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
