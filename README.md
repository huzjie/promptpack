# promptpack

**可版本化的 Prompt 资产编译器：把 prompt 当代码来管 —— 编译、派生、渲染、守卫、入账。**

一句 prompt 写在代码里，改了一个字没人知道改了什么；散落在三个服务里，
同一个「评审员」角色有两个版本；上线前没人扫过里面有没有偷偷塞进来的
密钥或注入指令。promptpack 把 prompt 变成**可编译的资产**：一份带
frontmatter 声明的 `.prompt.md` 模板 → 编译成带 canonical digest 的
编译单元 → 按内容寻址存起来 → 记录每一次构建与渲染 → 渲染前过守卫
四值裁决 → 同一输入可复现同一输出。

纯 Python 3.9+，**零第三方依赖**。

132 条单测 / 45 项 doctor 自检 / 10 份策略预设 / 8 个模板 /
22 个可跑示例 / 44 条语料 / 20 篇 ADR / 五套部署配置 / 3 套 GitHub Actions。

---

## 一、解决什么问题

```
 .prompt.md ──▶ 编译(parse + frontmatter) ──▶ canonical digest
                                              │
                    ┌─────────────────────────┴──────────────────────┐
                    ▼                                                 ▼
              对象存储(sha 寻址)                              manifest + snapshot
                    │                                                 │
                    ▼                                                 ▼
             渲染(text/chat/json) ──▶ 变量校验 ──▶ 守卫四值裁决 ──▶ 账本(哈希链)
                    │
                    └──▶ 缓存(内容寻址) ──▶ 成本核算
```

| 环节 | 朴素做法 | promptpack 的做法 |
|---|---|---|
| 模板存哪 | 字符串写在代码里 | `.prompt.md` 文件，frontmatter 声明变量与元数据 |
| 改了什么 | `git diff` 看文本 | 编译单元 canonical digest + 结构化 diff（定位到 body/vars/refs 节） |
| 一份模板多个版本 | 复制一份改改 | `version` 字段 + `get(name, version)`，按版本取最高 |
| 变量没填 | 渲染出来是空 / `{{x}}` | 一次列出**全部**缺失必填，不让用户撞一次改一个 |
| prompt 里带密钥 | 没人扫 | 守卫 21 条规则四值裁决 ERROR>DENY>ASK>ALLOW，DENY 可按策略脱敏 |
| 谁改的、改完送出去什么 | 不知道 | 哈希链账本：build/render/guard 每次入链，`verify` 抓篡改 |
| 改 A 影响谁 | 靠猜 | 引用图 `impact`：传递闭包算出所有受影响模板 |
| 小上下文装不下 | 截断 | 预算装配：只装整条、装不下就丢、省略条数可见 |

---

## 二、快速开始

```bash
cd projects/promptpack

# 编译（校验 + 存对象 + 写 manifest）
python -m promptpack build --pack pack

# 列出模板
python -m promptpack list --pack pack

# 渲染（text / chat / json 三形态）
python -m promptpack render support-reply --pack pack \
  -v customer_name=张三 -v question=订单怎么还没到

# 守卫扫描一段文本
python -m promptpack guard --text "这是密钥 ghp_abcdefghijklmnopqrstuvwxyz0123"

# 看引用图与影响面
python -m promptpack graph --pack pack
python -m promptpack impact style-guide

# 看板（HTTP）
python -m promptpack serve --pack pack --port 8765

# 自检套件
python -m promptpack doctor --pack pack
```

安装为包：`pip install -e .`，或用 `python -m promptpack` 直接跑。

---

## 三、核心原理拆解（技术干货）

### 1. 模板语法：Mustache 风格，不是 Jinja

模板支持：
- `{{ var }}` 变量，过滤器 `|`：`default / upper / lower / trim / json / truncate / indent / join`
- `{% if cond %}` 条件块，支持 `not` / `and` / `or` / 比较
- `{% for item in items %}` 循环，`loop.index` 可用
- `{% include "name" %}` 片段引用（带 loader 才展开，否则**抛错**不静默）

**为什么要这么设计**：
- **词法扫描一条正则**：`TAG_RE = re.compile(r"(\{\{|\{%)\s*(.*?)\s*(\}\}|%\})", re.S)`，
  先扫出标签边界再解析内部，语法错误在编译期就抛 `TemplateSyntaxError`，不会到运行期。
- **未闭合块直接抛错**：`{% if %}` 没 `{% endif %}` 不是「当文本」——它抛错，因为
  渲染出一份残缺 prompt 比报错更糟（模型不会告诉你它少了条件分支）。
- **for 循环变量不算模板变量**：`{% for item in items %}` 里的 `item` 不会进
  「模板声明的变量」集合，否则 lint 会误报「声明未使用」。

