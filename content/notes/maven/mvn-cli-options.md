---
title: mvn 命令参数速查
date: 2026-12-24T17:40:00+08:00
description: 记录 mvn 命令的基本结构、-q 静默模式的含义与实测，并速查常用 mvn 命令行参数及其在 tech-labs 中的用法。
tags: [maven, cli]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「`mvn -q clean compile -Pprod` 里的 `-q` 是什么意思？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 练习 Maven profiles，照着 [step 1 README](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/README.md) 执行 `mvn -q clean compile -Pprod` 时，对 `-q` 产生疑问。本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。

## 一句话结论 {#tldr}

`-q` 是 `mvn` 命令的静默模式选项，等价于 `--quiet`：只输出错误信息，构建成功时不再打印 `[INFO]` 构建日志。它和 `-Pprod`、`-D...`、`-s ...` 一样，都是 Maven CLI 的选项；`clean`、`compile`、`package` 则是生命周期阶段，`help:active-profiles` 这类是插件 goal。

## 命令结构 {#command-structure}

`mvn --help` 给出的基本结构是：

```text
usage: mvn [options] [<goal(s)>] [<phase(s)>]
```

| 部分 | 含义 | 本文涉及或实验里的例子 |
| --- | --- | --- |
| `options` | `mvn` 启动选项 | `-q`、`-Pprod`、`-Denv=prod`、`-s settings-demo.xml` |
| `goal(s)` | 插件目标 | `help:active-profiles`、`help:effective-pom` |
| `phase(s)` | 生命周期阶段 | `clean`、`compile`、`package` |

实验里选项既有写在 goal / 阶段前的，也有写在后面的，例如 `mvn -q clean compile -Pprod`、`mvn help:active-profiles -Pprod`，两种位置都能执行。

`mvn compile` 只负责编译并把产物写入 `target/classes`；运行主类要另起 `java` 命令，那属于 `java` 启动器的参数，见 [java 命令里的 -cp 是什么](../../java/java-command-classpath/)。

## -q：Maven 静默模式 {#quiet}

`mvn --help` 对它的说明是 `-q,--quiet  Quiet output - only show errors`。

**实测**（Maven 3.9.9 / JDK 21.0.9）：

```bash
cd step-01-basic

mvn clean compile -Pprod          # 打印大量 [INFO] 构建日志，末尾为 BUILD SUCCESS
mvn -q clean compile -Pprod       # 成功时不输出任何内容，退出码 0
```

本次实测 `-q` 成功构建时标准输出与标准错误合计 0 字节。如果命令出错，`[ERROR]` 行仍会打印，退出码为 1（例如执行一个不存在的 goal）。它只收窄 Maven 自己的构建日志，不会影响随后单独运行的 `java` 命令输出。

需要更多诊断信息时用相反方向的选项：`-e`（`--errors`）输出执行错误信息，`-X`（`--debug`）输出 debug 日志。

## 常用参数速查 {#common-options}

以下为本机 Maven 3.9.9 `mvn --help` 中的常用选项；完整列表和别名以 `mvn --help` 的输出为准。

| 选项 | 长写法 | 作用 | 实验示例或备注 |
| --- | --- | --- | --- |
| `-q` | `--quiet` | 静默输出，只显示错误 | `mvn -q clean compile -Pprod` |
| `-P<id>` | `--activate-profiles <arg>` | 激活指定 profile，多个用逗号分隔 | `-Pprod`、`-Pdev,prod`，合并顺序见 [Maven 多 Profile 激活与合并顺序](../profile-activation-order/) |
| `-D<name>=<value>` | `--define <arg>` | 定义用户属性 | `-Denv=prod`（step 02、step 07），`-Ddebug`（step 04） |
| `-s <file>` | `--settings <arg>` | 指定用户 `settings.xml` | `mvn -s settings-demo.xml help:active-profiles`（step 06） |
| `-f <pom>` | `--file <arg>` | 指定备用 POM 文件，或含 `pom.xml` 的目录 | 不在当前目录构建时使用 |
| `-o` | `--offline` | 离线模式，不访问远程仓库 | 依赖已在本机缓存时断网构建 |
| `-U` | `--update-snapshots` | 强制检查远程仓库的快照更新 | 依赖 SNAPSHOT 版本时常用 |
| `-e` | `--errors` | 输出执行错误信息 | 排查构建失败 |
| `-X` | `--debug` | 输出 debug 级别日志 | 排查插件与依赖解析细节 |
| `-V` | `--show-version` | 显示 Maven 版本后继续执行构建 | 与 `-v` 不同，`-V` 不会停在版本信息 |
| `-B` | `--batch-mode` | 非交互批处理模式，并禁用彩色输出 | CI 环境常用 |
| `-ntp` | `--no-transfer-progress` | 不显示依赖下载/上传进度 | 让 CI 日志更干净 |
| `-pl <arg>` | `--projects <arg>` | 只构建 reactor 中指定的模块 | 多模块项目常用，模块可用相对路径或 `[groupId]:artifactId` 指定 |
| `-am` | `--also-make` | 配合 `-pl`，同时构建所依赖的模块 | `mvn -pl app -am compile` |
| `-T <arg>` | `--threads <arg>` | 并行构建线程数，如 `4`、`2C` | 多模块或耗时可并行时使用 |
| `-h` | `--help` | 显示 Maven 帮助信息 | `mvn --help` 查看本机完整选项 |

## 容易混淆的点 {#pitfalls}

- `-q` 属于 `mvn`，不是目标或阶段：`mvn -q clean compile` 里 `-q` 是选项，`clean`、`compile` 是阶段。
- `-q` 和 `-P` 可以同时出现，互不冲突：前者控制日志输出量，后者控制激活哪些 profile。
- `-D` 是定义属性，profile 仍然要靠 `-P` 激活，或由 `<activation>` 条件自动激活；不要和 `-P` 混用。
- 选项拼写随 Maven 版本可能增加或废弃，例如 `-cpu`、`-npu` 在 3.9.9 帮助里标为仅保留向后兼容；以本机 `mvn --help` 为准。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles/step-01-basic

# 对比 -q：有构建日志 vs 成功时无输出
mvn clean compile -Pprod
mvn -q clean compile -Pprod

# 查看本机 Maven 支持的完整参数
mvn --help

# 查看激活 profile 与生效 POM
mvn help:active-profiles -Pprod
mvn help:effective-pom -Pprod
```
