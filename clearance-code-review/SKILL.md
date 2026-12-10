---
name: clearance-code-review
description: >-
  Reviews the current git branch against a configurable baseline branch
  (argument, default master with main fallback), or the diff between two
  tags (release-to-release review); verifies framework behavior
  against dependency source code, applies 阿里巴巴 Java 开发手册, DHL CN EXP IT
  研发技术规范 V1.26.1026.1 and 清关项目本地约定 (rules/local.md: 分支命名、
  MQ 统一在 clearance-base 声明、常量风格), and writes a Chinese code-review
  report (阻断性问题 / 规则符合性 / 非阻断问题 P1-Pn，每条带模块名与作者 /
  确认无误设计点 / 总体结论) plus a paired Excel problem list to the
  project root's code-review directory.
  Use when the user asks for 代码评审, code review, 扫描当前分支, 扫描 diff,
  相对 master 的变更, 分支比对, 分析阻断性问题, 提测前审查, or an AI review
  report.
---

# Clearance Code Review（报告版）

审查当前分支相对指定基线分支（默认 `master`，见「调用参数」）的变更，产出中文 Review 报告并落盘到**项目根目录 `code-review/`**。
只报告 diff 里有证据的问题；阻断性判定必须经过源码级验证，不允许凭记忆断言框架行为。

本技能全程只读：不修改任何代码，不执行 `git commit` / `push` / `reset` / `checkout`，唯一的写操作是报告文件本身。

规则文件统一放在本目录 `rules/` 子目录下（全部按 ID 判定）：

- [rules/alibaba.md](rules/alibaba.md)
- [rules/dhl.md](rules/dhl.md)
- [rules/local.md](rules/local.md)（清关项目本地约定：分支命名、RabbitMQ 统一在 clearance-base 声明、常量风格）

若本目录存在 `rules/local.md`，或仓库存在 `.dhl/code-review-rules.md`，作为补充规则读取；同一 ID 以仓库文件为准。

## 调用参数

`/clearance-code-review [<基线分支>]` 或 `/clearance-code-review <旧Tag> <新Tag>`

支持两种模式：

- **分支模式（单参数或无参数）**：对比当前分支与基线分支。
  - `/clearance-code-review release-1.4` 即对比当前分支与 `release-1.4` 的 diff；未传参数时默认对比 `master`（仓库没有 `master` 时改用 `main`），并在报告头写明实际基线。
  - 单参数基准优先按分支解析；分支不存在时改按 Tag 解析，解析到 Tag 同样可用，报告头注明基准类型。
- **Tag 模式（双参数）**：对比两个 Tag 之间的发布差异。例如 `/clearance-code-review V1.4.0 V1.5.0` 即审查 `V1.4.0 → V1.5.0` 之间的全部变更；第一个参数为旧 Tag（起点），第二个为新 Tag（终点）。
- **基准校验**：所有基准先用 `git rev-parse --verify --quiet refs/heads/<名>`（分支）或 `git rev-parse --verify --quiet refs/tags/<名>`（Tag）校验存在；不存在时向用户说明并终止，**不得静默换成名字近似的其他分支/Tag**。分支与 Tag 同名时用 `refs/` 全名消歧，并在报告头注明实际目标。Tag 模式下若参数实为分支名，先向用户确认再按相同流程执行，报告头注明实际基准类型。
- 用户在对话中说「和 xxx 分支比」「V1.4 到 V1.5 之间的变更」「两个 tag 之间 review」时，视同传入对应参数。

## 步骤

### 1. 确定审查范围

```bash
git rev-parse --abbrev-ref HEAD                        # 分支模式：当前分支名
git rev-parse --verify --quiet refs/heads/<基准>       # 校验分支；Tag 用 refs/tags/<基准>
git merge-base <起点> <终点>                            # 共同祖先，报告头使用
git log --oneline <起点>..<终点>
git diff --stat <diff区间> -- . ':(exclude)**/src/test/**'
git diff -U3 --find-renames <diff区间> -- . ':(exclude)**/src/test/**'
```

`<起点> / <终点> / <diff区间>` 按「调用参数」确定：

