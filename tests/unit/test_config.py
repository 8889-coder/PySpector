"""
Tests for pyspector.config: configuration loading and rule-placeholder
substitution.

Covers (issue #65):
  - loading a valid pyspector.toml ([tool.pyspector] section)
  - gracefully handling a missing or malformed config file
  - applying the correct DEFAULT_CONFIG values
  - substituting the shared placeholder regex into rule exclude_patterns

These tests exercise only the pure-Python config layer; they do not require
the compiled Rust core.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from pyspector.config import (  # noqa: E402
    load_config,
    get_default_rules,
    DEFAULT_CONFIG,
    _PLACEHOLDER_SENTINEL,
)


class TestLoadConfig(unittest.TestCase):
    def _write(self, text: str) -> Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".toml", delete=False, encoding="utf-8"
        )
        tmp.write(text)
        tmp.close()
        path = Path(tmp.name)
        self.addCleanup(path.unlink)
        return path

    def test_valid_config_overrides_defaults(self):
        path = self._write(
            '[tool.pyspector]\n'
            'severity = "HIGH"\n'
            'exclude = ["only_this_dir"]\n'
        )
        cfg = load_config(path)
        self.assertEqual(cfg["severity"], "HIGH")
        self.assertEqual(cfg["exclude"], ["only_this_dir"])

    def test_valid_config_keeps_unspecified_defaults(self):
        # A config that sets only `severity` must not wipe the default exclude list.
        path = self._write('[tool.pyspector]\nseverity = "MEDIUM"\n')
        cfg = load_config(path)
        self.assertEqual(cfg["severity"], "MEDIUM")
        self.assertEqual(cfg["exclude"], DEFAULT_CONFIG["exclude"])

    def test_missing_file_returns_defaults(self):
        cfg = load_config(Path(tempfile.gettempdir()) / "pyspector_no_such_file.toml")
        self.assertEqual(cfg, DEFAULT_CONFIG)

    def test_none_path_returns_defaults(self):
        self.assertEqual(load_config(None), DEFAULT_CONFIG)

    def test_malformed_file_returns_defaults(self):
        path = self._write('this is = not valid toml [[[\n')
        cfg = load_config(path)
        self.assertEqual(cfg, DEFAULT_CONFIG)

    def test_empty_pyspector_section_returns_defaults(self):
        # A valid TOML file with no [tool.pyspector] table yields the defaults.
        path = self._write('[tool.other]\nfoo = "bar"\n')
        cfg = load_config(path)
        self.assertEqual(cfg, DEFAULT_CONFIG)

    def test_load_does_not_mutate_default_config(self):
        before = DEFAULT_CONFIG["exclude"][:]
        path = self._write('[tool.pyspector]\nexclude = ["x"]\n')
        load_config(path)
        self.assertEqual(DEFAULT_CONFIG["exclude"], before)


class TestDefaultConfig(unittest.TestCase):
    def test_shape(self):
        self.assertIn("exclude", DEFAULT_CONFIG)
        self.assertIn("severity", DEFAULT_CONFIG)
        self.assertIsInstance(DEFAULT_CONFIG["exclude"], list)
        self.assertEqual(DEFAULT_CONFIG["severity"], "LOW")

    def test_excludes_common_dirs(self):
        for d in (".venv", ".git", "__pycache__", "node_modules"):
            self.assertIn(d, DEFAULT_CONFIG["exclude"])


class TestGetDefaultRules(unittest.TestCase):
    def test_returns_rule_text(self):
        rules = get_default_rules()
        self.assertIsInstance(rules, str)
        self.assertTrue(rules.strip())

    def test_placeholder_sentinel_is_substituted(self):
        rules = get_default_rules()
        # After substitution the literal sentinel must be gone, replaced by the
        # shared placeholder regex declared at [defaults].exclude_pattern_placeholder.
        self.assertNotIn(_PLACEHOLDER_SENTINEL, rules)
        self.assertIn("PLACEHOLDER", rules)  # token from the shared regex value

    def test_ai_scan_appends_rules(self):
        base = get_default_rules(ai_scan=False)
        full = get_default_rules(ai_scan=True)
        self.assertGreater(len(full), len(base))


if __name__ == "__main__":
    unittest.main()
