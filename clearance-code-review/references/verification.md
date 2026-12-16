# 核实变更与编译

## 固定证据来源

从 `scope.json` 读取绝对路径 `root`、基准提交 `base`、差异左侧 `left`、终点 `target` 和 `paths`。三点比较的左侧是唯一共同祖先，两点比较的左侧就是基准。用 JSON 解析器取值，切勿把文件内容当作 shell 命令执行。下例在仓库根目录运行，变量 `LEFT`、`TARGET`、`BASE` 为对应完整提交哈希。

```bash
git diff --no-ext-diff --no-textconv --find-renames --stat "$LEFT" "$TARGET" -- . ':(exclude,glob)**/src/test/**'
git diff --no-ext-diff --no-textconv --find-renames -U3 "$LEFT" "$TARGET" -- . ':(exclude,glob)**/src/test/**'
git log --oneline "$BASE..$TARGET" -- . ':(exclude,glob)**/src/test/**'
git show "${TARGET}:${FILE}"
git blame -L "$FIRST,$LAST" "$TARGET" -- "$FILE"
git log --no-merges --format='%an' "$BASE..$TARGET" -- "$FILE"
```

- 所有统计、diff、引用检索与提交筛选使用同一组 `paths`。默认跳过根目录和各模块的 `src/test/`，报告不提排除过程。含测试时删掉上例的排除参数。检查二进制、删除和重命名，按需分模块看完整 diff。确认 diff 为空时仍产出空问题清单，命令失败不算空。
- 文件作者取区间内非合并提交的所有作者，问题作者优先取目标行的 blame。用 `git show -s --format='%h %an %as %s' <哈希>` 核对提交。改名前后路径分别检索。删除行在 `LEFT` 上定位原始行号，并从区间内补丁确认删除提交和负责人，不能把原作者当删除人。回退或仅来自基线的行注明来源，无法确认写「未核实」。
- 模块取第一级 `clearance-*` 目录并保留子模块，根文件写「根目录」。从终点读取补充规则和版本文件。不能用未提交内容或其他分支的版本补足证据。

无 Python 3.9+ 时，手动按入口的优先级选择完整引用。用 `git show-ref --verify --hash "$REF"` 精确查找，再用 `git rev-parse --verify "${OID}^{commit}"` 解析为提交。分支模式的终点用 `git rev-parse --verify 'HEAD^{commit}'`。三点比较取 `git merge-base --all "$BASE" "$TARGET"` 的唯一结果。引用不存在、没有唯一共同祖先或命令失败时，不擅自改用其他范围。

## 行为及影响

- 对改动的表、Mapper、共享服务、URL、Feign、DTO、状态码、消息、定时任务和配置，分别在左右快照用 `git grep -n -F -e "$SYMBOL" "$TARGET" -- . ':(exclude,glob)**/src/test/**'` 等追踪生产者、调用者、消费者。注意反射、配置、XML 和前端引用。每个历史表或公用接口列出引用文件，查不到写「未找到其他引用」。核对字段删除、类型、必填、URL、状态语义、兼容方案及发布顺序。
- MQ 确认回调或发送工具变更同时核对 clearance-task、clearance-sre 中的 `ClearanceMqPublisherConfirmEventListener`。批量 SQL 复核每个调用方的批次和全部绑定参数。日志、告警、重试和调度变化写入前后对照。
- 框架行为影响结论时，核实终点实际解析的依赖版本。查 `~/.gradle/caches/modules-2/files-2.1/` 或 `~/.m2/repository/` 对应版本的 sources.jar，必要时检查字节码。记录构件、版本、类和源码行或方法与字节码位置。未取得匹配证据时列未核实。

## 编译

完整评审必须尝试验证终点编译。用仓库外的独立临时目录导出 `git archive "$TARGET"` 的快照并在那里构建。先检查构建入口和插件，避免发布、部署或访问生产服务。解包失败、子模块、LFS、导出过滤或缺少 Git 元数据导致快照不完整时，说明限制。不要用当前工作区构建结果替代终点。只清理本次创建的临时文件。

| 项目 | 编译命令 |
|---|---|
| Gradle | 优先 `./gradlew compileJava -x test`，多模块可用 `./gradlew :模块:compileJava -x test`。无 wrapper 时用匹配的 `gradle` |
| Maven | 优先 `./mvnw -q compile -DskipTests`，多模块加 `-pl 模块 -am`。无 wrapper 时用 `mvn` |

至少覆盖改动模块和上游依赖，公共契约变更尽量编译下游。只编译，不跑测试。记录哈希、命令、覆盖模块、退出结果和关键报错。失败时在同等条件下另行导出 `LEFT` 对照，排除原有错误、JDK、Lombok、网络和依赖问题。仅当新错误能定位到本次变更时才阻断。未执行或未能归因时写「未核实」并写明原因。
