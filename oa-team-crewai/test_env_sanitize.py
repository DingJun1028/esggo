#!/usr/bin/env python3
"""env_sanitize 回歸測試（issue #904）：python3 -m unittest test_env_sanitize"""
import unittest

from env_sanitize import clean_credential, sanitize_credentials


class CleanCredentialTest(unittest.TestCase):
    def test_strips_leading_bom(self):
        self.assertEqual(clean_credential("\ufeffsk-proj-abc"), "sk-proj-abc")

    def test_strips_whitespace_and_bom(self):
        self.assertEqual(clean_credential("  \ufeffgsk_abc\n"), "gsk_abc")

    def test_keeps_clean_value_untouched(self):
        self.assertEqual(clean_credential("sk-proj-abc"), "sk-proj-abc")


class SanitizeCredentialsTest(unittest.TestCase):
    def test_bom_key_becomes_ascii_header_safe(self):
        env = {"OPENAI_API_KEY": "\ufeff" + "k" * 164}
        changed = sanitize_credentials(env)
        self.assertEqual(changed, ["OPENAI_API_KEY"])
        self.assertEqual(len(env["OPENAI_API_KEY"]), 164)
        # Authorization header 編碼不再拋 UnicodeEncodeError
        f"Bearer {env['OPENAI_API_KEY']}".encode("ascii")

    def test_clean_env_unchanged(self):
        env = {"GROQ_API_KEY": "gsk_abc"}
        self.assertEqual(sanitize_credentials(env), [])
        self.assertEqual(env["GROQ_API_KEY"], "gsk_abc")

    def test_bom_only_value_removed(self):
        env = {"OPENAI_API_KEY": "\ufeff "}
        self.assertEqual(sanitize_credentials(env), ["OPENAI_API_KEY"])
        self.assertNotIn("OPENAI_API_KEY", env)

    def test_non_ascii_raises_without_leaking_value(self):
        env = {"OPENAI_API_KEY": "sk-秘密"}
        with self.assertRaises(ValueError) as ctx:
            sanitize_credentials(env)
        self.assertIn("OPENAI_API_KEY", str(ctx.exception))
        self.assertNotIn("秘密", str(ctx.exception))

    def test_missing_names_skipped(self):
        self.assertEqual(sanitize_credentials({}), [])


if __name__ == "__main__":
    unittest.main()


class ClassifyTest(unittest.TestCase):
    def test_categories(self):
        from env_sanitize import classify_llm_error, credential_report
        self.assertIn("auth-401", classify_llm_error(Exception("Error code: 401 Invalid API Key")))
        self.assertIn("rate-limit-429", classify_llm_error(Exception("429 rate_limit_exceeded")))
        self.assertIn("model-404", classify_llm_error(Exception("404 model_not_found")))
        self.assertIn("bom-encoding", classify_llm_error(UnicodeEncodeError("ascii", "x", 0, 1, "y")))
        self.assertEqual(credential_report({"GROQ_API_KEY": "gsk_x"})["GROQ_API_KEY"], 5)
        self.assertEqual(credential_report({})["OPENAI_API_KEY"], 0)


class CacheBreakpointTest(unittest.TestCase):
    def test_strip_removes_key_without_mutating(self):
        from env_sanitize import strip_cache_breakpoint
        msgs = [{"role": "system", "content": "x", "cache_breakpoint": True},
                {"role": "user", "content": "y"}]
        out = strip_cache_breakpoint(msgs)
        self.assertNotIn("cache_breakpoint", out[0])
        self.assertIn("cache_breakpoint", msgs[0])
        self.assertEqual(out[1], msgs[1])

    def test_strip_passthrough_non_list(self):
        from env_sanitize import strip_cache_breakpoint
        self.assertEqual(strip_cache_breakpoint("hi"), "hi")
