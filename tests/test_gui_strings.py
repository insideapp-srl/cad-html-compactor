import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compact_html import ERROR_CODES  # noqa: E402
from compact_html_gui import LANG_ENV, STRINGS, system_language  # noqa: E402


class GuiStringsTest(unittest.TestCase):
    def test_languages_have_the_same_keys(self):
        self.assertEqual(set(STRINGS["en"]), set(STRINGS["it"]))

    def test_every_error_code_is_translated(self):
        for lang, table in STRINGS.items():
            for code in ERROR_CODES:
                self.assertIn(f"err_{code}", table, f"{lang}: missing err_{code}")

    def test_language_override(self):
        old = os.environ.get(LANG_ENV)
        try:
            os.environ[LANG_ENV] = "it"
            self.assertEqual(system_language(), "it")
            os.environ[LANG_ENV] = "en"
            self.assertEqual(system_language(), "en")
        finally:
            if old is None:
                os.environ.pop(LANG_ENV, None)
            else:
                os.environ[LANG_ENV] = old


if __name__ == "__main__":
    unittest.main()
