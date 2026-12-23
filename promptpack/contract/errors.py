"""错误层级。

每一层抛自己的错误类型，CLI 统一收口成退出码：
  2 = 用法错误   3 = 校验失败   4 = 运行时失败
"""


class PromptPackError(Exception):
    """所有业务错误的基类。"""

    exit_code = 1


class UsageError(PromptPackError):
    """CLI 参数不合法（缺参数、未知子命令）。"""

    exit_code = 2


class ValidationError(PromptPackError):
    """数据模型校验失败（缺字段、类型不对）。"""

    exit_code = 3


class TemplateSyntaxError(ValidationError):
    """模板语法错误（变量没闭合、if 没 endif）。"""


class VariableError(ValidationError):
    """变量缺失 / 类型不符 / 不在 allowlist。"""


class RenderError(PromptPackError):
    """渲染阶段失败。"""

    exit_code = 4


class RegistryError(PromptPackError):
    """包注册表读写失败。"""

    exit_code = 4


class StoreError(PromptPackError):
    """对象存储失败（写入 / 校验）。"""

    exit_code = 4


class LedgerError(PromptPackError):
    """账本校验失败（哈希链断裂 = 被篡改）。"""

    exit_code = 4


class LintError(ValidationError):
    """lint 阻塞级问题。"""


class GuardError(PromptPackError):
    """守卫四值裁决（只用于 ERROR 分支）。"""

    exit_code = 4
