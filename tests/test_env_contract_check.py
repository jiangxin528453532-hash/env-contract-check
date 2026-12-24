from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from env_contract_check import ContractError, compare, parse_env

SCRIPT = Path(__file__).resolve().parents[1] / "env_contract_check.py"


class EnvContractTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def write(self, name, content):
        path = self.root / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, template, actual, *options):
        return subprocess.run([sys.executable, str(SCRIPT), str(template), str(actual), *options],
                              capture_output=True, text=True, encoding="utf-8")

    def test_comments_bom_export_spacing(self):
        file = self.write("sample", b"\xef\xbb\xbf# fake example\r\n export  PORT = 1234\r\n\nMODE=demo\n")
        self.assertEqual(parse_env(file), {"PORT": False, "MODE": False})

    def test_literal_empty_values(self):
        file = self.write("sample", 'A=\nB=   # comment\nC=""\nD=\'\'\nF=" "\nG=#literal\nH=x # comment\n')
        self.assertEqual(parse_env(file), {"A": True, "B": True, "C": True, "D": True,
                                           "F": False, "G": False, "H": False})

    def test_hash_inside_quotes_and_escaped_double_quote(self):
        file = self.write("sample", 'A="a#b" # comment\nB="a\\"b"\nC=\'has # hash\'\n')
        self.assertEqual(parse_env(file), {"A": False, "B": False, "C": False})

    def test_assignment_in_value_not_new_key(self):
        file = self.write("sample", "A=x=y\nB=$(do_not_execute)\nC=${UNRESOLVED}\n")
        self.assertEqual(set(parse_env(file)), {"A", "B", "C"})

    def test_invalid_syntax_and_duplicate(self):
        for text in ("BAD-NAME=example\n", "A=1\nA=2\n", 'A="open\n', 'A="done" unexpected\n', "A=\x00\n"):
            with self.subTest(text=text), self.assertRaises(ContractError):
                parse_env(self.write("sample", text))

    def test_invalid_encoding(self):
        with self.assertRaisesRegex(ContractError, "UTF-8"):
            parse_env(self.write("sample", b"X=\xff"))

    def test_compare_case_sorted_and_empty(self):
        result = compare({"Z": False, "x": True, "A": False}, {"Z": True, "X": False, "OTHER": False})
        self.assertEqual(result.missing, ("A", "x"))
        self.assertEqual(result.extra, ("OTHER", "X"))
        self.assertEqual(result.empty, ("Z",))

    def test_cli_pass_no_values(self):
        template = self.write("template", "APP_TOKEN=synthetic-example\nPORT=\n")
        actual = self.write("actual", "APP_TOKEN=synthetic-secret\nPORT=4567\n")
        result = self.run_cli(template, actual)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("template=2 actual=2 missing=0 extra=0 empty=0", result.stdout)
        self.assertNotIn("APP_TOKEN", result.stdout)
        self.assertNotIn("synthetic-secret", result.stdout + result.stderr)
        self.assertNotIn("4567", result.stdout + result.stderr)

    def test_cli_drift_and_opt_in_names(self):
        template = self.write("template", "REQUIRED=\n")
        actual = self.write("actual", "EXTRA=fiction\n")
        result = self.run_cli(template, actual, "--show-keys")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing: REQUIRED", result.stdout)
        self.assertIn("extra: EXTRA", result.stdout)
        self.assertNotIn("fiction", result.stdout + result.stderr)

    def test_cli_empty_flags(self):
        template = self.write("template", "A=\n")
        actual = self.write("actual", "A=\nB=fake\n")
        self.assertEqual(self.run_cli(template, actual).returncode, 1)
        self.assertEqual(self.run_cli(template, actual, "--ignore-extra").returncode, 0)
        self.assertEqual(self.run_cli(template, actual, "--ignore-extra", "--require-nonempty").returncode, 1)

    def test_cli_errors_never_expose_content_or_paths(self):
        template = self.write("template", "A=\n")
        actual = self.write("private-path-example", 'SECRET="synthetic-unterminated\n')
        result = self.run_cli(template, actual, "--show-keys")
        self.assertEqual(result.returncode, 2)
        self.assertIn("actual: line 1", result.stderr)
        self.assertNotIn("synthetic-unterminated", result.stderr + result.stdout)
        self.assertNotIn(str(actual), result.stderr + result.stdout)
        missing = self.run_cli(template, self.root / "fictional-absent")
        self.assertEqual(missing.returncode, 2)
        self.assertNotIn("fictional-absent", missing.stderr)


if __name__ == "__main__":
    unittest.main()
