# 配方：改了一个模板，如何确认影响面与漂移

## 1. 改前：看影响面

```bash
python -m promptpack impact style-guide
# 修改 style-guide 会影响 1 个模板：report-author
```

`impact` 是传递闭包：改 A，所有直接或间接 include A 的模板都会受影响。

## 2. 改后：看结构化漂移

```bash
python -m promptpack drift --pack pack
```

输出定位到 `body / system / vars / refs / format` 字段；只有实质改动才进
`significant`，只改空白进 `whitespace_only`。

## 3. 再构建并对比 manifest

```bash
python -m promptpack build --pack pack
```

manifest 的 `delta` 给出 `added / removed / changed / unchanged`；
`prev_build_id` 记着上一个 build，供下次漂移对比当基线。

## 4. 忘了改哪个？

```python
from promptpack.registry.registry import Registry
from promptpack.runtime.drift import who_changed_since

reg = Registry("pack")
print(who_changed_since(reg, "某个build_id"))
```

## 要点

- 漂移对比拿的是**上一次构建的 snapshot**，不是当前 manifest（否则恒为空）。
- 只要 digest 变了就是「变了」，但只有显著变化才标 `significant`。
- build_id 是内容寻址：同输入同 id，改一个字就换 id。
