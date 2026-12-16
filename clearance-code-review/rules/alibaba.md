# 阿里巴巴 Java 开发手册

来源：《阿里巴巴 Java 开发手册》。这里只保留能在 diff 上检查的强制项。数据库类型、字符集、表字段命名以 [DHL 规范](dhl.md) 为准。

每条格式：`ID | 默认级别 | 检查`。

## 命名与常量

- ALI-NAME-01 | 警告 | 类名 UpperCamelCase；方法、参数、局部变量 lowerCamelCase；常量全大写、下划线分隔。禁止拼音与英文混用，禁止 `_` 或 `$` 开头、结尾。
- ALI-NAME-02 | 警告 | POJO 的布尔字段不要加 `is` 前缀，避免序列化与框架解析错误。
- ALI-NAME-03 | 提示 | 抽象类以 `Abstract` 或 `Base` 开头；异常类以 `Exception` 结尾；测试类以被测类名开始、`Test` 结尾。
- ALI-CONST-01 | 警告 | 重复出现的字面量提取为常量。禁止魔法值散落在逻辑判断中。

## 对象与数值

- ALI-OOP-01 | 严重 | 禁止用 `==` 比较两个包装对象的值。整数包装类型用 `equals` 或 `Objects.equals`，浮点数按 ALI-OOP-02 处理。判空和已拆箱的基本类型比较不属于对象引用比较。
- ALI-OOP-02 | 严重 | 浮点数禁止用 `==` 或 `equals` 判断相等。金额以 DHL 的 `decimal` 为准。
- ALI-DATE-01 | 警告 | 年份格式用 `yyyy`，不用 `YYYY`。禁止在多线程共享 `SimpleDateFormat`。

## 集合与并发

- ALI-COLL-01 | 严重 | `foreach` 中禁止直接 `remove` / `add`。使用 `Iterator` 或并发安全容器。
- ALI-COLL-02 | 警告 | `Arrays.asList` 的结果禁止再 `add` / `remove`。`subList` 的结果禁止强转成 `ArrayList`。
- ALI-COLL-03 | 提示 | 判空用 `isEmpty()`，不比较 `size() == 0`。
- ALI-CONC-01 | 严重 | 禁止用 `Executors` 创建线程池。显式使用 `ThreadPoolExecutor`，并命名线程。
- ALI-CONC-02 | 严重 | 线程池里使用的 `ThreadLocal` 必须在 `finally` 中 `remove`。
- ALI-CONC-03 | 警告 | 避免在方法中反复创建锁、线程池和 `SimpleDateFormat`。分别核实共享锁的作用域、线程池的关闭路径和日期格式化器的复用安全性。

## 控制语句与异常

- ALI-CTRL-01 | 警告 | `switch` 必须包含 `default`。`if` 条件里禁止赋值。
- ALI-CTRL-02 | 提示 | 条件嵌套超过 3 层时提示拆分。
- ALI-EX-01 | 严重 | 禁止空 `catch`。禁止用异常做正常流程控制。捕获后要么处理，要么带上下文抛出。
- ALI-EX-02 | 严重 | 事务方法里捕获异常后继续返回成功，且没有回滚，标严重。

## 日志与安全

- ALI-LOG-01 | 警告 | 禁止 `System.out` / `System.err` / `e.printStackTrace()`。日志使用占位符，禁止用字符串拼接拼日志。异常日志保留堆栈。
- ALI-LOG-02 | 严重 | 日志、注释、异常信息中禁止出现明文密码、密钥、完整证件号、银行卡号。
- ALI-SEC-01 | 严重 | 禁止拼接 SQL。使用预编译参数。
- ALI-SEC-02 | 严重 | 对外入口必须校验参数。分页、上传、批量操作要有上限。

## SQL 参考项

仅在与 DHL 不冲突时使用。SQL Server 的类型、索引名、默认字段以 DHL 第 7 章为准。

- ALI-SQL-01 | 严重 | 禁止 `SELECT *`。
- ALI-SQL-02 | 严重 | `UPDATE` / `DELETE` 必须带 `WHERE`。
- ALI-SQL-03 | 警告 | 查询需要明确列、分页和索引条件，禁止全表扫描写法却不加说明。
