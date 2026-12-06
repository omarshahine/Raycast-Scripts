import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]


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
        return subprocess.run(["bash", str(ROOT / path), *args], env=self.env,
                              capture_output=True, text=True)

    def clipboard(self, text, read_status=0, write_status=0):
        source = self.bin / "input"
        source.write_text(text)
        self.env["TEST_INPUT"] = str(source)
        self.mock("pbpaste", f'cat "$TEST_INPUT"; exit {read_status}')
        self.mock("pbcopy", f'cat > "$TEST_OUTPUT"; exit {write_status}')

    def test_parcel_encodes_segments(self):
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
    printf '%s' "$TEST_URL"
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

    def test_expand_real_redirect_chain_and_direct_url(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                redirects = {"/start": "/middle", "/middle": "/final?x=1&y=2"}
                self.send_response(302 if self.path in redirects else 200)
                if self.path in redirects:
                    self.send_header("Location", redirects[self.path])
                self.end_headers()
                self.wfile.write(b"Response body must not enter the clipboard")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            self.mock("pbcopy", 'cat > "$TEST_OUTPUT"')
            base = f"http://127.0.0.1:{server.server_port}"
            for start, final in [("/start", "/final?x=1&y=2"), ("/direct", "/direct")]:
                with self.subTest(start=start):
                    result = self.run_script("expand-url/expand-url.sh", base + start)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, base + final + "\n")
                    self.assertEqual(self.output.read_text(), base + final + "\n")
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
