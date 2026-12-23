"""registry 层（L3）：从模板目录加载源 → 编译单元 → 对象存储 + 引用图。

这一层是「文件系统 ↔ contract 模型」的桥：
  - loader： 读 *.md / *.prompt → (TemplateMeta, body, vars, ast)
  - graph：  include 引用图 + 影响面（谁引用了它）+ 环检测
  - registry： 一个目录的完整视角（编译 / 查询 / 校验 / 索引）
"""
