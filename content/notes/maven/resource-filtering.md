---
title: 什么是 Maven 资源过滤
date: 2026-12-24T16:20:00+08:00
description: 结合 tech-labs 中 maven/profiles 的 step-01 实测，解释 Maven 资源过滤的含义、占位符替换来源、构建期边界与配置注意事项。
tags: [maven, resource-filtering, profiles]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「tech-labs 的 `maven/profiles/step-01-basic` 里，`src/main/resources/app.properties` 开启了资源过滤。Maven 资源过滤是什么？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 中练习 Maven profiles，本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。step 1 的 README 提到 `src/main/resources/app.properties` 开启了资源过滤，用来观察 profile 属性是否生效；此前没系统用过资源过滤，于是追问它的含义。

## 一句话结论 {#tldr}

资源过滤（resource filtering）是 Maven 在**构建期**把 `src/main/resources` 里的文件复制到 `target/classes` 时，把文本中的 `${...}` 占位符替换成当前生效的 Maven 属性值。它默认关闭（`filtering=false`，原样复制）；开启后 profile 的属性差异才会真正写进最终打进 jar 的配置文件。

## 在 step 1 里是怎么开启的 {#how-enabled}

配置在 [step-01-basic/pom.xml](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/pom.xml) 的 `<build><resources>` 中：

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

关键就是 `<filtering>true</filtering>`。它针对的是声明的这个资源目录，而不是整个项目里的所有文件。

## 过滤前与过滤后 {#before-after}

源文件 [step-01-basic/src/main/resources/app.properties](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/src/main/resources/app.properties) 的内容是：

```properties
app.name=${project.artifactId}
app.env=${app.env}
greeting=${greeting}
```

**实测**（2026-12-24，Maven 3.9.9 / JDK 21.0.9）：在 `step-01-basic` 目录执行 `mvn -q clean compile` 后，`target/classes/app.properties` 变为：

```properties
app.name=maven-profiles-step-01
app.env=base
greeting=Hello from base
```

再执行 `mvn -q clean compile -Pprod` 后，同一个 `target/classes/app.properties` 变为：

```properties
app.name=maven-profiles-step-01
app.env=prod
greeting=Hello from prod
```

其中：

- `${project.artifactId}` 被替换为项目坐标里的 `maven-profiles-step-01`；
- `${app.env}`、`${greeting}` 被替换为当前生效的 Maven 属性值：默认取基础 `<properties>`，激活 `prod` profile 后被 profile 里的同名属性覆盖。

## 为什么 step 1 需要它 {#why-demo-needs}

step 1 的 `ProfileDemoApp` 运行时从 classpath 读取 `/app.properties`，也就是 `target/classes/app.properties`，然后把键值打印出来。如果不开资源过滤，复制过去的仍是 `${app.env}` 这样的字面字符串，程序打印的永远是占位符，看不出 profile 到底有没有生效。

在 [step-01-basic 目录](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 编译后可以直接查看过滤结果：

```bash
cat target/classes/app.properties
```

## 占位符的值从哪里来 {#property-sources}

`${...}` 会按 Maven 的属性解析规则替换，本实验实测涉及的来源包括：

| 来源 | 示例 | 本实验实测位置 |
| --- | --- | --- |
| `project.*` 项目模型值 | `${project.artifactId}` | step 1 过滤为 `maven-profiles-step-01` |
| POM 基础 `<properties>` | `<app.env>base</app.env>` | step 1 默认构建 |
| 激活 profile 的 `<properties>` | `prod` profile 的 `<app.env>prod</app.env>` | step 1 `-Pprod` |
| `settings.xml` 中 profile 的属性 | `<app.env>from-settings</app.env>` | step 6 使用 `-s settings-demo.xml` 时，settings profile 优先于 POM 基础值和 POM profile 值 |

此外，Maven 还支持 `-D` 命令行用户属性、系统属性（如 `${java.version}`）、环境变量（如 `${env.HOME}`）等来源；未在本实验中逐一展开。

如果占位符找不到对应属性，Maven 通常会保留字面量不替换。**实测**：step 3 在 `activeByDefault` 因 `-Pquality` 失效后，`target/classes/app.properties` 中出现过：

```properties
app.env=${app.env}
greeting=${greeting}
```

## 构建期行为，不是运行期行为 {#build-vs-runtime}

资源过滤在 `mvn compile` / `mvn package` 阶段完成，替换后的值会被写死进 `target/classes` 和 jar。因此：

- 想换一套值，要带对应 profile 重新构建，而不是改运行时参数；
- 它和 Spring 启动时解析的 `${...}` 占位符不是一回事。过滤时如果误把包含 Spring 占位符的文件也纳入过滤，可能被 Maven 提前替换或在找不到属性时留下原样，需要明确控制范围。

## 常见坑与配置建议 {#pitfalls}

1. **占位符没有替换**：按顺序检查资源目录是否设了 `<filtering>true</filtering>`、对应属性在当前激活的 profile 下是否有值、直接查看 `target/classes` 里的过滤结果。
2. **过滤范围要收窄**：`filtering=true` 会处理该资源目录下的文本文件，不要随意覆盖含 `${...}` 语法的脚本、前端资源或配置文件。step 5 演示了拆目录的用法：把环境专属资源放到 `src/main/resources-${app.env}`，与基础资源分开声明。
3. **可以用 `<includes>` / `<excludes>` 精确控制**：只让需要的文件参与过滤，二进制文件不要纳入过滤范围。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`），然后执行：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles

# 运行全部 7 个步骤的端到端校验
./verify.sh

# 编译并打印 step 1 结果
./run-step.sh step-01-basic
./run-step.sh step-01-basic -Pprod

# 直接看过滤后的文件
cd step-01-basic
mvn -q clean compile && cat target/classes/app.properties
mvn -q clean compile -Pprod && cat target/classes/app.properties
```
