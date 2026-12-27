import json
import os
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("osascript"), "AppleScript requires macOS")
class FinderSelectionTest(unittest.TestCase):
    def run_applescript(self, selection_command):
        finder_query = 'tell application "Finder" to set selectedItems to selection as alias list'
        with tempfile.TemporaryDirectory() as temp:
            fake = Path(temp) / "osascript"
            fake.write_text(
                f"#!{sys.executable}\n"
                "import subprocess, sys\n"
                "source = sys.stdin.read()\n"
                f"query = {finder_query!r}\n"
                "assert source.count(query) == 1\n"
                f"source = source.replace(query, {selection_command!r})\n"
                f"sys.exit(subprocess.run([{shutil.which('osascript')!r}], "
                "input=source, text=True).returncode)\n"
            )
            fake.chmod(0o755)
            env = dict(os.environ, PATH=f"{temp}:{os.environ['PATH']}")
            return subprocess.run(
                ["/bin/bash", str(ROOT / "finder-selection/finder-selection.sh")],
                env=env, text=True, capture_output=True, timeout=10,
            )

    def test_empty_selection(self):
        result = self.run_applescript("set selectedItems to {}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "No items selected in Finder.\n")

    def test_selected_files_and_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            folder = root / "Café's drafts"
            folder.mkdir()
            files = [root / "First report.txt", folder / "Résumé's notes.txt"]
            for path in files:
                path.touch()
            aliases = ", ".join(
                f"(POSIX file {json.dumps(str(path), ensure_ascii=False)} as alias)"
                for path in [*files, folder]
            )
            result = self.run_applescript("set selectedItems to {" + aliases + "}")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, f"{files[0]}\n{files[1]}\n{folder}/\n")

    def test_filename_with_linefeed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path = root / 'First\\draft\n"final".txt'
            path.touch()
            parts = [json.dumps(part, ensure_ascii=False) for part in str(path).split("\n")]
            expression = " & linefeed & ".join(parts)
            result = self.run_applescript(
                f"set selectedItems to {{(POSIX file ({expression}) as alias)}}"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, json.dumps(str(path), ensure_ascii=False) + "\n")

    def test_finder_timeout(self):
        result = self.run_applescript('error "Finder query failed" number -1712')
        self.assertEqual(result.returncode, 1)
        self.assertIn("Automation permission prompt", result.stderr)
        self.assertIn("Finder is busy", result.stderr)
        self.assertIn("try again", result.stderr)

    def test_finder_permission_denied(self):
        result = self.run_applescript('error "Finder query failed" number -1743')
        self.assertEqual(result.returncode, 1)
        self.assertIn("Allow Raycast to control Finder in System Settings > "
                      "Privacy & Security > Automation.", result.stderr)

    def test_finder_unexpected_error_has_no_osascript_wrapper(self):
        result = self.run_applescript('error "Finder query failed" number -42')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "Finder query failed (-42)\n")


class ScriptsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.bin = Path(self.temp.name)
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}")
        self.output = self.bin / "output"
        self.env["TEST_OUTPUT"] = str(self.output)

    def mock(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def run_script(self, path, *args):
        return subprocess.run(["/bin/bash", str(ROOT / path), *args], env=self.env,
                              capture_output=True, text=True)

    def clipboard(self, text, read_status=0, write_status=0):
        source = self.bin / "input"
        source.write_text(text)
        self.env["TEST_INPUT"] = str(source)
        self.mock("pbpaste", f'cat "$TEST_INPUT"; exit {read_status}')
        self.mock("pbcopy", f'cat > "$TEST_OUTPUT"; exit {write_status}')

    def test_parcel_encodes_segments(self):
        self.mock("python3", "exit 127")
        self.mock("open", 'printf "%s" "$1" > "$TEST_OUTPUT"')
        code = "demo/+=? &%"
        label = "Demo / box?#% café"
        result = self.run_script("track-package-using-parcel/track-package-using-parcel.sh",
                                 f" \t{code}\n", label)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(),
                         f"parcel://automaticwithlabel/{quote(label, safe='')}/?{quote(code, safe='')}")

    def test_expand_uses_effective_url_and_quotes_output(self):
        url = "https://example.invalid/final?x=*&y=%25"
        self.env["TEST_URL"] = url
        self.mock("curl", '''
if [[ "$*" == *url_effective* && "$*" == *--location* && "$*" == *--output* ]]; then
    printf '200\n%s' "$TEST_URL"
else
    printf 'Location: https://example.invalid/intermediate\r\n'
fi''')
        self.mock("pbcopy", 'cat > "$TEST_OUTPUT"')
        result = self.run_script("expand-url/expand-url.sh", "https://example.invalid/short")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, url + "\n")
        self.assertEqual(self.output.read_text(), url + "\n")

    def test_expand_failure_does_not_write_clipboard(self):
        self.mock("curl", "exit 22")
        self.mock("pbcopy", 'cat > "$TEST_OUTPUT"')
        result = self.run_script("expand-url/expand-url.sh", "https://example.invalid/short")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def test_expand_size_limit_requires_successful_destination(self):
        self.mock("pbcopy", 'cat > "$TEST_OUTPUT"')
        self.mock("curl", '''
[[ "$*" == *"--max-filesize 1048576"* ]] || exit 1
printf '%s\n%s' "$TEST_HTTP_STATUS" 'https://example.invalid/large'
exit 63''')
        for status in ["200", "302", "500"]:
            with self.subTest(status=status):
                self.env["TEST_HTTP_STATUS"] = status
                self.output.write_text("Original clipboard")
                result = self.run_script("expand-url/expand-url.sh", "https://example.invalid/short")
                if status == "200":
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(self.output.read_text(), "https://example.invalid/large\n")
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(self.output.read_text(), "Original clipboard")

    def test_expand_real_redirect_chain_and_direct_url(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def respond(self, body=False):
                requests.append((self.command, self.path, self.headers.get("Range")))
                if self.path == "/slow-headers":
                    threading.Event().wait(6)
                redirects = {"/start": "/middle", "/middle": "/final?x=1&y=2",
                             "/mixed": "/landing", "/large-short": "/large"}
                if self.command == "GET":
                    for path in ["/get-redirect", "/landing", "/head-denied", "/head-missing"]:
                        redirects[path] = "/final?x=1&y=2"
                status = 302 if self.path in redirects else 200
                if self.path in {"/404", "/500"}:
                    status = int(self.path[1:])
                if self.command == "HEAD" and self.path in {"/no-head", "/large"}:
                    status = 405
                if self.command == "HEAD" and self.path in {"/head-denied", "/head-missing"}:
                    status = 403 if self.path == "/head-denied" else 404
                if self.path == "/empty" and self.headers.get("Range"):
                    status = 416
                self.send_response(status)
                if self.path in redirects:
                    self.send_header("Location", redirects[self.path])
                if self.path == "/large" and body:
                    self.send_header("Content-Length", "2097152")
                self.end_headers()
                if self.path == "/slow-body":
                    self.wfile.flush()
                    threading.Event().wait(6)
                if body and self.path != "/empty":
                    try:
                        self.wfile.write(b"x" * (2097152 if self.path == "/large" else 1))
                    except (BrokenPipeError, ConnectionResetError):
                        # A size-limited client can close before accepting the body.
                        pass

            def do_GET(self):
                self.respond(body=True)

            def do_HEAD(self):
                self.respond()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            self.mock("pbcopy", 'cat > "$TEST_OUTPUT"')
            base = f"http://127.0.0.1:{server.server_port}"
            for start, final in [("/start", "/final?x=1&y=2"), ("/direct", "/direct"),
                                 ("/direct?filter=[1-3]", "/direct?filter=[1-3]"),
                                 ("/get-redirect", "/final?x=1&y=2"),
                                 ("/mixed", "/final?x=1&y=2"),
                                 ("/head-denied", "/final?x=1&y=2"),
                                 ("/head-missing", "/final?x=1&y=2"), ("/empty", "/empty"),
                                 ("/large", "/large"), ("/large-short", "/large"),
                                 ("/slow-body", "/slow-body")]:
                with self.subTest(start=start):
                    result = self.run_script("expand-url/expand-url.sh", base + start)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, base + final + "\n")
                    self.assertEqual(self.output.read_text(), base + final + "\n")
            self.assertTrue(all(method == "GET" and requested_range is None
                                for method, _, requested_range in requests))
            result = self.run_script("expand-url/expand-url.sh", base + "/no-head")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, base + "/no-head\n")
            self.assertEqual(requests[-1], ("GET", "/no-head", None))
            for path in ["/404", "/500", "/slow-headers"]:
                with self.subTest(path=path):
                    self.output.write_text("Original clipboard")
                    result = self.run_script("expand-url/expand-url.sh", base + path)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(self.output.read_text(), "Original clipboard")
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_unwrap_preserves_nested_lists(self):
        self.clipboard("    - parent   item\n      - child   item\n        1. nested   item\n    - sibling\n")
        result = self.run_script("trimmy/trimmy.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(),
                         "- parent item\n  - child item\n    1. nested item\n- sibling")

    def test_unwrap_preserves_nonbreaking_list_indentation(self):
        self.clipboard("- parent\n\u00a0\u00a0- child")
        result = self.run_script("trimmy/trimmy.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(), "- parent\n\u00a0\u00a0- child")

    def test_trimmy_read_failure_does_not_write(self):
        self.clipboard("partial", read_status=1)
        result = self.run_script("trimmy/trimmy.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("clipboard", result.stderr.lower())
        self.assertFalse(self.output.exists())

    def test_trimmy_write_failure_is_reported(self):
        self.clipboard("sample", write_status=1)
        result = self.run_script("trimmy/trimmy.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("clipboard", result.stderr.lower())

    def test_existing_trimmy_modes(self):
        for mode, expected in [("deindent", "first\n  second"),
                               ("single", "first second"), ("both", "first second"),
                               ("unwrap", "first second"), ("unknown", "first second")]:
            with self.subTest(mode=mode):
                self.clipboard("    first\n      second")
                result = self.run_script("trimmy/trimmy.sh", mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.output.read_text(), expected)


if __name__ == "__main__":
    unittest.main()
