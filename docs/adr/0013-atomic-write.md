# ADR-0013：所有落盘必须原子写（tmp + os.replace）

**状态**：已采纳　**日期**：2026-12-23

## 背景

对象存储、manifest、snapshot、缓存、账本都会写文件。Windows 上直接
`open(path, "w")` 覆盖正在被读的文件会抛 `PermissionError`；更常见的是
「写了一半进程被杀」→ 留下半截 JSON → 下次解析直接崩。

## 决定

统一的写法：

```python
tmp = "%s.tmp.%d" % (path, os.getpid())
with open(tmp, "wb") as f:
    f.write(data)
os.replace(tmp, path)       # 原子替换（同盘上 rename）
```

- **写的是 bytes，不是 str**：避免 Windows 的 `\r\n` 转换把 sha 弄变
  （写进去的 sha 与读出来的不一致 → 校验失败）。
- 新文件用 `newline="\n"`；`os.replace` 保证读者要么看到旧文件、要么看到新文件。

## 例外：账本是 append

`ledger.append` 用 `"a"` 模式追加一行 JSON 并 `\n` 结尾 —— 追加本身是原子的
（单次 write 落盘），不做 tmp+replace（那会重写整个文件，账本只增不减）。

## 门禁

`store.py::put` / `manifest.py::save` / `cache.py::put` / `baseline.py::save`
全部走原子写。`doctor` c34 验「写入→读出→sha 一致」。

（历史教训：12-20 mcpwall 那次「读失败返回空兜底」覆盖过 219756 字符的
Hub README，后来加了「读不到就返回 None」的规则。本项目也遵循：
**失败返回 None，绝不返回空内容让下游走新建路径**。）
