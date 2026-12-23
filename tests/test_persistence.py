"""persistence（L2）：store / ledger / manifest / snapshot。"""
import json
import os
import shutil
import tempfile
import unittest

from promptpack.contract.errors import LedgerError, StoreError
from promptpack.persistence.ledger import Ledger
from promptpack.persistence.manifest import (build_manifest, diff_manifests,
                                             make_build_id)
from promptpack.persistence.paths import Workspace
from promptpack.persistence.snapshot import structured_diff
from promptpack.persistence.store import ObjectStore


def _ws(name):
    d = os.path.join(tempfile.gettempdir(), "pp_test_" + name)
    shutil.rmtree(d, ignore_errors=True)
    return Workspace(d)


class TestStore(unittest.TestCase):
    def test_put_get_roundtrip(self):
        ws = _ws("store1")
        ws.ensure()
        st = ObjectStore(ws)
        d = st.put_text("hello 世界")
        self.assertEqual(st.get_text(d), "hello 世界")

    def test_tamper_detected(self):
        ws = _ws("store2")
        ws.ensure()
        st = ObjectStore(ws)
        d = st.put_text("original")
        with open(ws.object_path(d), "wb") as f:
            f.write(b"tampered")
        with self.assertRaises(StoreError):
            st.get(d)

    def test_put_json_roundtrip(self):
        ws = _ws("store3")
        ws.ensure()
        st = ObjectStore(ws)
        d = st.put_json({"a": 1})
        self.assertEqual(st.get_json(d), {"a": 1})

    def test_missing_object_raises(self):
        ws = _ws("store4")
        ws.ensure()
        st = ObjectStore(ws)
        with self.assertRaises(StoreError):
            st.get("0" * 64)

    def test_verify_all(self):
        ws = _ws("store5")
        ws.ensure()
        st = ObjectStore(ws)
        st.put_text("x")
        self.assertTrue(st.verify_all()["ok"])


class TestLedger(unittest.TestCase):
    def test_chain_verify(self):
        ws = _ws("ledger1")
        led = Ledger(ws)
        led.append("build", "x", "d", 10, "ALLOW")
        led.append("render", "x", "d", 10, "ALLOW")
        self.assertEqual(led.verify()["count"], 2)

    def test_tamper_breaks_chain(self):
        ws = _ws("ledger2")
        led = Ledger(ws)
        led.append("build", "x", "d", 10, "ALLOW")
        lines = open(led.path, encoding="utf-8").read().splitlines()
        e = json.loads(lines[0])
        e["tokens"] = 999
        lines[0] = json.dumps(e, ensure_ascii=False, sort_keys=True)
        open(led.path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        with self.assertRaises(LedgerError):
            led.verify()

    def test_summary(self):
        ws = _ws("ledger3")
        led = Ledger(ws)
        led.append("build", "a", "d", 5, "ALLOW")
        s = led.summarize()
        self.assertEqual(s["entries"], 1)
        self.assertEqual(s["by_kind"]["build"], 1)


class TestManifest(unittest.TestCase):
    def test_build_id_idempotent(self):
        e = [{"name": "a", "digest": "1"}, {"name": "b", "digest": "2"}]
        self.assertEqual(make_build_id(e), make_build_id(list(reversed(e))))

    def test_diff(self):
        old = {"entries": [{"name": "a", "digest": "1"}, {"name": "b", "digest": "2"}]}
        new = {"entries": [{"name": "a", "digest": "1"}, {"name": "b", "digest": "9"}]}
        d = diff_manifests(old, new)
        self.assertEqual(d["changed"], ["b"])
        self.assertFalse(d["is_same"])


class TestSnapshot(unittest.TestCase):
    def test_structured_diff_body(self):
        old = {"meta": {"name": "x"}, "body": "a", "vars": [],
               "referenced": [], "format": "text", "tokens": 1}
        d = structured_diff(old, dict(old, body="b"))
        self.assertIn("body", d["changed_fields"])

    def test_whitespace_only_not_significant(self):
        old = {"meta": {"name": "x"}, "body": "a\n\nb", "vars": [],
               "referenced": [], "format": "text", "tokens": 1}
        d = structured_diff(old, dict(old, body="a b"))
        self.assertTrue(d["whitespace_only"])
        self.assertFalse(d["significant"])


if __name__ == "__main__":
    unittest.main()
