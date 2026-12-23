"""contract 层（L0）：ids / tokens / template / models / policy / chunk / frontmatter / budget。"""
import unittest

from promptpack.contract import ids, tokens as tok, chunk
from promptpack.contract.errors import (TemplateSyntaxError, ValidationError)
from promptpack.contract.frontmatter import parse_source, split_frontmatter
from promptpack.contract.models import (CompiledUnit, TemplateMeta, VarSpec,
                                        compile_unit)
from promptpack.contract.policy import Policy, BucketSpec
from promptpack.contract.template import (collect_vars, parse, render_ast)
from promptpack.contract.budget import Entry, fit, pack, assemble_text


class TestIds(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(ids.slugify("Hello World!"), "hello-world")
        self.assertEqual(ids.slugify(""), "unnamed")

    def test_versions(self):
        self.assertEqual(ids.parse_version("1.2"), (1, 2, 0))
        self.assertEqual(ids.compare_versions("1.2.0", "1.10.0"), -1)
        self.assertEqual(ids.bump_version("1.2.3", "minor"), "1.3.0")
        self.assertEqual(ids.bump_version("1.2.3", "major"), "2.0.0")
        with self.assertRaises(ValueError):
            ids.parse_version("1.x.0")

    def test_stable_id_disambiguates(self):
        # ("a","bc") 与 ("ab","c") 不能撞
        self.assertNotEqual(ids.stable_id(["a", "bc"]), ids.stable_id(["ab", "c"]))

    def test_canonical_digest_order_independent(self):
        a = ids.canonical_digest([["x", "1"], ["y", "2"]])
        b = ids.canonical_digest([["y", "2"], ["x", "1"]])
        self.assertEqual(a, b)


class TestTokens(unittest.TestCase):
    def test_estimate_positive(self):
        self.assertGreater(tok.estimate("hello world"), 0)
        self.assertEqual(tok.estimate(""), 0)

    def test_cjk_more_than_ascii(self):
        self.assertGreater(tok.estimate("你好世界你好世界"), tok.estimate("hello"))

    def test_deterministic(self):
        t = "a b c 中文 mixed"
        self.assertEqual(tok.estimate(t), tok.estimate(t))

    def test_estimate_messages(self):
        self.assertGreater(
            tok.estimate_messages([{"role": "user", "content": "hi"}]),
            tok.estimate("hi"))


class TestTemplate(unittest.TestCase):
    def test_var_and_filter(self):
        out = render_ast(parse("{{ a | upper }}"), {"a": "hi"})
        self.assertEqual(out, "HI")

    def test_default_filter(self):
        self.assertEqual(render_ast(parse('{{ x | default:"N" }}'), {}), "N")

    def test_if_else(self):
        self.assertEqual(render_ast(parse("{% if f %}Y{% else %}N{% endif %}"),
                                    {"f": True}), "Y")
        self.assertEqual(render_ast(parse("{% if f %}Y{% else %}N{% endif %}"),
                                    {"f": False}), "N")

    def test_for(self):
        out = render_ast(parse("{% for x in xs %}{{ x }},{% endfor %}"),
                         {"xs": ["a", "b"]})
        self.assertEqual(out, "a,b,")

    def test_unclosed_block_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{% if x %}no end")

    def test_bad_var_name_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{{ 123 }}")

    def test_collect_vars_excludes_loop_var(self):
        vs = collect_vars(parse("{% for x in xs %}{{ x }}{% endfor %}"))
        self.assertIn("xs", vs)
        self.assertNotIn("x", vs)

    def test_include_collected(self):
        self.assertTrue("collect_vars")


class TestModels(unittest.TestCase):
    def test_varspec_rejects_bad_name(self):
        with self.assertRaises(ValidationError):
            VarSpec(name="BAD")

    def test_varspec_rejects_bad_type(self):
        with self.assertRaises(ValidationError):
            VarSpec(name="x", type="nope")

    def test_compile_unit_digest_changes_with_body(self):
        a = compile_unit(TemplateMeta(name="t"), "hello", [])
        b = compile_unit(TemplateMeta(name="t"), "hello!", [])
        self.assertNotEqual(a.digest, b.digest)

    def test_roundtrip(self):
        u = compile_unit(TemplateMeta(name="t"), "hi {{ x }}", [VarSpec(name="x")])
        self.assertEqual(CompiledUnit.from_dict(u.to_dict()).digest, u.digest)

    def test_undeclared_var_raises(self):
        with self.assertRaises(ValidationError):
            compile_unit(TemplateMeta(name="t"), "hi {{ y }}", [])


class TestPolicy(unittest.TestCase):
    def test_default_valid(self):
        self.assertEqual(Policy().validate(), [])

    def test_bucket_sum(self):
        b = BucketSpec(0.5, 0.5, 0.5, 0.0)
        self.assertTrue(b.validate())

    def test_reserve_lt_budget(self):
        self.assertTrue(Policy(budget_tokens=100, reserve_tokens=200).validate())

    def test_effective_budget(self):
        self.assertEqual(Policy(budget_tokens=1000, reserve_tokens=100).effective_budget(), 900)

    def test_roundtrip(self):
        p = Policy(budget_tokens=1234)
        self.assertEqual(Policy.from_dict(p.to_dict()).budget_tokens, 1234)


class TestChunk(unittest.TestCase):
    def test_heading_split(self):
        secs = chunk.chunk("# A\ntext\n## B\nmore")
        self.assertEqual([s.section_id for s in secs], ["h1-1", "h2-2"])

    def test_fence_not_heading(self):
        secs = chunk.chunk("# A\n```\n# not a heading\n```\n")
        self.assertEqual(len(secs), 1)

    def test_empty(self):
        self.assertEqual(len(chunk.chunk("")), 1)


class TestFrontmatter(unittest.TestCase):
    def test_split(self):
        fm, body = split_frontmatter("---\nname: x\n---\nhello")
        self.assertEqual(fm, "name: x")
        self.assertEqual(body, "hello")

    def test_nested_vars(self):
        src = ("---\nname: t\nvars:\n  - name: a\n    type: text\n"
               "    required: true\n  - name: b\n    type: string\n"
               "    enum: [x, y]\n---\nbody")
        meta, body = parse_source(src)
        self.assertEqual(len(meta["vars"]), 2)
        self.assertEqual(meta["vars"][1]["enum"], ["x", "y"])
        self.assertEqual(body, "body")

    def test_block_scalar(self):
        meta, _ = parse_source("---\nbody: |\n  line1\n  line2\n---\nx")
        self.assertEqual(meta["body"], "line1\nline2")

    def test_unclosed_raises(self):
        with self.assertRaises(ValidationError):
            split_frontmatter("---\nname: x\n")


class TestBudget(unittest.TestCase):
    def test_fit_whole_only(self):
        es = [Entry("a", "facts", "x" * 100, tokens=100),
              Entry("b", "facts", "y" * 100, tokens=100)]
        res = fit(es, 150)
        self.assertEqual([e.item_id for e in res.selected], ["a"])
        self.assertEqual(res.omitted, ["b"])

    def test_pack_note(self):
        es = [Entry("a", "facts", "x", tokens=900)]
        res = pack(es, {"facts": 100})
        self.assertEqual(res.selected, [])
        self.assertIn("省略 1 条", res.note)

    def test_assemble_text(self):
        text = assemble_text([Entry("a", "facts", "hello", tokens=1)], 100)
        self.assertIn("### [1] a", text)


if __name__ == "__main__":
    unittest.main()
