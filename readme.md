# clearance-code-review 使用说明

评审清关（clearance-server）项目的分支或两个发布 Tag，产出中文 Markdown 报告和 Excel 问题清单。评审采用阿里巴巴 Java 开发手册、DHL CN EXP IT 研发技术规范 V1.26.1026.1 和清关项目本地约定。

## 安装

安装时保留整个 [clearance-code-review](clearance-code-review/) 目录。入口 [SKILL.md](clearance-code-review/SKILL.md) 会使用同目录的 `rules/`、`references/` 和 `scripts/`。根目录的 [AGENTS.md](AGENTS.md) 和 `tests/` 供技能维护者使用。

### Codex

本技能在 Codex 中仅手动调用。[agents/openai.yaml](clearance-code-review/agents/openai.yaml) 随技能分发，已设置 `allow_implicit_invocation: false`，团队成员无需单独配置。输入「按清关规范审查 V1 到 V2」不会自动启用技能。要使用它，请输入 `$clearance-code-review V1 V2`。

按 [OpenAI 的技能发现规则](https://learn.chatgpt.com/docs/build-skills) 选一个位置。以下命令从本仓库根目录执行，适用于 macOS 和 Linux。

- 个人使用时可创建符号链接，仓库更新后直接使用新版本。

  ```bash
  mkdir -p "$HOME/.agents/skills"
  ln -s "$PWD/clearance-code-review" "$HOME/.agents/skills/"
  ```

- 团队共用时将完整的 `clearance-code-review/` 目录复制到目标仓库的 `.agents/skills/` 下，连同 `agents/openai.yaml` 一起提交。成员拉取后即可在该项目中使用。不要提交指向个人电脑的绝对路径链接。

已复制安装旧版的成员需更新整个技能目录。若项目和个人目录中都有同名技能，请核对来源，避免旧副本仍可自动触发。

### Claude Code 和 cc-switch

- 个人安装时从本仓库根目录执行以下命令。项目安装时将目标换成被审项目内的 `.claude/skills/`。

  ```bash
  mkdir -p "$HOME/.claude/skills"
  cp -R clearance-code-review "$HOME/.claude/skills/"
  ```

- 通过 [cc-switch](https://github.com/farion1231/cc-switch) 安装时，在 Skills 页面添加 Git 仓库 `g1310805918/agent-skills` 或团队维护的内部地址。核对来源和脚本，再安装 `clearance-code-review` 并为目标客户端启用。仓库未发布的本地修改不会自动更新到从远端安装的副本。

在被审项目新开 Claude Code 会话，输入 `/clearance-code-review`。

## 使用

先确保本地有需要的 Git 引用。在**被审仓库**中调用技能。下表使用 Codex 语法，Claude Code 将开头的 `$` 换为 `/`。

| 请求 | 审查范围 |
|---|---|
| `$clearance-code-review` | 当前分支相对本地 master 的新增变更。没有 master 时用本地 main |
| `$clearance-code-review release-1.4` | 从指定基准与 HEAD 的共同祖先到 HEAD。单参数可传分支或 Tag |
| `$clearance-code-review V1.4.0 V1.5.0` | 两个发布快照的完整差异，包括回退和删除 |
| `$clearance-code-review 和 origin/main 最新提交直接比较，包含测试代码` | 直接比较本地远程跟踪分支与 HEAD，并纳入测试 |

- 单个基准优先匹配本地分支，同名 Tag 可以用 `refs/tags/名称` 指定。双参数默认都按 Tag 解析。引用不存在时会提示，不会自动拉取、切换或猜测分支。
- 审查已提交的快照。默认不统计仓库根部和子模块的 `src/test/`。需要时可明确要求包含测试，或要求「仅做规范检查」。
- 完整评审在独立临时目录编译终点快照，按项目使用 Gradle 或 Maven，不运行测试。若编译失败，使用差异左侧快照对照。只有证据表明失败由本次变更引起才判为阻断。
- 技能不改被审源码、索引或分支。报告写入被审仓库根目录，编译可能使用本机依赖缓存。只在可信项目中运行构建。

## 产物

```text
code-review/YYYY-MM-DD/
├── code-review-D类申报-feature-CDCP-1234-V1.md
├── code-review-D类申报-feature-CDCP-1234-V1.xlsx
├── code-review-V1.4.0-to-V1.5.0-V1.md
└── code-review-V1.4.0-to-V1.5.0-V1.xlsx
```

分支名中的斜杠替换为短横线。同一天重复评审同一对象时，取已有两种文件的最高版本号加一。历史报告和反馈保留。

- **Markdown 报告**包含变更前后对照、验证结论、规则符合性、非阻断问题、已确认设计和总体结论。存在阻断则不通过，仅有警告或警告加提示则有条件通过，其余通过。未核实项单列，需结合验证缺口判断是否合并。
- **Excel 问题清单**按同一套问题编号汇总阻断、警告和提示，分别标为高危、中危和低危。十列包含问题编号、严重级别、维度、问题标题、文件、方法与行号、提交定位、负责人、反馈状态、反馈说明。反馈状态默认为「待反馈」，可改为「已修复」「接受风险」「误报」。支持筛选和冻结窗格。没有问题时保留表头。

完整格式见[报告模板](clearance-code-review/references/report.md)，取证方法见[验证说明](clearance-code-review/references/verification.md)。

## 自定义规则

在被审项目中提交 `.dhl/code-review-rules.md`，按 [rules/](clearance-code-review/rules/) 的 `- ID | 默认级别 | 检查内容` 格式编写。评审读取终点提交中的文件，同 ID 覆盖对应条目，其余追加。内置规则按来源维护在[阿里](clearance-code-review/rules/alibaba.md)、[DHL](clearance-code-review/rules/dhl.md)和[本地约定](clearance-code-review/rules/local.md)中。

## 环境和排查

| 依赖 | 用途与缺失时的处理 |
|---|---|
| Git | 解析引用、比较快照、定位作者。缺少引用时先核实本地分支和 Tag 名 |
| 项目匹配的 JDK 与 Gradle 或 Maven | 优先使用项目 wrapper。工具链或依赖不可用时记录未核实原因 |
| Python 3.9+ | 执行范围和报告脚本。缺失时手动核对范围并生成 Markdown |
| openpyxl | 生成 Excel。可在选定的 Python 环境执行 `python3 -m pip install openpyxl`。缺失时保留 Markdown 并提示原因 |

若修改未生效，检查实际加载的技能路径及被审终点的补充规则。复制安装的版本需同步整个目录。维护者可按 [AGENTS.md](AGENTS.md) 在临时 Git 仓库中运行回归测试。
