# 维护 agent-skills

本仓库存放可分发的技能。用中文维护说明和示例，保留 Git 引用、命令与规则 ID 的原文。

- `clearance-code-review/` 是独立安装单元。入口 `SKILL.md` 写适用范围、决策依据与交付条件，按需加载的操作说明放在 `references/`，可重复执行的逻辑放在 `scripts/`。安装后不能依赖仓库根目录的文件。
- `rules/` 保存项目约定。保留既有 ID 与级别，调整规则含义时说明依据。修改参数、依赖、产物或安装方式时同步更新 `readme.md`。
- 维护技能时只变更本仓库。测试用临时 Git 仓库和虚构数据，不在业务项目运行构建或写入报告。发布或同步到本机技能目录按用户指定范围执行。

## 验证

从仓库根目录运行 `python3 -m unittest discover -s tests -v` 和 `git diff --check`。完整测试需要 Git、Python 3.9+、openpyxl，检查入口元数据还需 PyYAML。修改入口后，若已安装 Codex 自带的校验器，运行以下命令。

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" clearance-code-review
```

改动触发条件时，用「按清关规范审查 V1 到 V2」和「只列出两个 Tag 间的文件名」分别核对适用和跳过场景。改动报告逻辑时，回读生成的 Markdown 和工作簿，核对编号、数量及旧版本是否完好。交付说明实际执行的验证及遗漏。
