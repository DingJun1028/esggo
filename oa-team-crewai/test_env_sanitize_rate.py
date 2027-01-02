import unittest

import env_sanitize_rate as rate


class _Clock:
    """可控時鐘：sleep 直接推進時間，測試不真的等。"""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


class BudgetTest(unittest.TestCase):
    def test_default_budget(self):
        self.assertEqual(rate.resolve_tpm_budget({}), 7200)

    def test_env_override(self):
        self.assertEqual(rate.resolve_tpm_budget({"OA_TPM_BUDGET": "1000"}), 1000)

    def test_invalid_budget_raises(self):
        with self.assertRaises(ValueError):
            rate.resolve_tpm_budget({"OA_TPM_BUDGET": "many"})
        with self.assertRaises(ValueError):
            rate.resolve_tpm_budget({"OA_TPM_BUDGET": "-5"})


class EstimateTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(rate.estimate_tokens([], 0), 32)

    def test_includes_max_tokens(self):
        self.assertGreaterEqual(rate.estimate_tokens([{"content": "hi"}], 900), 900)

    def test_multimodal_content(self):
        msgs = [{"role": "user", "content": [{"type": "text", "text": "x" * 100}]}]
        self.assertGreater(rate.estimate_tokens(msgs, 0), 32)


class ThrottleTest(unittest.TestCase):
    def test_under_budget_no_wait(self):
        c = _Clock()
        th = rate.TokenWindowThrottle(1000, 60.0, clock=c, sleeper=c.sleep)
        self.assertEqual(th.wait(400), 0.0)
        self.assertEqual(th.wait(400), 0.0)
        self.assertEqual(c.t, 0.0)

    def test_over_budget_waits_for_window(self):
        c = _Clock()
        th = rate.TokenWindowThrottle(1000, 60.0, clock=c, sleeper=c.sleep)
        th.wait(600)
        waited = th.wait(600)
        self.assertGreater(waited, 0.0)
        self.assertGreaterEqual(c.t, 59.0)

    def test_window_expiry_frees_budget(self):
        c = _Clock()
        th = rate.TokenWindowThrottle(1000, 60.0, clock=c, sleeper=c.sleep)
        th.wait(900)
        c.t += 61.0  # 時間過了視窗，額度歸零
        self.assertEqual(th.wait(900), 0.0)

    def test_single_request_over_budget_still_allowed(self):
        # 單筆超過整個預算時不能無限等待：放行並記帳，交由上游 429 處理
        c = _Clock()
        th = rate.TokenWindowThrottle(1000, 60.0, clock=c, sleeper=c.sleep)
        self.assertEqual(th.wait(5000), 0.0)


if __name__ == "__main__":
    unittest.main()