- **分支模式**（默认）：起点 = 基线分支，终点 = `HEAD`。未传参数时默认 `master`（不存在则 `main`），并在报告头写明实际基线。`<diff区间>` 用三点 `<基线分支>...HEAD`，只看当前分支相对共同祖先的变更；用户明确要求与基线分支最新提交对比时改用两点 `<基线分支>..HEAD`，并在报告注明。
- **Tag 模式**：起点 = 旧 Tag，终点 = 新 Tag。`<diff区间>` 用两点 `<旧Tag> <新Tag>`——两个发布快照的完整差异，旧 Tag 有而新 Tag 缺失的内容（回退项）同样暴露出来；`git log` 列出两 Tag 之间的提交。用户明确要求只看新 Tag 一侧变更时改用三点 `<旧Tag>...<新Tag>`，并在报告注明。Tag 模式下终点侧代码取证用 `git show <新Tag>:<路径>`，不 checkout、不切分支。
- **术语约定**：下文（步骤 3、5）中的「基线 / `<baseline>`」在 Tag 模式下即旧 Tag（起点）；「当前工作区」在 Tag 模式下即终点侧快照。
- **排除自测文件**：Java 后端代码不扫描 `src/test/` 包下的文件（测试类、测试资源等自测代码），所有 `git diff` / `git diff --stat` 命令统一追加 `-- . ':(exclude)**/src/test/**'` pathspec 排除。被排除的测试文件视同不存在：不计入问题清单、不做规范检查、不计入文件数与 +x/-y 统计，**报告全文（含「Review 对象」）不出现任何关于排除测试文件的说明**，报告按过滤后的 diff 正常产出。用户明确要求审查测试代码时才纳入。

**作者与模块归属**（每个改动文件都要采集，供报告使用）：

```bash
git log --no-merges --format='%an' <起点>..<终点> -- <file>      # 文件级：本次范围内的提交作者
git blame -L <起>,<止> -- <file>                                  # 行级：问题行最后修改作者
```

- **模块名**：取仓库根下第一级目录 `clearance-<模块>`（如 `clearance-data-center`）；含子模块时一并写出，如 `clearance-express/express-ob`；仓库根下的构建/版本文件写「根目录」。
- **作者**：文件级取分支内提交作者（`--no-merges` 排除 merge 提交，多人时全部列出）；问题级优先 `git blame` 行区间结果；若行内容是基线 merge 进来的（blame 指向非分支提交），注明「来自基线」。
- blame 无归属、作者无法判定时写「未核实」，不允许猜测或用文件创建者冒充。

### 2. 通读 diff，识别变更类型

分类记录：配置类、工具类、数据库（SQL/Mapper/DDL）、对外接口（Controller/Feign/DTO）、消息（topic/queue/消息体）、定时任务、安全相关。后续步骤按出现的类型触发，未出现的类型不展开。

出现下列类型时，额外按 [rules/local.md](rules/local.md) 的对应分组检查：

- **消息（MQ）**：Exchange/Queue/Binding 声明是否统一放在 clearance-base `com.dhl.base.config.mq.<业务域>`，名称常量是否落在 clearance-common `constant`（LOCAL-MQ-01/02）；改 RabbitTemplate/确认回调时联动检查 clearance-task 与 clearance-sre 的 `ClearanceMqPublisherConfirmEventListener`。
- **当前分支名**：按 LOCAL-BRANCH-01/02 检查命名 `<业务模块>/bugfix|feature/CDCP|ICCP-<工单号>-<描述>`（历史遗留分支不追溯，只影响报告头评价，不进问题清单除非用户要求）。

### 3. 深度验证（阻断性判定）

这是本技能区别于表格式扫描的核心要求。每个验证结论必须有可复现证据：

- **框架/依赖行为**：不确定时必须读依赖源码验证，禁止凭训练记忆断言 API 行为。
  - Gradle 仓库：`~/.gradle/caches/modules-2/files-2.1/<group>/<artifact>/<version>/.../*-sources.jar`（或反编译 class）
  - Maven 仓库：`~/.m2/repository/<group>/<artifact>/<version>/.../*-sources.jar`
  - 证据格式：`<artifact> <version> <类名>.java:<行号>`，写进报告「依据」列。
