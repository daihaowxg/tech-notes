---
title: java 命令里的 -cp 是什么
date: 2026-12-24T17:40:00+08:00
description: 结合 tech-labs 中 step-01-basic 的实测，解释 java 启动器的 -cp 类路径选项：它如何找到主类与 app.properties，以及缺少 -cp 时的报错。
tags: [java, cli]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「`java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp` 里的 `-cp` 是什么意思？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 练习 Maven profiles，照着 [step 1 README](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/README.md) 先执行 `mvn -q clean compile -Pprod`，再执行 `java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp` 时，对 `-cp` 产生疑问。本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。

## 一句话结论 {#tldr}

`-cp` 是 `java` 命令的选项，`-classpath` 的缩写（也可写 `--class-path`），用来指定 JVM 的类路径。它告诉 JVM 去 `target/classes` 里查找主类，以及查找程序运行时读取的资源文件。它属于 `java` 启动器，不是 Maven 的参数。

## 这条命令里谁是谁 {#which-part}

```bash
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

| 片段 | 含义 |
| --- | --- |
| `java` | JDK 启动器，启动一个 JVM 进程 |
| `-cp target/classes` | `java` 的类路径选项及其值 |
| `io.github.daihaowxg.mavenprofiles.ProfileDemoApp` | 要运行的主类全限定名 |

上一条 `mvn -q clean compile -Pprod` 是 Maven 命令，负责把源码编译并处理资源后写入 `target/classes`；这一条 `java ...` 是独立的 Java 启动命令。Maven 的参数见 [mvn 命令参数速查](../../maven/mvn-cli-options/)。

## -cp 具体做了什么 {#how-it-works}

- `target/classes` 是 `mvn compile` 的输出目录：里面有编译后的 `ProfileDemoApp.class`，以及资源过滤后的 `app.properties`。
- 主类查找：JVM 按全限定名在类路径中定位 `io.github.daihaowxg.mavenprofiles.ProfileDemoApp` 并执行其 `main` 方法。
- 资源读取：`ProfileDemoApp` 运行时通过 `ProfileDemoApp.class.getResourceAsStream("/app.properties")` 读取配置，这个资源同样从类路径里加载，所以 `target/classes/app.properties` 也在 `-cp` 范围内。
- 多个目录或 jar 用 `:` 分隔（macOS / Linux；Windows 用 `;`）。`app.properties` 在构建期被替换成什么内容，见 [什么是 Maven 资源过滤](../../maven/resource-filtering/)。

## 实测 {#measured}

带 `-cp` 时可以正常运行并打印过滤后的配置（Maven 3.9.9 / JDK 21.0.9）：

```bash
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

```text
== maven-profiles-step-01 ==
app.env = prod
greeting = Hello from prod
```

不带 `-cp` 时当前目录不在类路径中，JVM 找不到主类：

```bash
java io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

```text
错误: 找不到或无法加载主类 io.github.daihaowxg.mavenprofiles.ProfileDemoApp
原因: java.lang.ClassNotFoundException: io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```

把 `-cp` 换成 `-classpath` 输出相同。

## 容易混淆的点 {#pitfalls}

- `-cp` 属于 `java` 而不是 `mvn`：不要把它写进 `mvn` 命令；它只在启动 JVM 时由 `java` 启动器解析。
- 先编译再运行：`target/classes` 由 `mvn compile` 生成，未编译时即使带上 `-cp target/classes` 也找不到主类。
- 三个等价写法：`-cp`、`-classpath`、`--class-path`；完整长选项写法不需要缩写记忆。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles/step-01-basic

mvn -q clean compile -Pprod

# 带 -cp：能运行并打印 prod 配置
java -cp target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp

# 不带 -cp：找不到主类
java io.github.daihaowxg.mavenprofiles.ProfileDemoApp

# 等价写法
java -classpath target/classes io.github.daihaowxg.mavenprofiles.ProfileDemoApp
```