### 2. frontmatter：递归下降解析 YAML 子集

`---` 之间的 YAML 子集支持标量、列表、嵌套映射（如 `vars:` 下的 `- name: ...`）。
**为什么自己写解析器**：零依赖 + 解析错误要**带行号**——`frontmatter 第 12 行
不是合法缩进` 比 `yaml.YAMLError` 一堆 stack trace 有用得多。

### 3. canonical digest：内容寻址的身份

编译单元的 digest 由规范化 JSON（键排序 + 紧凑分隔）算出。**为什么顺序无关**：
两个语义相同的模板，一个把 `vars` 写在前面一个写在后面，digest 必须相同；
否则改一行格式就「变成另一个文件」，版本管理会爆炸。

### 4. 四值裁决：ERROR > DENY > ASK > ALLOW

守卫 21 条规则分 4 组（SEC-* 凭据 / INJ-* 注入 / PII-* 隐私 / ECHO-* 模板回显）。
`verdict` 是**现算的 property**，不是缓存字段——改了 findings 立刻反映，
不会出现「缓存了旧裁决」。

**为什么用四值而不是二值**：`ASK` 是「需要人工确认」的中间态（比如 PII 命中但
策略允许脱敏）；`ERROR` 是守卫自身出错（正则崩了），必须比 `DENY` 更高——
否则「守卫坏了」会被当成「允许」。

### 5. 预算装配：只装整条

`contract/budget.py` 把上下文条目按四桶（instructions / facts / tool_outputs /
recent_turns）装配。**装不下整条就丢弃并记 ID**，输出必带「省略 N 条」提示。
**为什么不是截断**：截到半句模型会自己补全，这是幻觉的经典来源；丢掉一整条
至少让模型知道「这里缺了东西」。

### 6. 哈希链账本

每次 build/render/guard 都追加一条，`entry_hash = H(seq|ts|kind|name|digest|
tokens|verdict|prev_hash)`。`verify()` 检查三件事：seq 连续、prev_hash 衔接、
entry_hash 重算一致——改字段、删一行、调顺序都会被抓到。

### 7. 三形态渲染与缓存

- `text`：纯文本直接当 prompt
- `chat`：`messages` 列表（system 字段单独成 system 消息）
- `json`：`{template, version, text, vars, sections}` 结构化

缓存 key 是**内容寻址**：`H(name|version|digest|values|fmt|strict)`——改模板一个字
digest 变 key 就变；同一输入在 ttl 内必须给出同一输出（含 tokens）。

### 8. 漂移检测：结构化 diff

不是只比 digest，而是把差异定位到 `body / system / vars / refs / format`，
并区分 `significant`（节 token 变化 > 25% 或新增节）与 `whitespace_only`
（只改空白，不喊重大变更）。

---

## 四、可复用要点（工程技巧）

1. **失败要 fail-fast，且错误要可读**：模板语法错误、未闭合块、include 缺失
   都抛明确异常，带文件名和位置；绝不静默吞掉。
2. **「缺失」必须可见**：变量缺失一次列全、预算省略要带 ID、drift 要分
   significant/whitespace——让调用方知道「少了什么」比给个残缺结果重要。
3. **身份用内容寻址，不用路径/时间**：digest 由规范化内容算，顺序无关；
   build_id 幂等（同输入同 id）。
4. **verdict 现算不缓存**：状态变化要立刻反映，避免「缓存一致性」类 bug。
5. **守卫按词面规则，误报靠名单排除**：规则是数据不是代码（`rules.py` 是
   可枚举的列表），大小写不敏感，误报用 `excluded` 名单人工排除而不是
   把正则写窄。
6. **守卫命中默认脱敏不阻断**：`redact_secrets` 把命中 span 换成
   `[REDACTED:RULE_ID]`，保留其余文本；需要硬阻断时策略里关掉脱敏。
7. **渲染结果过守卫**：不是只扫输入——模型输出的文本也可能回显了密钥，
   所以 `Engine.render` 在渲染后扫描并脱敏。
8. **include 成环要报路径**：DFS 三色标记 + 记录环上节点，不是「有环」两个字。
9. **对象存储双重校验**：写入时算 sha，读出时重新算并比对，文件被改就抛
   `StoreError`。
10. **原子写**：tmp 文件 + `os.replace`，避免写一半崩溃留下坏文件。

---

## 五、策略预设（10 份）

`configs/` 下 10 份 JSON 预设，不同场景开箱即用：

