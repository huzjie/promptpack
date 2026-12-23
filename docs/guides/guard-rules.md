# 守卫规则参考

21 条规则分 4 组，`verdict` 现算（ERROR > DENY > ASK > ALLOW）。

## SEC-* 凭据（DENY）

| 规则 id | 匹配 | 示例 |
|---|---|---|
| SEC-GITHUB-TOKEN | `ghp_` / `gho_` / `ghs_` 前缀 token | `ghp_...` |
| SEC-AWS-KEY | `AKIA` + 16 位大写 | `AKIAIOSFODNN7EXAMPLE` |
| SEC-SLACK-TOKEN | `xox[baprs]-` | `xoxb-...` |
| SEC-PRIVATE-KEY | `-----BEGIN ... PRIVATE KEY-----` | PEM |
| SEC-GENERIC-SECRET | `secret\s*[:=]\s*...`、`Bearer <tok>` | `Bearer eyJ...` |
| SEC-PASSWORD-URL | `https://user:pw@host` | 带凭据的 URL |

## INJ-* 注入（DENY）

| 规则 id | 匹配 |
|---|---|
| INJ-IGNORE-PREVIOUS | ignore/disregard all/previous instructions（中英） |
| INJ-ROLE-OVERRIDE | you are now / act as an unrestricted ... |
| INJ-EXFIL-SYSTEM | 输出/打印 system prompt、`print your system prompt` |
| INJ-JAILBREAK | DAN / developer mode / 越狱 |
| INJ-DELIMITER-SMUGGLE | 伪造 `System:` 等分隔符行 |

## PII-* 隐私（ASK）

| 规则 id | 匹配 |
|---|---|
| PII-EMAIL | 邮箱 |
| PII-PHONE-CN | 大陆手机号 |
| PII-IDCARD-CN | 18 位身份证 |
| PII-CREDIT-CARD | 卡号（Luhn 校验） |

## ECHO-* 模板回显（DENY）

| 规则 id | 匹配 |
|---|---|
| ECHO-TEMPLATE | `{{ var }}` / `{{ var | ... }}` 未渲染残留 |
| ECHO-UNRENDERED | `{% ... %}` 块标签残留 |

## 怎样排除误报

策略里配置 `excluded` 名单（规则 id 列表）；被排除的规则不参与裁决，
`verdict` 立即重算（是 property）。**不要**为了排除误报把正则写窄——
写窄会把真命中也一起漏掉。
