"""render（L4）：validate / expand / renderer。"""
import json
import os
import unittest

from promptpack.contract.errors import RenderError, VariableError
from promptpack.registry.registry import Registry
from promptpack.render import validate as vld
from promptpack.render.expand import expand_includes
from promptpack.render.renderer import render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "pack")


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = Registry(PACK)
        cls.reg.load(refresh=True)


class TestValidate(_Base):
    def test_missing_required(self):
        u = self.reg.get("triage")
        with self.assertRaises(VariableError) as cm:
            vld.validate(u, {})
        self.assertIn("ticket", str(cm.exception))

    def test_default_applied(self):
        u = self.reg.get("triage")
        vals, _ = vld.validate(u, {"ticket": "x"})
        self.assertEqual(vals["queues"], ["billing", "tech", "account", "other"])

    def test_enum_rejected(self):
        u = self.reg.get("code-review")
        with self.assertRaises(VariableError):
            vld.validate(u, {"language": "cpp", "diff": "x"})

    def test_type_mismatch(self):
        u = self.reg.get("code-review")
        with self.assertRaises(VariableError):
            vld.validate(u, {"language": "python", "diff": "x", "checklist": "nope"})

    def test_missing_report(self):
        u = self.reg.get("summarize")
        self.assertEqual(set(vld.missing_report(u, {})), {"title", "content"})

    def test_coerce_number_and_bool(self):
        from promptpack.contract.models import VarSpec
        self.assertEqual(vld.coerce("2.5", VarSpec(name="n", type="number")), 2.5)
        self.assertIs(vld.coerce("true", VarSpec(name="b", type="boolean")), True)


class TestExpand(_Base):
    def test_include_expands(self):
        u = self.reg.get("report-author")
        text = expand_includes(u, self.reg.get)
        self.assertIn("百分比统一保留 1 位小数", text)

    def test_cycle_raises(self):
        from promptpack.contract.models import TemplateMeta, compile_unit
        a = compile_unit(TemplateMeta(name="a"), '{% include "b" %}', [])
        b = compile_unit(TemplateMeta(name="b"), '{% include "a" %}', [])
        with self.assertRaises(Exception):
            expand_includes(a, lambda n: {"a": a, "b": b}[n])

    def test_missing_target_raises(self):
        from promptpack.contract.models import TemplateMeta, compile_unit
        a = compile_unit(TemplateMeta(name="a"), '{% include "nope" %}', [])
        with self.assertRaises(Exception):
            expand_includes(a, lambda n: (_ for _ in ()).throw(KeyError(n)))


class TestRenderer(_Base):
    def test_text_render(self):
        rp = render(self.reg.get("triage"), {"ticket": "扣费"})
        self.assertIn("扣费", rp.text)
        self.assertGreater(rp.tokens, 0)

    def test_chat_render(self):
        rp = render(self.reg.get("triage"), {"ticket": "x"}, fmt="chat")
        msgs = json.loads(rp.text)["messages"]
        self.assertGreaterEqual(len(msgs), 2)

    def test_json_render(self):
        rp = render(self.reg.get("triage"), {"ticket": "x"}, fmt="json")
        obj = json.loads(rp.text)
        self.assertIn("sections", obj)

    def test_include_needs_loader(self):
        with self.assertRaises(RenderError):
            render(self.reg.get("report-author"), {"topic": "t", "notes": "n"})

    def test_include_with_loader(self):
        rp = render(self.reg.get("report-author"), {"topic": "t", "notes": "n"},
                    loader=self.reg.get)
        self.assertIn("写作规范", rp.text)

    def test_unknown_format(self):
        with self.assertRaises(RenderError):
            render(self.reg.get("triage"), {"ticket": "x"}, fmt="xml")


if __name__ == "__main__":
    unittest.main()
