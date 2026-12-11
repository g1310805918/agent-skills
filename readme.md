# clearance-code-review 使用说明

面向清关（clearance-server）项目的 AI 代码 Review 技能：对比当前分支（或两个 Tag）与基准的 diff，按「阿里巴巴 Java 开发手册 + DHL CN EXP IT 研发技术规范 + 清关项目本地约定」逐条判定，产出中文 Review 报告（Markdown）与配套 Excel 问题清单。

## 一、目录结构

```
clearance-code-review/
├── SKILL.md          # 技能入口：调用参数、审查步骤、报告与 Excel 模板、禁止事项
└── rules/            # 规则文件（全部按 ID 判定）
    ├── alibaba.md    # 阿里巴巴 Java 开发手册（可 diff 检查的强制项）
    ├── dhl.md        # DHL CN EXP IT 研发技术规范 V1.26.1026.1
    └── local.md      # 清关项目本地约定（分支命名、MQ 声明位置、常量风格等）
```

## 二、安装

### 方式 1：个人级（本机所有项目可用）

把整个 `clearance-code-review/` 目录复制到个人技能目录：

```bash
mkdir -p ~/.claude/skills
cp -r clearance-code-review ~/.claude/skills/
```

### 方式 2：项目级（仅当前项目可用，可随仓库提交给团队共用）

```bash
mkdir -p <目标项目>/.claude/skills
cp -r clearance-code-review <目标项目>/.claude/skills/
```

### 方式 3：通过 cc-switch 从 Git 仓库安装（图形界面）

