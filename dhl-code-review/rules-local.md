# 清关项目（clearance-server）本地约定

来源：对 clearance-server 仓库现状的归纳（2026-12-09 核对）。与 rules-alibaba.md / rules-dhl.md 冲突时，项目约定按本文件执行；更上层的数据库/安全规范仍以 rules-dhl.md 为准。

每条格式：`ID | 默认级别 | 检查`。括号内为归纳时的现状证据，供 Review 引用定位；引用时以仓库最新代码为准。

## 1 分支命名

- LOCAL-BRANCH-01 | 提示 | 功能/缺陷分支命名 `<业务模块>/bugfix|feature/CDCP|ICCP-<工单号>-<描述>`。业务模块用中文（如 `D类申报`、`出口舱单`、`CDTC`、`快件申报`、`任务分配`、`客联`、`数据中心`）；`bugfix` / `feature` 二选一；工单号必须是 `CDCP|ICCP-<数字>`。现状：远端 1560 个分支主流形态如此（D类申报 294、出口舱单 112、CDTC 68……）。历史遗留的 `Branch_V*`、裸 `CDCP-xxx`、无工单号分支不再追溯，新分支不延续。
- LOCAL-BRANCH-02 | 提示 | 轮次集成分支命名 `change-round-<轮次>-<序号>`（如 `change-round-94-1`），用于汇总多个模块分支合入 master。

## 2 RabbitMQ

- LOCAL-MQ-01 | 警告 | Exchange / Queue / Binding 的 @Bean 声明统一放在 **clearance-base** 模块 `com.dhl.base.config.mq.<业务域>.<XxxMqConfiguration>`，通过注入的 RabbitAdmin（`clearanceRabbitAdmin`）调用 `declareExchange` / `declareQueue` / `declareBinding`；业务模块内禁止再新建 MQ 声明 @Bean。现状：91 个声明文件全部位于 clearance-base（27 个业务子包），仅 clearance-cdtc 的 **test** 目录有 1 处测试夹具例外。
- LOCAL-MQ-02 | 警告 | Exchange / Queue / RoutingKey 的名称字符串必须提取为常量类，放在 clearance-common `com.dhl.common.constant`，命名 `<业务>XxxExchangeConstants` / `<业务>XxxQueueConstants` / `<业务>XxxRoutingKeyConstant(s)`（如 `AbnormalDeclareExchangeConstants`、`DataCenterOutExchangeConstants`、`CdtcRoutingKeyConstant`）。发送方、消费方、声明方共用同一常量，禁止内联字符串。
- LOCAL-MQ-03 | 提示 | 队列声明形态沿用既有模式：durable；重点队列用 quorum（`QueueBuilder.durable(...).quorum().withArgument("x-quorum-initial-group-size", 3)`），参考 `clearance-base/.../config/mq/task/PushTaxRelatedMqConfiguration.java`。新增队列与既有形态保持一致；如需惰性/延时等特殊形态，在声明类注释中写明原因。
- LOCAL-MQ-04 | 提示 | 业务代码发送消息统一走 clearance-common 的 `RabbitTemplateUtil`（按目标系统选 `clearanceConvertAndSend*` / `widhlConvertAndSend*` 系列，发布确认场景用 `clearanceConvertAndSendWithPublisherConfirm`）。现状主路径 104 个文件引用该工具类；存量约 19 处直接注入 RabbitTemplate（多为 cdtc 自有 `RabbitMqCdtcUtils` 与历史 Service），新增发送代码不延续直接注入的写法。
- LOCAL-MQ-05 | 提示 | RabbitMQ 连接工厂、RabbitTemplate、发布确认回调的配置集中在 clearance-common `com.dhl.common.config.rabbit`（`ClearanceConnectionConfig`、`ClearanceConnectionConfirmConfig`、`WidhlConnectionConfig`、`WidhlProdConnectionConfig`、`BaseRabbitConnectionFactory`）；模板 Bean 名以 `RabbitTemplateConstant` 常量引用，禁止硬编码 Bean 名字符串。修改确认回调/发送工具时，需同步评估两个监听器（clearance-task、clearance-sre 的 `ClearanceMqPublisherConfirmEventListener`）的语义。

## 3 常量与代码风格

- LOCAL-STYLE-01 | 提示 | 通用数字/长度常量优先复用 `SystemConstant`（`MINUS_ONE`、`ZERO_NUMBER`、`ONE_NUMBER`、`TWO_NUMBER`、`THOUSAND`、`ONE_THOUSAND_FIVE_HUNDRED` 等，SystemConstant.java:135 有 THOUSAND=1000）；新增前先查重——注意该类已存在 `TWO=2` 与 `TWO_NUMBER=2`、`ONE_NEGATIVE_NUMBER=-1` 与 `MINUS_ONE` 等历史重复定义，不要再新增同义常量。
- LOCAL-STYLE-02 | 提示 | 文件头保留版权注释（`Copyright (c) ... Beijing Huimor`），类 Javadoc 带作者与创建日期；新文件沿用。

## 4 Redis

