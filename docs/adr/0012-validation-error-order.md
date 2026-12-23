# ADR-0012：变量校验的顺序与「报错的形状」

**状态**：已采纳　**日期**：2026-12-23

## 决定

`render.validate.validate(unit, values, strict)` 的顺序写死：

1. **先补默认值**（`default` 声明的字段 → 缺了也不报错）；
2. **再看 required**：缺且无默认 → 记进 errors 列表（**不立即抛**）；
3. 类型收敛（`coerce`：string/text/number/boolean/array/object）；
4. enum 校验；
5. max_chars 校验；
6. 最后：**一次把全部 errors 抛出一个 `VariableError`**。

## 为什么「一次列全」

调用方（人或程序）一次就能补齐所有缺失变量，不用「撞一次改一个」。
错信息形如：

```
变量校验失败（code-review）：变量 language 的值 'cpp' 不在枚举
['python', 'javascript', 'go', 'java', 'rust'] 中; 缺少必填变量 'diff'
```

## strict 模式的语义

`strict=True` 时**多余的输入**也不放过（列进 warnings；不抛错）。
这是给「调用方传错变量名」这种场景用的：`-v dif=x` 几乎肯定是把 `diff` 打错了。

## 错信息的可定位性

每条错误都带变量名与期望值，**不出现「变量校验失败」这种没有信息量的句子**。
变量缺失的错信息必须点名是哪个变量。