[cc-switch](https://github.com/farion1231/cc-switch)（v3.7.0 及以上版本）提供 Skills 管理页面，可从 Git 仓库一键安装，适合不想手动复制目录的场景：

1. **安装 cc-switch**：到 [Releases 页面](https://github.com/farion1231/cc-switch/releases) 按平台下载（支持 Windows / macOS / Linux），本机需已安装 `git` 命令（安装技能时走 `git clone`）。
2. **打开 Skills 页面**：启动 cc-switch，顶部导航切换到「Skills」页签。
3. **添加 Git 仓库**：点击「添加」/「从 GitHub 安装」，粘贴托管本技能的仓库地址（即 `g1310805918/agent-skills`，内部 Git 服务同理）。
4. **一键安装**：cc-switch 会浅克隆仓库（`git clone --depth 1`），识别其中的技能并安装到 `~/.cc-switch/skills/`（个人级，与方式 1 同目录）；已安装列表中可对技能启用 / 禁用 / 删除。
5. **确认安全提示**：从外部来源安装时 cc-switch 会提示 SKILL.md 可能包含提示注入风险——本仓库为内部技能，核对内容后继续即可。

安装后**重启 Claude Code 会话**（或新开一个会话）让技能被加载，会话内输入 `/clearance-code-review` 能看到该命令即安装成功。

## 三、使用步骤

1. **打开目标代码仓库**：在要审查的 Java 项目根目录启动 Claude Code（技能里所有 `git` / 编译 / grep 操作都作用在当前工作目录）。
2. **确认基准存在**：要对比的分支或 Tag 必须真实存在（技能会先校验，不存在会终止并提示，不会静默换分支）。
3. **调用技能**，三选一：

   | 调用方式 | 说明 |
   |---|---|
   | `/clearance-code-review` | 默认对比当前分支 vs `master`（无 `master` 时用 `main`） |
   | `/clearance-code-review release-1.4` | 分支模式：对比当前分支 vs 指定基线分支（基线也可以是 Tag） |
   | `/clearance-code-review V1.4.0 V1.5.0` | Tag 模式：对比两个 Tag 之间的发布差异（第一个为旧 Tag，第二个为新 Tag） |

   口语方式同样生效，例如「和 release-1.4 比一下」「review V1.4.0 到 V1.5.0 之间的变更」。
4. **等待审查完成**：技能全程只读（不改代码、不做 git 写操作），期间会自动完成 diff 扫描、依赖源码验证、调用链追踪、项目编译（Gradle / Maven 自动识别）。
5. **查收产出物**：审查结束后对话中会给出两个文件的完整路径，都在目标项目根目录下：

   ```
   code-review/<yyyy-MM-dd>/
   ├── code-review-<分支名>-V1.md     # 完整中文 Review 报告
   └── code-review-<分支名>-V1.xlsx   # 配套 Excel 问题清单（发给研发反馈用）
   ```

## 四、产出物说明

### Markdown 报告

包含：变更概述（模块 / 作者 / AS-IS → TO-BE）、验证结论（🔴 阻断 / ✅ 通过 / ❓ 未核实，均附可复现证据）、规则符合性检查（阿里 / DHL / 本地约定逐 ID 判定）、非阻断问题清单（🟡 警告 / 🟢 提示）、确认无误的设计点、总体结论。

结论只有三种：**通过 / 有条件通过 / 不通过**（存在阻断项即不通过）。

### Excel 问题清单

单个 sheet「问题清单」，10 列：问题编号、严重级别、维度、问题标题、文件、方法与行号、提交定位（git blame）、负责人、反馈状态、反馈说明。

- **严重级别**：🔴 阻断 → 高危（HIGH）、🟡 警告 → 中危（MEDIUM）、🟢/⚪ 提示 → 低危（LOW）。
- **反馈状态列已做下拉**，可选值固定四个：`待反馈 / 已修复 / 接受风险 / 误报`；初次生成统一为「待反馈」，研发逐条认领后回填。
- 已带冻结窗格、全表筛选，可直接作为二次审核的跟踪台账。

### 版本规则（不覆盖历史）

同一天对同一分支重复审查时，版本号自动递增，产出新文件、不覆盖旧版：

```
code-review/2026-12-11/
├── code-review-D类申报-feature-CDCP-1234-V1.md / .xlsx   # 第一次
└── code-review-D类申报-feature-CDCP-1234-V2.md / .xlsx   # 第二次（修改后重扫）
```

## 五、审查范围约定

- **自动排除自测代码**：`src/test/` 包下的文件不扫描、不计问题、不计文件数，报告中也无相关说明；如需审查测试代码，在对话中明确说明。
- **强制编译验证**：Gradle 项目（`./gradlew compileJava`）与 Maven 项目（`mvn compile`）自动区分，编译结论写入报告；确认由本次改动导致的编译失败判定为 🔴 阻断。
- **作者归属**：文件级取分支内提交作者，问题级取 `git blame` 行级作者；无法判定的写「未核实」。

## 六、自定义补充规则

在**被审查的项目仓库**根目录放一个 `.dhl/code-review-rules.md`，技能会将其作为补充规则读取；规则 ID 与内置规则相同时，以仓库文件为准。格式参考 `rules/*.md`：每行一条 `ID | 级别 | 检查内容`。

## 七、环境要求

| 依赖 | 用途 | 缺失影响 |
|---|---|---|
| Claude Code | 运行技能 | — |
| git | diff、blame、Tag/分支校验 | 无法审查 |
| JDK + Gradle/Maven（与项目一致） | 强制编译验证 | 编译项写「因环境未执行」 |
| python3 + openpyxl | 生成 Excel 问题清单 | 只产出 Markdown 报告 |

## 八、常见问题

- **提示基准分支不存在**：确认分支/Tag 名拼写正确；本地没有该分支时先 `git fetch`。技能不会用名字近似的分支替代。
- **审查很慢**：深度验证（依赖源码反编译、全仓调用链、编译）耗时属正常；只关心规范符合性时可在对话中说明，跳过深度验证项。
- **报告里没有 Excel**：本机缺 python3 或 openpyxl（`pip3 install openpyxl` 后重试）。
- **改了规则不生效**：确认补充规则放在**被审查仓库**根目录的 `.dhl/code-review-rules.md`（不是技能目录）；规则 ID 与内置规则相同才会覆盖对应判定，其余是追加。`SKILL.md` 与 `rules/*.md` 的修改在下次调用时自动生效，无需重启。
