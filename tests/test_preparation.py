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
        self.files["task.txt"] = b"Both stations use shared axes."
        self.ledger = dict(
            family="chart", question="Can the values be compared?",
            sources={"T": dict(path="task.txt", sha256=prep.digest(self.files["task.txt"]))},
            items=[dict(id="axes", level="exact", value="shared axes", status="verified",
                        reason="Avoid a misleading comparison", instruction="Use shared axes",
                        evidence=[dict(source="T", quote="use shared axes.")])])
        self.files["ledger.json"] = json.dumps(self.ledger).encode()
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
            brief="brief.md", prompt="prompt.txt", content_ledger="ledger.json", coverage="Units and axes checked",
            blocking_gaps=[], inputs=self.items,
        )
        stack = ExitStack()
        self.addCleanup(stack.close)
        mock = stack.enter_context
        self.original_enforce = prep.library.enforce
        self.scope = mock(patch.object(prep.library, "enforce", return_value=("shared", dict(
            blocked_sha256=[], blocked_titles=[], blocked_sources=[], excluded_roots=[]))))
        mock(patch.object(Path, "open", lambda path, *a, **kw: self.open_file(path, *a, **kw)))
        mock(patch.object(Path, "resolve", lambda path, **kw: path.absolute()))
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

    def test_field_direction_required_but_old_packet_still_works(self):
        self.scope.return_value[1]["field_catalogue"] = True
        self.freeze()
        with self.assertRaisesRegex(ValueError, "field_plan"):
            prep.direction(Path("direction.json"))
        self.assertEqual(self.prepare()[1]["direction_id"], self.packet["direction_approval"])
        self.send.assert_not_called()

    def test_field_placement_shown_and_bound_to_approval(self):
        self.scope.return_value[1]["field_catalogue"] = True
        self.plan["field_plan"] = dict(
            action="existing", field="城市感知", field_group="城市", reason="跟踪城市热环境",
            searched_fields=["城市感知", "图表设计"], tags=["街区温度"], borrow_fields=["图表设计"],
        )
        row = dict(field="城市感知", docs=5, checked=10, assets=2)
        self.scope.return_value[1]["field_proposal"] = dict(
            field_plan_id="checked-id", field_description="研究城市状态感知", compared=[row])
        _, output = self.cli(prep, "--direction", "direction.json", "--preview", "first.md")
        review = json.loads(output)
        self.assertEqual(self.files["first.md"].decode(), review["field_review"])
        self.assertEqual(review["field_plan_id"], "checked-id")
        self.assertIn("研究城市状态感知", review["field_review"])
        self.assertIn("5 篇文献 · 10 张参考图 · 2 件素材", review["field_review"])
        row["assets"] = 3
        _, output = self.cli(prep, "--direction", "direction.json")
        self.assertEqual(review["direction_id"], json.loads(output)["direction_id"])
        self.packet["direction_approval"] = review["direction_id"]
        _, _, _, _, second = self.prepare()
        for detail in ("城市 → 城市感知", "街区温度", "图表设计", "跟踪城市热环境"):
            self.assertIn(detail, review["field_review"])
            self.assertIn(detail, second)
        self.plan["field_plan"]["borrow_fields"] = []
        with self.assertRaisesRegex(ValueError, "current direction"):
            self.prepare()
        self.send.assert_not_called()

    def test_new_class_explicit_first_confirmation(self):
        for action in ("new_field", "new_group"):
            with self.subTest(action=action):
                self.plan["field_plan"] = dict(
                    action=action, field="城市气候", field_group="城市", reason="关注热岛演变",
                    field_description="研究城市气候变化", searched_fields=["城市感知"],
                    tags=["热岛"], borrow_fields=[])
                _, output = self.cli(prep, "--direction", "direction.json")
                review = json.loads(output)
                self.assertIn("是否同意新增", review["field_review"])
                self.assertIn("研究城市气候变化", review["field_review"])
                self.assertIn("城市 → 城市气候", review["field_review"])
        self.send.assert_not_called()

    def test_benchmark_skips_field_catalogue(self):
        self.scope.side_effect = self.original_enforce
        allowed = json.dumps(dict(role="reference", sha256="1" * 64)).encode()
        self.files["frozen.jsonl"] = allowed
        self.plan.update(scope="benchmark", allowlist="frozen.jsonl", allowlist_sha256=prep.digest(allowed))
        self.plan.pop("library_gaps")
        with patch.object(prep.library, "home", side_effect=AssertionError):
            _, output = self.cli(prep, "--direction", "direction.json")
        self.assertIn("仅限冻结清单", json.loads(output)["field_review"])
        self.send.assert_not_called()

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
            changed = self.result if name.endswith(".png") else self.files[name] + b" Modified"
            with self.subTest(name=name), patch.dict(self.files, {name: changed}):
                self.assertIn("Review ID mismatch", self.rejected("--approved-review", review))

    def test_prompt_omission_stops_before_api(self):
        self.files["prompt.txt"] = b"Use separate axes"
        self.assertIn("required instruction", self.rejected("--approved-review", "old"))

    def test_old_packet_needs_a_ledger(self):
        self.packet.pop("content_ledger")
        self.assertIn("content_ledger", self.rejected("--approved-review", "old"))

    def test_change_source_or_ledger_invalidates_review(self):
        _, proof, _, _, preview = self.prepare()
        self.assertIn("提示词第 1 行", preview)
        self.assertEqual(proof["content_check"]["total"], 1)
        self.files["task.txt"] += b" Same units."
        self.assertIn("SHA256 mismatch", self.rejected("--approved-review", proof["review_id"]))
        self.ledger["sources"]["T"]["sha256"] = prep.digest(self.files["task.txt"])
        self.files["ledger.json"] = json.dumps(self.ledger).encode()
        self.assertIn("Review ID mismatch", self.rejected("--approved-review", proof["review_id"]))

    def test_benchmark_separates_task_and_reference_hashes(self):
        self.scope.return_value = ("benchmark", {prep.digest(v) for v in self.files.values()})
        self.assertIn("task_sha256", self.rejected("--approved-review", "old"))
        self.plan["task_sha256"] = [prep.digest(self.files["task.txt"])]
        self.packet["direction_approval"] = prep.token(self.plan)
        self.assertEqual(self.prepare()[1]["content_check"]["covered"], 1)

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
