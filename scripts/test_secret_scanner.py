"""Security regression checks, using newly generated synthetic credentials."""
import contextlib
import importlib.util
import io
from pathlib import Path
import secrets
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("check_secrets", Path(__file__).with_name("check-secrets.py"))
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)


class SecretScannerTests(unittest.TestCase):
    def test_detects_key_without_echoing_value_or_secret_filename(self):
        raw = "qm_dev_" + secrets.token_urlsafe(32)
        findings = scanner.scan(raw + ".yaml", ("api_key: " + raw).encode())
        self.assertTrue(findings)
        self.assertNotIn(raw, "\n".join(findings))

    def test_template_placeholders_and_empty_values_pass(self):
        data = b'api_key: ${QMIND_API_KEY}\nQMIND_API_KEY=replace-me\napi_key: null\n'
        self.assertEqual(scanner.scan("example.yaml", data), [])

    def test_introduced_commit_is_scanned_even_when_key_was_later_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args], stderr=subprocess.DEVNULL)
            git("init", "-q")
            git("config", "user.name", "Scanner test")
            git("config", "user.email", "scanner@example.invalid")
            (root / "README").write_text("Fixture\n")
            git("add", ".")
            git("commit", "-qm", "baseline")
            base = git("rev-parse", "HEAD").decode().strip()
            raw = "qm_dev_" + secrets.token_urlsafe(32)
            (root / "config.yaml").write_text("api_key: " + raw)
            git("add", ".")
            git("commit", "-qm", "introduced")
            git("rm", "-q", "config.yaml")
            git("commit", "-qm", "removed")
            original_root, original_argv = scanner.ROOT, scanner.sys.argv
            output = io.StringIO()
            try:
                scanner.ROOT = root
                scanner.sys.argv = ["check-secrets.py", "--since", base]
                with contextlib.redirect_stdout(output):
                    result = scanner.main()
            finally:
                scanner.ROOT, scanner.sys.argv = original_root, original_argv
            self.assertEqual(result, 1)
            self.assertIn("quantikmind-api-key", output.getvalue())
            self.assertNotIn(raw, output.getvalue())

            # A force-push event can refer to a removed comparison commit.
            # The fallback must still detect a secret deleted from HEAD.
            output = io.StringIO()
            try:
                scanner.ROOT = root
                scanner.sys.argv = ["check-secrets.py", "--since", "f" * 40]
                with contextlib.redirect_stdout(output):
                    result = scanner.main()
            finally:
                scanner.ROOT, scanner.sys.argv = original_root, original_argv
            self.assertEqual(result, 1)
            self.assertIn("auditing all reachable history", output.getvalue())
            self.assertIn("quantikmind-api-key", output.getvalue())
            self.assertNotIn(raw, output.getvalue())

            # A clean repository also passes with the same unavailable base.
            (root / "README").write_text("Fixture updated\n")
            original_branch = git("branch", "--show-current").decode().strip()
            git("checkout", "--orphan", "clean-history")
            git("add", ".")
            git("commit", "-qm", "clean root")
            git("branch", "-D", original_branch)
            output = io.StringIO()
            try:
                scanner.ROOT = root
                scanner.sys.argv = ["check-secrets.py", "--since", "f" * 40]
                with contextlib.redirect_stdout(output):
                    result = scanner.main()
            finally:
                scanner.ROOT, scanner.sys.argv = original_root, original_argv
            self.assertEqual(result, 0)
            self.assertIn("0 finding(s)", output.getvalue())


if __name__ == "__main__":
    unittest.main()