| 预设 | 预算 | 形态 | 特点 |
|---|---|---|---|
| `default` | 4000 | text | 守卫全开，PII 只提醒 |
| `small-context` | 1200 | text | 小模型，切片阈值收窄 |
| `large-context` | 32000 | text | 长上下文 |
| `strict` | 4000 | text | DENY 不脱敏、严格校验 |
| `chat-format` | 4000 | chat | 默认 chat 形态 |
| `json-format` | 4000 | json | 结构化输出 |
| `ci-pipeline` | 2000 | text | 缓存关、账本关，只跑纯渲染 |
| `offline-batch` | 8000 | text | 离线批处理 |
| `privacy-first` | 4000 | text | PII 也 DENY |
| `research-agent` | 8000 | text | 检索型 Agent |

---

## 六、8 个模板（`pack/`）

| 模板 | 形态 | 变量 | 说明 |
|---|---|---|---|
| `code-review` | text | language, diff, risk_level, checklist, author_note | PR 评审员 |
| `support-reply` | chat | customer_name, question, order_id, tone, policy_snippet | 客服回复 |
| `summarize` | text | title, content, length, audience | 文章摘要 |
| `data-extract` | json | text, schema_hint | 结构化抽取 |
| `triage` | text | ticket, queues | 工单分诊 |
| `style-guide` | text | audience | 写作风格片段（被 include） |
| `report-author` | text | topic, notes, audience | 报告撰写（include style-guide） |
| `translation` | chat | source, target_lang, glossary | 技术文档翻译 |

---

## 七、CLI

12 个子命令：

```
build   校验 + 编译 + 存对象 + 写 manifest
list    列出模板
render  渲染一个模板（-v key=value，@file 读文件；--fmt text|chat|json；--strict）
lint    模板静态检查（L001-L011）
guard   守卫扫描一段文本（--text 或 --from-file）
drift   漂移报告（--since BUILD）
impact  改一个模板的影响面
ledger  查看 / 校验账本（--verify）
cost    成本核算
graph   引用图（节点 / 边 / 拓扑序 / 环）
serve   启动 HTTP 看板（--port）
doctor  自检套件
```

统一退出码：`0` 成功 / `2` 用法 / `3` 校验 / `4` 运行 / `5` 外部。
`guard` 命中 DENY 返回 `1`。

---

## 八、项目结构

```
promptpack/
├── promptpack/            # 源码（10 层单向依赖）
│   ├── contract/          # L0 错误/ID/token/模板语法/模型/策略/预算
│   ├── config/            # L1 预设加载
│   ├── guards/            # L1 守卫规则与扫描
│   ├── persistence/       # L2 对象存储/账本/manifest/快照
│   ├── registry/          # L3 加载/编译/引用图/构建
│   ├── render/            # L4 变量校验/include 展开/三形态渲染
│   ├── runtime/           # L5 引擎/缓存/成本/漂移
│   ├── report/            # L6 报告渲染/lint
│   ├── web/               # L7 HTTP 看板
│   ├── cli/               # L8 命令行
│   └── evals/             # 旁路：doctor 自检
├── configs/               # 10 份策略预设
├── pack/                  # 8 个 .prompt.md 模板
├── corpora/               # 44 条语料（守卫/变量/渲染）
├── schemas/               # 4 个 schema
├── tools/                 # 10 个门禁脚本
├── scripts/               # verify_all.py
├── tests/                 # 132 条单测
├── examples/              # 22 个可跑示例
├── docs/                  # 20 篇 ADR + guides + recipes
├── deploy/                # 五套部署
└── .github/workflows/     # 3 套 CI
```

---

## 九、验证与门禁

```bash
python -m unittest discover -s tests -q     # 132 条单测
python -m promptpack doctor --pack pack     # 45 项自检
python scripts/verify_all.py                # 全量验证（含 22 个示例）
python scripts/verify_all.py --fast         # 跳过示例
```

十道门禁：单测 / doctor / lint / 依赖 / 分层 / 预设 / schema / 语料 / 口径 / healthcheck。
其中**分层门禁**保证单向依赖不被破坏，**依赖门禁**保证零第三方依赖，
**口径门禁**保证 README 里的数字与实测一致。

---

## 十、部署

五套：docker / k8s / helm / systemd / nginx，见 [`deploy/README.md`](deploy/README.md)。

---

## 十一、设计文档

20 篇 ADR 在 [`docs/adr/`](docs/adr/)，覆盖：分层架构、四值裁决、fail-fast
渲染、canonical digest、变量声明、节切分、哈希链账本、frontmatter 解析、
缓存 key 内容寻址、漂移阈值、HTML 转义、校验顺序、原子写、规则是数据、
三形态、缓存作用域、成本口径、工作区布局、lint 分级、「检查器不许静默通过」。

---

## License

MIT
