#!/usr/bin/env python3
"""schema 门禁：schemas/*.json 合法 + 预设/清单/账本实例能对上 schema 关键约束。

不引 jsonschema 库（零依赖），只做「我们自己用到的 schema 子集」：
type / required / enum / const / pattern / minimum / items。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _check(obj, schema, path="$"):
    """返回错误列表。只支持我们用到的关键字。"""
    errs = []
    t = schema.get("type")
    if t == "object":
        if not isinstance(obj, dict):
            return ["%s: 期望 object" % path]
        for k in schema.get("required") or []:
            if k not in obj:
                errs.append("%s: 缺必填 %s" % (path, k))
        for k, sub in (schema.get("properties") or {}).items():
            if k in obj:
                errs.extend(_check(obj[k], sub, "%s.%s" % (path, k)))
    elif t == "array":
        if not isinstance(obj, list):
            return ["%s: 期望 array" % path]
        item = schema.get("items")
        if isinstance(item, dict):
            for i, v in enumerate(obj):
                errs.extend(_check(v, item, "%s[%d]" % (path, i)))
    elif t == "string":
        if not isinstance(obj, str):
            return ["%s: 期望 string" % path]
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            errs.append("%s: 不匹配 pattern %s" % (path, schema["pattern"]))
    elif t == "integer":
        if isinstance(obj, bool) or not isinstance(obj, int):
            errs.append("%s: 期望 integer" % path)
        elif "minimum" in schema and obj < schema["minimum"]:
            errs.append("%s: %s < minimum %s" % (path, obj, schema["minimum"]))
    elif t == "boolean":
        if not isinstance(obj, bool):
            errs.append("%s: 期望 boolean" % path)
    if "enum" in schema and obj not in schema["enum"]:
        errs.append("%s: %r 不在 enum %s" % (path, obj, schema["enum"]))
    if "const" in schema and obj != schema["const"]:
        errs.append("%s: 期望常量 %r" % (path, schema["const"]))
    return errs


def main() -> int:
    d = os.path.join(ROOT, "schemas")
    if not os.path.isdir(d):
        print("schema 检查：schemas 目录不存在")
        return 1
    schemas = {}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        try:
            schemas[fn[:-5]] = json.load(open(os.path.join(d, fn), encoding="utf-8"))
        except ValueError as exc:
            print("schema 检查：%s 非法 JSON：%s" % (fn, exc))
            return 1
    if len(schemas) < 3:
        print("schema 检查：schema 数量不足（%d）" % len(schemas))
        return 1

    bad = 0
    # 1) 预设实例
    cfg_dir = os.path.join(ROOT, "configs")
    n_cfg = 0
    if os.path.isdir(cfg_dir) and "preset" in schemas:
        for fn in sorted(os.listdir(cfg_dir)):
            if fn.endswith(".json"):
                n_cfg += 1
                obj = json.load(open(os.path.join(cfg_dir, fn), encoding="utf-8"))
                errs = _check(obj, schemas["preset"], fn)
                for e in errs:
                    print("  " + e)
                bad += len(errs)

    # 2) 模板 frontmatter 实例
    n_tpl = 0
    if "template" in schemas:
        from promptpack.registry.loader import discover
        from promptpack.contract.frontmatter import parse_source
        for path in discover(os.path.join(ROOT, "pack")):
            n_tpl += 1
            meta, _body = parse_source(open(path, encoding="utf-8").read())
            errs = _check(meta, schemas["template"], os.path.basename(path))
            for e in errs:
                print("  " + e)
            bad += len(errs)

    # 3) manifest 实例（build 一份）
    if "manifest" in schemas:
        from promptpack.registry.registry import Registry
        reg = Registry(os.path.join(ROOT, "pack"))
        man = reg.build()
        errs = _check(man, schemas["manifest"], "manifest")
        for e in errs:
            print("  " + e)
        bad += len(errs)

    # 4) ledger 实例
    if "ledger" in schemas:
        from promptpack.persistence.paths import Workspace
        from promptpack.persistence.ledger import Ledger
        import tempfile
        import shutil
        d0 = os.path.join(tempfile.gettempdir(), "pp_check_schema")
        shutil.rmtree(d0, ignore_errors=True)
        led = Ledger(Workspace(d0))
        led.append("build", "x", "d", 1, "ALLOW")
        for e in led.entries():
            errs = _check(e, schemas["ledger"], "ledger")
            for x in errs:
                print("  " + x)
            bad += len(errs)

    if bad:
        print("schema 检查：%d 处不合法" % bad)
        return 1
    print("schema 检查：%d 个 schema / %d 份预设 / %d 个模板 全部通过"
          % (len(schemas), n_cfg, n_tpl))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