- **调用链**：对每个改动点用 `grep` 追踪全仓调用方、下游消费方（事件监听器、Mapper、共享 Service、前端引用），在 `<baseline>` 与当前工作区各查一次。
- **编译验证（强制约束）**：review 中必须对项目执行一次编译，编译结论（✅ 通过 / 🔴 失败 / ❓ 因环境未执行）写入报告「依据」列（附编译命令 + 关键报错行）。先按仓库根的构建文件判定构建工具，再用对应命令编译：
  - **Gradle 项目**（根目录存在 `gradlew` / `build.gradle` / `settings.gradle`）：优先用 wrapper，`./gradlew compileJava -x test`；多模块仓库至少编译本次改动的模块（`./gradlew :<模块>:compileJava`，会连带编译其上游依赖），条件允许时做全仓 `compileJava` 以暴露下游引用不兼容。
  - **Maven 项目**（根目录存在 `pom.xml`）：有 `mvnw` 用 `./mvnw`，否则用 `mvn`；多模块仓库用 `mvn -q -pl <模块> -am compile -DskipTests`（`-am` 连带编译上游依赖），单模块或需要全仓验证时用 `mvn -q compile -DskipTests`。
  - 编译属验证手段，产生的构建产物（`build/`、`target/`）不算修改代码；编译只验证，不跑测试、不改源文件。
  - 编译失败时，先用基线分支（Tag 模式用旧 Tag）对照确认是否环境问题（工具链/JDK/Lombok 版本、依赖下载失败）：环境问题在报告中注明，不算代码问题；确认由本次改动导致的编译失败才升 🔴 阻断。
  - Tag 模式下编译在当前工作区执行；工作区与终点 Tag 不一致时，报告注明「编译以工作区为准」。
- **验证项结论只有三种**：✅ 通过 / 🔴 阻断 / ❓ 未核实。没有证据的验证项写「未核实」，不允许写无证据的「通过」。

### 4. 规范检查

读取 [rules/alibaba.md](rules/alibaba.md)、[rules/dhl.md](rules/dhl.md) 与 [rules/local.md](rules/local.md)，按 ID 判定。判定纪律：

- 某类变更没出现，不要为该类编造「通过」条目；未触发的分组在覆盖表归总写「未触发」。
- TSD 记载、研发运维审核、执行计划、测试报告、生产数据量：diff 无法证明的写进「未核实项」，不要升成严重。
- 数据库类型、字符集、字段命名与阿里规约冲突时，**以 DHL 规范为准**。
- rules/local.md 是对本仓库既有约定的归纳：LOCAL-* 与 DHL/阿里冲突时，数据库/安全类以 DHL 为准，模块位置/命名/常量风格等工程约定以 LOCAL 为准；LOCAL 规则只约束新增或本次修改的代码，**存量偏离不追溯**（各条「现状」注释已写明存量例外）。
- DHL 版本下限（6.x）只在本次新增工程或修改版本号时检查；既有系统沿用原技术栈，不追溯历史版本。

### 5. 影响范围

- **历史表 / 历史公用接口**：`<baseline>` 上已存在且被其他模块引用的表、Mapper、对外 URL、方法签名、Feign、共享 Service、对外 DTO、状态码、消息主题。每张被改的历史表、每个被改的历史接口都要列入影响范围并列出引用方文件；查不到引用写「未找到其他引用」，不要写「无影响」。删除字段、改类型、改必填、改状态码含义、改 URL 视为不兼容。
- **行为变化**：在变更概述表以 AS-IS / TO-BE 体现，必须写明改动前 / 改动后对比，包括用户可见语义、消息投递、日志、告警、重试、任务调度、上线后运维侧需要预期管理的点。

### 6. 分级与结论

| 规范级别 | 报告位置 | 标记 |
|---|---|---|
| 严重（规范写明禁止 / 数据错误 / 越权 / 密钥泄漏 / 不兼容 / 历史契约漏改 / 编译失败） | 二、验证结论 | 🔴 阻断 |
| 警告（规范要求未满足但不立即破坏数据或契约 / 索引性能无证据） | 四、非阻断问题清单 | 🟡 警告级（ISSUE-XX） |
| 提示（可读性、注释、常量提取等改进） | 四、非阻断问题清单 | 🟢 提示级可落地 / ⚪ 提示级待定 |

同一问题只出一条，引用所有命中的规范 ID。没有证据的文件名和行号，不出问题。

结论判定：

