# 贡献指南

## 开发

```bash
python -m unittest discover -s tests -q
python -m promptpack doctor --pack pack
python scripts/verify_all.py
```

改动后必须通过 `verify_all.py` 全量验证。

## 规则

- **零第三方依赖**：只用标准库（`check_deps.py` 会查）
- **层依赖方向**：只能上层 import 下层；`evals` 只有 `cli` 能 import（`check_layers.py` 会查）
- **新增预设**：放 `configs/`，必须通过 `check_presets.py`
- **新增语料**：放 `corpora/`，语料是抓 bug 的，要写真实句子
- **新增功能**：补单测 + doctor 检查项（如果不变量变了）
- **新增文档**：ADR 放 `docs/adr/`，guides 放 `docs/guides/`，recipes 放 `docs/recipes/`

## 提交

```
feat: 添加 xxx
fix: 修复 xxx
docs: 更新 xxx
```