- LOCAL-REDIS-01 | 警告 | 读写统一走 clearance-common `com.dhl.common.utils.RedisUtil` 门面，业务代码禁止直接注入 `RedisTemplate`；key 必须引用 clearance-common `constant/RedisKeyConstants` 常量（冒号分段 `ib:<域>:<场景>[:<标识>]`，占位符 `%s`），禁止内联字符串。（现状：直接注入 RedisTemplate 的仅 RedisUtil/RedissonUtil 自身等 3 处，业务面 0；RedisKeyConstants 全部 key 按该形态，如 `ib:clearance:auth:cicp:token`。）
- LOCAL-REDIS-02 | 警告 | 写入必须显式 TTL：一律走带 `timeout` 的重载（`setString(key, value, timeout, unit)`、`incr`、`putHashValues` 等），过期时间统一引用 `constant/RedisExpirationTimeConstants`，禁止魔法数字；无 TTL 的 `setString(key, value)` 重载不再新增调用（与 DHL-16.2「必须设置 TTL」同旨）。（现状：业务 setString 调用全部带 TTL，过期时间取 SystemConstant/RedisExpirationTimeConstants。）
- LOCAL-REDIS-03 | 警告 | 禁止新增 `RedisUtil.keys(pattern)`、`deleteByPrefix` 调用及任何全量扫描/清空命令（与 DHL-16.4 同旨）；批量读写用已知 key 集合或 MGET，按前缀清理需改为显式登记的 key 列表。（现状：`keys` 无业务调用；`deleteByPrefix` 仅 clearance-cdtc 1 处存量调用，不追溯。）

## 5 分布式锁

- LOCAL-LOCK-01 | 警告 | 方法级互斥统一用 clearance-common `com.dhl.common.annotation.DistributedLock` 注解（`scene` 大写下划线场景名、`keyExpression` 为 SpEL 资源主键，由切面统一加解锁）；非方法级场景用 clearance-common `RedissonUtil` 手动锁，`tryLock` 成功后必须在 `finally` 中释放（RedissonUtil 只负责加锁，不代为解锁），禁止业务代码直接操作 `RedissonClient`；data-center 域锁场景标识沿用 `data-center-common` 的 `RedissonLockKeyEnum`。（现状：`@DistributedLock` 全仓 14 处，如 `RECEIVE_AI_OCR_PROCESS`、`DATA_CENTER_TASK_INIT`；手动锁经 `IBWaybillQueryServiceImpl` 等走 RedissonUtil。）

## 6 Feign 降级

- LOCAL-FEIGN-01 | 警告 | FeignClient 降级统一 `fallbackFactory = XxFallback.class`（实现 `FallbackFactory<T>`），在 `create(Throwable cause)` 中统一取堆栈，各方法熔断日志必须带「入参 JSON + 异常堆栈」并返回该接口约定的 error 响应；新增客户端禁止使用裸 `fallback =`（无 cause，熔断时无法排障）。（现状：全仓 fallbackFactory 85 处 vs fallback 32 处存量；ICCP-25584 已将 file-ib 的 DataCenterIn/DataCenterOut/ImageFactory 三个客户端全部迁移 fallbackFactory。）

## 7 批量 SQL 分批

- LOCAL-BATCH-01 | 严重 | 使用 `JavaUtil.pageForEach` / `pageForEachReturn` 分批执行 SQL 时，批次大小必须满足 `批大小 × 单条 SQL 占位符参数数 ≤ 2100`（SQL Server 单语句参数上限），不满足即运行时报「The incoming request has too many parameters」：单占位符（单列 IN / DELETE IN / UPDATE IN）用 `JavaUtil.TWO_THOUSAND`；多列 INSERT / 多参 UPDATE 按 `2100 ÷ 每行参数数` 向下取整并留余量（每行 7 参 → ≤200，每行 20+ 参 → ≤50），并在调用处注释写明「每行参数数 × 批次 = 参数预算」；修改批量 Mapper XML 增删列时必须同步复核所有调用方的批大小——XML 加列而批大小未缩小同样命中本条。（现状：全仓 1424 处调用，批次值随 SQL 参数数递减——单占位符用 `JavaUtil.TWO_THOUSAND`/`SystemConstant.THOUSAND`，多列 `file_document` insertBatch 用 50、file-ib `insertBatchResult`（7 参/行）用 200；`archive-live` 与 `clearance-assignment` 存有 6 处「不存在 maximum of 2100 parameters」踩坑注释。）

## 8 开放接口排序

- LOCAL-SORT-01 | 警告 | 开放前端的列表查询接口，排序参数统一用 `com.dhl.common.model.QuerySort`（`field` 前端字段名、`isAsc` 1 升序/0 降序）接收；实体可排序字段标注 `com.dhl.common.sort.TableField`（`tableField` 数据库列名、`tableAlias` 表前缀、`defaultOrder` + `defaultOrderIndex` 声明默认排序、`isOrder=false` 排除排序）；服务层经 `com.dhl.common.sort.SqlOrder.SqlFieldMap#getOrderStr(sort, Entity.class)` 由注解白名单映射生成 ORDER BY 片段后传给 Mapper（XML `ORDER BY ${sortField}`）；禁止把前端传入的字段名不经映射直接拼接进 SQL，禁止再新建模块级 sort 副本。（现状：clearance-common `com.dhl.common.sort` 为唯一实现，调用方 12 处分布在 common/data-process/file-client/file-ib/base-ib；file-ib 本地副本已在 ICCP-25584 删除迁移 common，`clearance-file-client-ib/.../file/client/sort` 残留 1 份旧副本不追溯，新代码不延续。）
- LOCAL-SORT-02 | 警告 | `getOrderStr` 对映射表未命中的 field 会拼出字面 `null`（`SqlOrder.java:26-41` `fieldMap.get` 返回 null 直接 append → `ORDER BY null` SQL 异常）：实体删除/重命名 @TableField 字段时，必须同步处理前端可传的旧排序字段——在 queryList 中转换为新的映射字段（如 awbNo → awbNoMin/awbNoMax），或保留映射；条件允许时优先修复 `getOrderStr` 对未命中的行为（跳过或抛业务异常），不要带病输出。（现状：ICCP-25584 中 FileBatchUpload 移除 gtwId/splitAwbNo 注解后未处理对应排序字段，属本条警示场景。）