- 存在 🔴 阻断项 → **不通过**
- 无阻断、有 🟡 警告 → **有条件通过**
- 仅 🟢/⚪ 提示或无问题 → **通过**

### 7. 落盘报告

- 目录：项目根目录 `code-review/<yyyy-MM-dd>/`（按当天日期建子目录），不存在则创建。
- 文件名：`code-review-<分支名>-V<n>.md`，版本号从 V1 起（V1、V2、……）；同目录下已有同分支旧版本文件时递增版本号输出新文件，不覆盖历史版本。
- 同步产出 **Excel 问题清单** `code-review-<分支名>-V<n>.xlsx`：与 markdown 报告用**同一版本号**成对输出（md 与 xlsx 的 V<n> 一致），同样递增不覆盖。列定义与样式见「Excel 问题清单模板」。
- 写入后，把结论摘要（结论、计数、各级问题标题）输出在对话中，并给出 md 与 xlsx 两个文件的完整路径。

## 报表模板

```markdown
# 代码 Review 报告：<一句话主题>

> **Review 日期**：YYYY-MM-DD<br>
> **Review 范围**：分支模式 `<branch>` → `<baseline>`；Tag 模式 `<旧Tag>` → `<新Tag>`（merge-base：`<sha>`）<br>
> **Review 对象**：<分支模式：commit hash + 标题；Tag 模式：`<旧Tag>..<新Tag>` 提交区间摘要>（N 个文件，+x/-y）<br>
> **研发规范**：阿里巴巴 Java 开发手册；DHL CN EXP IT 研发技术规范 V1.26.1026.1；清关项目本地约定（rules/local.md）<br>
> **框架版本**：<与本次改动相关的关键依赖及版本>

---

## 一、变更概述

**改动目的**：<一句话>

**改动内容**（N 个文件，按变更点归纳）：

| # | 模块 | 作者 | AS-IS（改动前） | TO-BE（改动后） |
|---|------|------|-----------------|-----------------|
| 1 | clearance-<模块>[/<子模块>] | <分支内提交作者> | <一句话描述改动前行为/结构> | <一句话描述改动后行为/结构> |

## 二、验证结论

### 🔴 发现 N 项阻断性问题（无阻断时写「✅ 无阻断性问题」，并省略「🔴 阻断」子表）

#### 🔴 阻断

| <span style="white-space:nowrap">编号</span> | 验证项 | 模块 | 作者 | 依据 |
|------|--------|------|------|------|
| <span style="white-space:nowrap">ISSUE-01</span> | <验证项> | clearance-<模块> | <作者> | 依赖源码 jar、类、行号 / 调用链 grep / 编译输出等可复现证据 |

#### ✅ 通过

| <span style="white-space:nowrap">编号</span> | 验证项 | 模块 | 作者 | 依据 |
|------|--------|------|------|------|
| <span style="white-space:nowrap">ISSUE-XX</span> | <验证项> | clearance-<模块> | <作者> | 同上，可复现证据 |

#### ❓ 未核实

| <span style="white-space:nowrap">编号</span> | 验证项 | 模块 | 作者 | 依据 |
|------|--------|------|------|------|
| <span style="white-space:nowrap">ISSUE-XX</span> | <验证项> | clearance-<模块> | <作者> | 写明 diff 无法证明的原因 |

## 三、规则符合性检查

### 阿里规约（rules/alibaba.md）

| ID | <span style="white-space:nowrap">级别</span> | <span style="white-space:nowrap">结果</span> | 位置 | 模块 | 作者 | 说明 |
|----|------|------|------|------|------|------|

只列触发的 ID；未触发的分组归总一行「未触发」，其位置/模块/作者写「—」。「级别」列写 严重级 / 警告级 / 提示级（未触发行写 —）；「结果」列写 触发 / 通过 / 未核实 / 未触发；本节表格**不带 Icon**（Icon 仅用于二、四、六节及验证结论）。级别、结果列及表头用 `<span style="white-space:nowrap">…</span>` 包裹，防止渲染时竖排折行。

### DHL 规范（rules/dhl.md）

| ID | <span style="white-space:nowrap">级别</span> | <span style="white-space:nowrap">结果</span> | 位置 | 模块 | 作者 | 说明 |
|----|------|------|------|------|------|------|

同上。

### 清关项目本地约定（rules/local.md）

| ID | <span style="white-space:nowrap">级别</span> | <span style="white-space:nowrap">结果</span> | 位置 | 模块 | 作者 | 说明 |
|----|------|------|------|------|------|------|

同上；分支命名（LOCAL-BRANCH）只在报告头体现，不重复进表。

### 未核实项

diff 无法证明的 TSD、审批、执行计划、测试报告、生产数据量。没有写「无」。

---

## 四、非阻断问题清单

| <span style="white-space:nowrap">编号</span> | 标题 | 位置 | 模块 | 作者 | 规范 | 问题 | 建议 |
|------|------|------|------|------|------|------|------|
| <span style="white-space:nowrap">🟡&nbsp;ISSUE-01</span> | <一句话标题> | path:line | clearance-<模块> | <行级作者（git blame）> | <规则 ID>，无规则命中写「工程改进」 | <一句话问题描述，引用关键代码/数据> | <一句话处理建议> |

## 五、确认无误的设计点

1. ……（列出已验证、无需修改的关键设计，避免后续重复质疑）

---

## 六、总体结论

| 维度 | 评价 |
|------|------|
| 正确性 | |
| 规范符合性 | |
| 可维护性 | |
| 运维/发布风险 | |

**计数**：阻断 0，警告 n，提示 m
**建议**：可以合并 / 有条件通过 / 不通过，并给出处理路径（哪些项合并前修、哪些项可紧随其后、哪些同步运维）
```

