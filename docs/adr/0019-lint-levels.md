# ADR-0019：lint 的三级严重度与「不阻塞 vs 阻塞」

**状态**：已采纳　**日期**：2026-12-23

## 决定

lint 的每条问题带 `level`：`error` / `warning` / `info`。

| level | 是否阻塞 `build` | 例子 |
|---|---|---|
| error | 是（`lint --strict` 退出码 3） | 模板语法错误、空模板、块标签里嵌 `{{ }}` |
| warning | 否 | 未声明变量 L001、声明未使用 L002、required+default 冲突 L004 |
| info | 否 | 缺 description L003、缺 title L005、缺 tags L006 |

## 规则表

| id | 级别 | 说明 |
|---|---|---|
| L001 | warning | 模板引用了未声明的变量（会自动补齐） |
| L002 | warning | 变量声明了但没用 |
| L003 | info | 变量缺 description |
| L004 | warning | required=true 又给了 default |
| L005 | info | 缺 title |
| L006 | info | 缺 tags |
| L007 | error | 正文为空 |
| L008 | error | 块标签里嵌 `{{ }}` |
| L009 | error | include 目标没加引号 |
| L011 | error | 模板语法错误 |

## 为什么 warning 不阻塞

prompt 是人写的，第一诉求是「能用」。如果 lint 的 warning 也阻塞 build，
团队就会习惯性 `--no-verify`，然后所有 lint 都被无视。

## 但 doctor 会看 warning

`doctor` 的 c15「模板 lint 无 warning」—— 对**自带模板**要求更严（0 warning），
对用户的新模板可以只要求 0 error。
