"""registry（L3）：loader / graph / registry。"""
import os
import shutil
import tempfile
import unittest

from promptpack.contract.errors import ValidationError
from promptpack.persistence.paths import Workspace
from promptpack.registry.graph import ReferenceGraph
from promptpack.registry.loader import discover, load_unit
from promptpack.registry.registry import Registry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "pack")


def _tmp(name):
    d = os.path.join(tempfile.gettempdir(), "pp_reg_" + name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    return d


class TestLoader(unittest.TestCase):
    def test_discover(self):
        files = discover(PACK)
        self.assertGreaterEqual(len(files), 6)

    def test_load_unit(self):
        u = load_unit(os.path.join(PACK, "code-review.prompt.md"))
        self.assertEqual(u.meta.name, "code-review")
        self.assertEqual(u.meta.version, "1.0.0")

    def test_auto_vars(self):
        d = _tmp("autovars")
        open(os.path.join(d, "t.prompt.md"), "w", encoding="utf-8").write(
            "---\nname: t\n---\nhi {{ foo }}")
        u = load_unit(os.path.join(d, "t.prompt.md"))
        self.assertIn("foo", [v.name for v in u.vars])


class TestGraph(unittest.TestCase):
    def _g(self, units):
        return ReferenceGraph.from_units(units)

    def test_impact(self):
        reg = Registry(PACK)
        reg.load(refresh=True)
        g = reg.graph()
        self.assertIn("report-author", g.dependents("style-guide"))

    def test_no_cycles(self):
        reg = Registry(PACK)
        reg.load(refresh=True)
        self.assertEqual(reg.graph().find_cycles(), [])

    def test_cycle_detected(self):
        from promptpack.contract.models import TemplateMeta, compile_unit
        a = compile_unit(TemplateMeta(name="a"), '{% include "b" %}', [])
        b = compile_unit(TemplateMeta(name="b"), '{% include "a" %}', [])
        cyc = ReferenceGraph.from_units([a, b]).find_cycles()
        self.assertTrue(cyc)

    def test_missing_ref(self):
        from promptpack.contract.models import TemplateMeta, compile_unit
        a = compile_unit(TemplateMeta(name="a"), '{% include "nope" %}', [])
        issues = ReferenceGraph.from_units([a]).validate()
        self.assertTrue(any("nope" in i for i in issues))

    def test_topo_order(self):
        g = ReferenceGraph()
        g._deps = {"a": set(), "b": {"a"}}
        self.assertEqual(g.topological_order(), ["a", "b"])


class TestRegistry(unittest.TestCase):
    def test_validate_clean(self):
        reg = Registry(PACK)
        self.assertEqual(reg.validate(), [])

    def test_get_by_name(self):
        reg = Registry(PACK)
        u = reg.get("code-review")
        self.assertEqual(u.meta.name, "code-review")

    def test_get_missing_raises(self):
        reg = Registry(PACK)
        with self.assertRaises(KeyError):
            reg.get("no-such")

    def test_build_manifest(self):
        d = _tmp("build")
        shutil.copytree(PACK, os.path.join(d, "pack"))
        reg = Registry(os.path.join(d, "pack"))
        m = reg.build()
        self.assertGreaterEqual(m["count"], 6)
        self.assertTrue(os.path.isfile(reg.ws.manifest_path))

    def test_build_id_prev_recorded(self):
        d = _tmp("build2")
        shutil.copytree(PACK, os.path.join(d, "pack"))
        reg = Registry(os.path.join(d, "pack"))
        m1 = reg.build()
        p = os.path.join(d, "pack", "summarize.prompt.md")
        s = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(s.replace("3 条要点", "4 条要点"))
        reg2 = Registry(os.path.join(d, "pack"))
        m2 = reg2.build()
        self.assertEqual(m2.get("prev_build_id"), m1["build_id"])

    def test_object_store_per_digest(self):
        d = _tmp("objs")
        shutil.copytree(PACK, os.path.join(d, "pack"))
        reg = Registry(os.path.join(d, "pack"))
        reg.build()
        self.assertGreaterEqual(len(reg.store.list_digests()), 6)


if __name__ == "__main__":
    unittest.main()