## Excel 问题清单模板

与 markdown 报告同步生成一份 Excel 问题清单（供研发逐条反馈、二次审核用），用 `python3 + openpyxl` 写临时脚本生成。单个 sheet，名称「问题清单」；内容取 markdown 报告的 🔴 阻断项与四、非阻断问题清单**全部条目**（✅ 通过、❓ 未核实不进 Excel）。

| 列 | 表头 | 宽度 | 内容与映射 |
|----|------|------|-----------|
| A | 问题编号 | 14 | ISSUE-XX，与 md 报告编号一致 |
| B | 严重级别 | 15 | 🔴 阻断 → 高危（HIGH）；🟡 警告 → 中危（MEDIUM）；🟢/⚪ 提示 → 低危（LOW） |
| C | 维度 | 18 | 问题所属维度：安全 / 功能正确性 / 健壮性 / SQL / 兼容性 / 性能 / 规范符合性，可附规则 ID（如「安全（DHL-8.1）」） |
| D | 问题标题 | 80 | md 报告「标题」列原句 |
| E | 文件 | 50 | 问题文件相对仓库根的路径（含模块目录） |
| F | 方法与行号 | 52 | 方法签名 + 行号（如 `getOrderStr(List<SqlSort>) 行 26-41`） |
| G | 提交定位（git blame） | 43 | `` `commit短哈希` ``（作者，yyyy-MM-dd，"提交标题"）；多次修改用「;」并列 |
| H | 负责人 | 12 | 行级作者（git blame） |
| I | 反馈状态 | 14 | 下拉选择（数据校验）：待反馈 / 已修复 / 接受风险 / 误报；初次生成统一填「待反馈」 |
| J | 反馈说明 | 68 | 初次生成留空，供研发填写 |

样式（对齐《代码二次审核问题清单》参考样式）：

- 表头行：加粗、橙色填充 `FFC000`、水平垂直居中、自动换行、四边 thin 边框、行高 30。
- 数据行：字号 10、垂直居中、自动换行、四边 thin 边框、无填充；行高按内容 30–75 自适应。
- 冻结窗格 `B2`（首行 + 问题编号列）；表头行开启自动筛选 `A1:J<n>`。
- 「反馈状态」列（I 列）对全部数据行加**下拉数据校验**（openpyxl `DataValidation(type="list")`），可选值固定四个：`待反馈,已修复,接受风险,误报`；作用范围 `I2:I<末数据行>`，允许空白。
- 无问题时也要生成含表头行的空清单文件，不省略。

## 禁止事项

- 不修改任何代码；不执行 `git commit` / `git push` / `git reset` / `git checkout -- .`。
- 不编造文件名、行号、版本号、框架行为；引用必须可复现。
- 不把环境问题（工具链、JDK、依赖下载失败）当成代码问题报阻断。
- 不把「未核实」升成「阻断」，也不写成「通过」。
