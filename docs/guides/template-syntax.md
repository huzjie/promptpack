# 模板语法参考

promptpack 的模板是 Mustache 风格（不是 Jinja），`{{ }}` 变量 + `{% %}` 块。

## 变量与过滤器

```markdown
{{ language | upper }}
{{ review | default: "无" }}
{{ note | truncate: 80 }}
{{ items | join: ", " }}
{{ body | json }}
{{ text | indent: 2 }}
```

| 过滤器 | 作用 |
|---|---|
| `default: x` | 空值回退 |
| `upper` / `lower` | 大小写 |
| `trim` | 去首尾空白 |
| `json` | 序列化成 JSON 字符串 |
| `truncate: N` | 截到 N 字符（加省略号） |
| `indent: N` | 每行缩进 N 空格 |
| `join: sep` | 数组用分隔符拼接 |

## 条件

```markdown
{% if author_note %}
# 提交者说明
{{ author_note }}
{% endif %}

{% if risk_level == "high" %}…{% elif risk_level == "low" %}…{% else %}…{% endif %}
```

条件支持 `not` / `and` / `or` / `==` / `!=` / `>` / `<`。**条件里只能写变量名**，
不能写 `{% if {{ x }} %}`（lint L008 会抓）。

## 循环

```markdown
{% for item in checklist %}- {{ item }}
{% endfor %}
```

`loop.index`（从 1 开始）可用。循环变量不是模板变量。

## include

```markdown
{% include "style-guide" %}
```

- 引用要加引号（L009 会抓没引号的）；
- 展开需要 loader（`Engine.render` / `registry.get` 提供）；没有 loader 就抛
  `RenderError`，**不会悄悄少一块**；
- 成环（A→B→A）抛 `ValidationError` 并给出环路径。

## 常见错误（编译期就抛）

| 错误 | 例子 |
|---|---|
| 未闭合块 | `{% if x %}…` 没有 `{% endif %}` |
| 标签内语法错 | `{{ x | }}` |
| include 目标不存在 | `{% include "ghost" %}` |
