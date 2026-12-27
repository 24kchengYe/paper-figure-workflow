"""Offline checks. Run from the skill directory with python -m unittest discover -s tests."""
import base64
import io
import os
import unittest
from unittest.mock import Mock, patch

from PIL import Image
from scripts import figure_routes as routes
from scripts import generate_figure as image
from scripts.summarize_vlm_jsonl import summarize


class Rejected(Exception):
    def __init__(self, status_code, code):
        self.status_code = status_code
        self.code = code


class Routes(unittest.TestCase):
    @patch.dict(os.environ, {"FIGURE_A_CREDIT_USD": "10", "FIGURE_B_CREDIT_USD": "30",
                            "FIGURE_C_CREDIT_USD": "0"}, clear=True)
    def test_filter_and_priority(self):
        def catalog(name, models, timeout):
            return dict(profile=name, listed_models=models[:1] if name == "b" else models)
        with patch.object(routes, "_catalog", catalog):
            result = routes.preflight(["unknown", "a", "b", "c", "personal1", "personal"], ["img", "vlm"])
        self.assertEqual(result["candidates"]["img"], ["b", "a", "unknown", "personal"])
        self.assertEqual(result["candidates"]["vlm"], ["a", "unknown", "personal"])

    @patch.dict(os.environ, {"OPENAI_PERSONAL_API_KEY": "dummy"}, clear=True)
    def test_partial_profile_not_mixed(self):
        with patch.object(routes, "_personal_fields") as private:
            with self.assertRaisesRegex(ValueError, "incomplete_profile"):
                routes.load_profile("personal")
            private.assert_not_called()

    def test_quota_then_success(self):
        send = Mock(side_effect=[Rejected(429, "insufficient_quota"), b"ok"])
        result = image.first_success(["a", "b", "c"], send, Mock())
        self.assertEqual(result, b"ok")
        self.assertEqual([call.args[0] for call in send.call_args_list], ["a", "b"])

    def test_no_ambiguous_resubmission(self):
        for error in [TimeoutError(), ConnectionError(), Rejected(500, None),
                      Rejected(403, "forbidden"), Rejected(400, "content_policy_violation"),
                      Rejected(429, None), ValueError()]:
            send = Mock(side_effect=error)
            self.assertIsNone(image.first_success(["a", "b"], send, Mock()))
            send.assert_called_once_with("a")

    def test_edit_and_generation(self):
        buff = io.BytesIO()
        Image.new("RGB", (1, 1)).save(buff, format="PNG")
        blob = buff.getvalue()
        reply = Mock(data=[Mock(b64_json=base64.b64encode(blob).decode())])
        references = [("structure.png", blob), ("style.png", blob)]
        def check_order(**kwargs):
            self.assertEqual([(f.name, f.read()) for f in kwargs["image"]], references)
            return reply
        with (patch.object(image, "OpenAI") as sdk, patch.object(image, "httpx") as _,
              patch.object(image, "load_profile", return_value=("dummy", "https://example.invalid"))):
            calls = sdk.return_value.__enter__.return_value.images
            calls.edit.side_effect = check_order
            calls.generate.return_value = reply
            self.assertEqual(image.request("a", {}, references), blob)
            calls.edit.assert_called_once()
            calls.generate.assert_not_called()
            self.assertEqual(image.request("b", {}, []), blob)
            calls.generate.assert_called_once_with()
            self.assertEqual(sdk.call_args.kwargs["max_retries"], 0)

    def test_pairwise_flags(self):
        rows = [dict(status="success", mode="pairwise", presentation={"candidate_display": "B"},
                     result={"winner": "A", "hard_failures": {"A": x, "B": []}})
                for x in ([], ["omission"])]
        stats = summarize(rows)["pairwise"]["FigureBench"]
        self.assertEqual(stats["any_hard_failure_rate"], .5)
        self.assertEqual(stats["candidate_hard_failure_rate"], 0)


if __name__ == "__main__":
    unittest.main()
