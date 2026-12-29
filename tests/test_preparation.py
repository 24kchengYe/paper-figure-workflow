"""Exercise both review steps and the image CLI entirely in memory."""
import io
import json
import sys
import unittest
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from scripts import generate_figure as generate
from scripts import prepare_figure as prep


def png(color):
    stream = io.BytesIO()
    Image.new("RGB", (2, 2), color).save(stream, format="PNG")
    return stream.getvalue()


class Preparation(unittest.TestCase):
    def setUp(self):
        self.files = {
            "brief.md": b"Compare sensors",
            "prompt.txt": b"Use shared axes",
            "reference.png": png("blue"),
            "axis.png": png("red"),
            "checks.txt": b"Check units locally",
        }
        self.result = png("green")
        self.plan = dict(
            figure_id="sensors-v1", family="line chart", goal="Compare stations",
            evidence="Sensor table", reference_plan="Shared axes", asset_plan="Axis labels",
            enough_when="All units verified", profiles=["alpha", "beta"],
            model="image-test", size="1536x1024", quality="high",
        )
        self.plan.update(scope="shared", library_search="search.json",
                         search_checksum="fixture", library_gaps="axis labels")
        self.items = [
            dict(id="R", role="structure", path="reference.png", order=1,
                 source="Layout example", borrow="Axes", exclude="Values"),
            dict(id="A", role="asset", path="axis.png", order=2,
                 source="Axis example", borrow="Units", exclude="Station names"),
        ]
        self.packet = dict(
            direction="direction.json", direction_approval=prep.token(self.plan),
            brief="brief.md", prompt="prompt.txt", coverage="Units and axes checked",
            blocking_gaps=[], inputs=self.items,
        )
        stack = ExitStack()
        self.addCleanup(stack.close)
        mock = stack.enter_context
        self.scope = mock(patch.object(prep.library, "enforce", return_value=("shared", dict(
            blocked_sha256=[], blocked_titles=[], blocked_sources=[], excluded_roots=[]))))
        mock(patch.object(Path, "open", lambda path, *a, **kw: self.open_file(path, *a, **kw)))
        mock(patch.object(Path, "resolve", lambda path: path.absolute()))
        mock(patch.object(Path, "exists", lambda path: path.name in self.files))
        mock(patch.object(Path, "is_file", lambda path: path.name in self.files))
        mock(patch.object(Path, "stat", lambda path: SimpleNamespace(st_size=len(self.files[path.name]))))
        mock(patch.object(Path, "mkdir"))
        self.catalog = mock(patch.object(generate, "preflight", return_value={
            "results": [], "candidates": {"image-test": ["beta", "alpha"]},
        }))
        self.send = mock(patch.object(generate, "request", return_value=self.result))

    @contextmanager
    def open_file(self, path, mode="r", encoding=None, **kwargs):
        name = path.name
        if mode in ("r", "rb"):
            data = self.files[name]
            with io.BytesIO(data) if mode == "rb" else io.StringIO(data.decode(encoding)) as stream:
                yield stream
            return
        self.assertIn(mode, ("x", "xb"))
        if name in self.files:
            raise FileExistsError(name)
        with io.BytesIO() if mode == "xb" else io.StringIO() as stream:
            yield stream
            data = stream.getvalue()
            self.files[name] = data if mode == "xb" else data.encode(encoding)

    def freeze(self):
        self.files["direction.json"] = json.dumps(self.plan).encode()
        self.files["packet.json"] = json.dumps(self.packet).encode()

    def prepare(self):
        self.freeze()
        return prep.prepare(Path("packet.json"))

    def cli(self, module, *args):
        self.freeze()
        with (patch.object(sys, "argv", ["test", *args]),
              redirect_stdout(io.StringIO()) as output):
            code = module.main()
        return code, output.getvalue()

    def generate(self, *args):
        return self.cli(generate, "--packet", "packet.json", "--output", "out.png", *args)

    def rejected(self, *args):
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as failure:
            self.generate("--execute", *args)
        self.assertEqual(failure.exception.code, 2)
        self.catalog.assert_not_called()
        self.send.assert_not_called()
        self.assertNotIn("out.png", self.files)
        self.assertNotIn("out.attempts.jsonl", self.files)
        return err.getvalue()

    def test_unlisted_benchmark_input_stops_before_api(self):
        self.scope.return_value = ("benchmark", {prep.digest(self.files["reference.png"])})
        self.assertIn("frozen allowlist", self.rejected("--approved-review", "test"))

    def test_stale_direction(self):
        self.plan["goal"] = "New goal"
        with self.assertRaisesRegex(ValueError, "current direction"):
            self.prepare()

    def test_blocking_gaps(self):
        self.packet["blocking_gaps"] = ["Unknown units"]
        with self.assertRaisesRegex(ValueError, "blocking gaps"):
            self.prepare()

    def test_both_roles_required(self):
        for item in self.items:
            with self.subTest(only=item["role"]), self.assertRaisesRegex(ValueError, "distinct"):
                self.packet["inputs"] = [dict(item, order=1)]
                self.prepare()

    def test_missing_file_or_nonvisual_reference(self):
        self.items[0]["path"] = "absent.png"
        with self.assertRaisesRegex(ValueError, "Missing or empty"):
            self.prepare()
        self.items[0].update(path="checks.txt", order=None, local_use="Read locally")
        with self.assertRaisesRegex(ValueError, "visual reference"):
            self.prepare()

    def test_duplicate_id_or_bytes(self):
        self.items[1]["id"] = "R"
        with self.assertRaisesRegex(ValueError, "distinct IDs"):
            self.prepare()
        self.items[1]["id"] = "A"
        self.files["axis.png"] = self.files["reference.png"]
        with self.assertRaisesRegex(ValueError, "Duplicate file"):
            self.prepare()

    def test_order_is_explicit_consecutive_and_integer(self):
        for index, value in [(0, True), (0, 0), (1, 1), (1, 3), (1, "2")]:
            with self.subTest(index=index, value=value), self.assertRaisesRegex(ValueError, "order"):
                self.items[0]["order"], self.items[1]["order"] = 1, 2
                self.items[index]["order"] = value
                self.prepare()
        self.items[1].pop("order")
        with self.assertRaisesRegex(ValueError, "explicit image order"):
            self.prepare()

    def test_local_only_requires_reasons_and_sends_no_images(self):
        for item in self.items:
            item["order"] = None
        with self.assertRaisesRegex(ValueError, "local item"):
            self.prepare()
        for item in self.items:
            item["local_use"] = "Check visually"
        with self.assertRaisesRegex(ValueError, "all files local"):
            self.prepare()
        self.packet["local_only_reason"] = "Private references"
        _, proof, _, inputs, _ = self.prepare()
        self.assertEqual(inputs, [])
        code, output = self.generate("--execute", "--approved-review", proof["review_id"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.splitlines()[0])["operation"], "images.generate")
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[2], [])

    def test_preflight_alone_does_not_submit(self):
        code, _ = self.generate()
        self.assertEqual(code, 0)
        self.catalog.assert_called_once_with(["alpha", "beta"], ["image-test"])
        self.send.assert_not_called()
        self.assertNotIn("out.attempts.jsonl", self.files)
        self.assertNotIn("out.png", self.files)

    def test_execute_needs_matching_review(self):
        self.assertIn("second confirmation", self.rejected())
        self.assertIn("Review ID mismatch", self.rejected("--approved-review", "wrong"))

    def test_review_covers_prompt_brief_sent_and_local_files(self):
        self.items.append(dict(id="C", role="content", path="checks.txt", order=None,
                               source="Table", borrow="Units", exclude="Values", local_use="Verify"))
        review = self.prepare()[1]["review_id"]
        for name in ("prompt.txt", "brief.md", "reference.png", "axis.png", "checks.txt"):
            changed = self.result if name.endswith(".png") else b"Modified"
            with self.subTest(name=name), patch.dict(self.files, {name: changed}):
                self.assertIn("Review ID mismatch", self.rejected("--approved-review", review))

    def test_reviewed_edit_preserves_order_and_receipt(self):
        _, text = self.cli(prep, "--direction", "direction.json")
        self.packet["direction_approval"] = json.loads(text)["direction_id"]
        _, text = self.cli(prep, "--packet", "packet.json", "--preview", "review.md")
        proof = json.loads(text)
        self.assertIn(b"reference.png", self.files["review.md"])
        self.assertIn(b"axis.png", self.files["review.md"])
        for k in ("goal", "evidence", "reference_plan", "asset_plan", "enough_when"):
            self.assertIn(self.plan[k].encode(), self.files["review.md"])
        code, output = self.generate("--execute", "--approved-review", proof["review_id"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.splitlines()[0])["operation"], "images.edit")
        names = ["reference.png", "axis.png"]
        self.send.assert_called_once_with(
            "beta", dict(model="image-test", prompt="Use shared axes", size="1536x1024",
                         quality="high", output_format="png", n=1),
            [(name, self.files[name]) for name in names],
        )
        self.assertEqual(self.files["out.png"], self.result)
        logs = [json.loads(line) for line in self.files["out.attempts.jsonl"].splitlines()]
        self.assertEqual([r["status"] for r in logs], ["prepared", "started", "received", "saved"])
        self.assertEqual(logs[0]["preparation"]["review_id"], proof["review_id"])
        self.assertEqual(logs[0]["ordered_image_sha256"], [prep.digest(self.files[n]) for n in names])
        self.assertEqual(logs[-1]["output_sha256"], prep.digest(self.result))


if __name__ == "__main__":
    unittest.main()
