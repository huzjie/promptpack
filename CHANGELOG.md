# Changelog

## 1.0.0 (2026-12-23)

首个版本。

- **模板语法**：`{{ var }}` + 过滤器（default/upper/lower/trim/json/truncate/indent/join）；
  `{% if %}` / `{% for %}` / `{% include %}`；未闭合块编译期抛错
- **frontmatter 解析**：递归下降解析 YAML 子集，支持嵌套 vars 声明
- **编译与身份**：canonical digest（键排序 + 紧凑分隔），内容寻址对象存储
- **四值裁决**：ERROR > DENY > ASK > ALLOW；21 条规则（SEC-*/INJ-*/PII-*/ECHO-*）
- **哈希链账本**：build/render 每次入链，`verify` 抓篡改
- **引用图**：dependencies / dependents / impact 传递闭包 / 环检测 / 拓扑序
- **变量校验**：必填一次列全、默认值、类型收敛、枚举、max_chars
- **include 展开**：递归 + 环检测报路径；无 loader 抛错不静默
- **三形态渲染**：text / chat / json
- **预算装配**：只装整条、装不下就丢、省略条数可见
- **缓存**：内容寻址 cache_key；同输入命中，不同输入不串
- **漂移检测**：结构化 diff 定位 body/vars/refs，区分 significant/whitespace_only
- **成本核算**：渲染 token / 缓存命中 / 按模板分账
- **HTTP 看板**：/、/api/templates、/api/templates/<name>、/api/render、/api/cost、/api/ledger、/healthz
- **CLI**：12 个子命令
- **规模**：132 条单测 / 45 项 doctor / 10 份预设 / 22 个可跑示例 / 44 条语料 /
  20 篇 ADR / 五套部署配置 / 3 套 GitHub Actions
