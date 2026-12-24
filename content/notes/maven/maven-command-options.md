---
title: Maven 示例命令里的 -q 与 -cp 是什么
date: 2026-12-24T17:35:00+08:00
description: 结合 tech-labs 中 maven/profiles/step-01-basic 的实测，区分 mvn 的 -q 静默模式与 java 的 -cp 类路径参数，并给出输出差异与常见混淆点。
tags: [maven, java, cli]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「`mvn -q clean compile -Pprod`，`-q` 是啥意思？」
>
> 「`java -cp target/classes ...`，`-cp` 啥意思？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 练习 Maven profiles，照着 [step 1 README](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/README.md) 进入目录执行 `mvn -q clean compile -Pprod` 和 `java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp` 时，对这两个短选项产生疑问。本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。

## 一句话结论 {#tldr}

`-q` 和 `-cp` 分属两个不同的命令：

- `-q` 是 `mvn` 的静默模式（`--quiet`），让 Maven 只输出错误；构建成功时不再刷构建日志。
- `-cp` 是 `java` 的类路径选项（`-classpath` 的缩写），告诉 JVM 去 `target/classes` 里找要运行的主类以及程序要读取的资源文件。

`-q` 不改变编译结果，`-cp` 也不是 Maven 的参数；两者只是恰好出现在同一段「先编译、再运行」的示例里。

## 先分清每条命令是谁的参数 {#which-command}

| 片段 | 属于谁 | 作用 |
| --- | --- | --- |
| `mvn` | Maven CLI | 启动 Maven |
| `-q` | Maven 选项 | 静默输出，只显示错误；`--quiet` 的缩写 |
| `clean compile` | Maven goal / 生命周期阶段 | 清理 `target` 并编译主代码 |
| `-Pprod` | Maven 选项 | 显式激活 `prod` profile（见 [Maven 多 Profile 激活与合并顺序](../profile-activation-order/)） |
| `java` | JDK 启动器 | 启动 JVM 运行主类 |
| `-cp target/classes` | `java` 选项 | 指定类路径；`-classpath` 的缩写 |
| `io.github.daihaowxg.mavenprofiles.ProfileDemoApp` | 主类全限定名 | 要运行的 `main` 类 |

## -q：Maven 的静默模式 {#quiet}

`mvn --help` 对它的说明是 `-q,--quiet  Quiet output - only show errors`。正常构建时 Maven 会打印项目扫描、插件执行过程和 `BUILD SUCCESS` 等日志；加上 `-q` 后只保留错误信息。

**实测**（Maven 3.9.9 / JDK 21.0.9）：

```bash
cd step-01-basic

mvn clean compile -Pprod          # 打印大量 [INFO] 构建日志，末尾为 BUILD SUCCESS
mvn -q clean compile -Pprod       # 成功时不输出任何内容，退出码 0
```

本次实测 `-q` 成功构建时标准输出与标准错误合计 0 字节。如果命令出错，`[ERROR]` 行仍会打印，退出码为 1（例如执行一个不存在的 goal）。

## -cp：Java 的类路径 {#classpath}

`java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp` 里：

- `target/classes` 是 `mvn compile` 的输出目录：编译后的 `ProfileDemoApp.class` 和资源过滤后的 `app.properties` 都在这里。
- `-cp` 把这个目录加入 JVM 的类路径：JVM 按全限定名在类路径里查找主类，`ProfileDemoApp` 运行时通过 `ProfileDemoApp.class.getResourceAsStream("/app.properties")` 读取配置也走同一份类路径。
- 多个目录或 jar 用 `:` 分隔（macOS / Linux；Windows 为 `;`）。`-classpath` 与 `-cp` 等价，`--class-path` 也可用。

**实测**：

```bash
# 带 -cp：找到主类和 app.properties
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

```text
== maven-profiles-step-01 ==
app.env = prod
greeting = Hello from prod
```

```bash
# 不带 -cp：当前目录不在类路径中，找不到主类
java io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

```text
错误: 找不到或无法加载主类 io.github.daihaowxg.mavenprofiles.ProfileDemoApp
原因: java.lang.ClassNotFoundException: io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

把 `-cp` 换成 `-classpath` 输出相同。

## 放回完整流程看 {#full-flow}

step 1 README 的两行命令是一组「编译 → 运行」：

```bash
cd step-01-basic
mvn -q clean compile -Pprod
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

1. `mvn -q clean compile -Pprod`：激活 `prod` profile，清理并编译，资源过滤把 `app.properties` 里的 `${app.env}`、`${greeting}` 替换为 prod 值写入 `target/classes/app.properties`（细节见 [什么是 Maven 资源过滤](../resource-filtering/)）。`-q` 只负责让这一步不刷构建日志。
2. `java -cp target/classes ...`：从 `target/classes` 这个类路径加载主类和 `app.properties`，打印过滤后的结果。

所以把 `-q` 去掉也能得到同样结果，只是屏幕上会多出构建日志；而 `java` 去掉 `-cp` 则找不到主类。

## 容易混淆的点 {#pitfalls}

- `-q` 不是让程序静音：它只收窄 Maven 自己的构建日志，随后 `java` 打印的程序输出不受影响。
- `-cp` 属于 `java` 而不是 `mvn`：它只在运行 JVM 时告诉它类路径；编译期的依赖由 Maven 的 `<dependencies>` 管理，编译产物落在 `target/classes`，两者别混在一起。
- `target/classes` 不是源码目录：必须先 `mvn compile` 生成，再 `java -cp target/classes ...`，否则同样会找不到类。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles/step-01-basic

# 对比 -q：有构建日志 vs 成功时无输出
mvn clean compile -Pprod
mvn -q clean compile -Pprod

# 对比 -cp：能运行 vs 找不到主类
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
java io.github.daihaowxg.mavenprofiles.ProfileDemoApp

# 查看 Maven 自带的选项说明
mvn --help | grep -E -- '-q|--quiet'
```
