---
title: unzip -p 是什么
date: 2026-12-24T19:39:00+08:00
description: 结合 tech-labs 中 maven/profiles/step-05-build-customization 的实测，解释 unzip -p 如何不解压直接输出 jar 内文件内容，以及与 -l、常规解压的区别。
tags: [tools, unzip, jar]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「tech-labs 的 `maven/profiles/step-05-build-customization` 中，`unzip -p target/maven-profiles-step-05-prod.jar deploy-note.txt` 是什么意思？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-05-build-customization](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-05-build-customization) 中练习 profile 定制构建，执行 `mvn -q clean package -Pprod` 后，[README](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-05-build-customization/README.md) 里的 `unzip -p target/maven-profiles-step-05-prod.jar deploy-note.txt` 用来确认 `resources-prod` 里的 `deploy-note.txt` 已打进 jar 并完成占位符替换。本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。

## 一句话结论 {#tldr}

`unzip -p` 会读取 zip/jar 压缩包，把指定文件的内容直接输出到标准输出（终端），不会解压写到当前目录。jar 本质上是 zip 格式，所以这里是用 `unzip` 查看 jar 根目录下的 `deploy-note.txt` 内容。

## 拆开看这条命令 {#breakdown}

```bash
unzip -p target/maven-profiles-step-05-prod.jar deploy-note.txt
```

| 片段 | 含义 |
| --- | --- |
| `unzip` | 读取和解压 zip 的命令；jar 是 zip 格式，可以直接读取 |
| `-p` | 把选定文件内容输出到标准输出，不落盘 |
| `target/maven-profiles-step-05-prod.jar` | `mvn -q clean package -Pprod` 产出的 jar |
| `deploy-note.txt` | jar 内的文件路径，源文件是 `src/main/resources-prod/deploy-note.txt`，构建时资源过滤已将 `${...}` 替换为 prod 值 |

## 实测 {#measured}

```bash
cd maven/profiles/step-05-build-customization
mvn -q clean package -Pprod

unzip -p target/maven-profiles-step-05-prod.jar deploy-note.txt
```

```text
profile=prod
db=jdbc:oracle:thin:@prod-db:1521:app
banner=Production build
```

同一条命令也可以查看 jar 内的 manifest：

```bash
unzip -p target/maven-profiles-step-05-prod.jar META-INF/MANIFEST.MF
```

```text
Manifest-Version: 1.0
Created-By: Maven JAR Plugin 3.4.1
Build-Jdk-Spec: 21
Build-Profile: prod
```

## 和相近命令的区别 {#comparison}

| 命令 | 行为 |
| --- | --- |
| `unzip -l <jar>` | 列出 jar 内文件清单，不输出文件内容 |
| `unzip -p <jar> <文件>` | 把指定文件内容直接输出到终端，不生成文件 |
| `unzip <jar> <文件>` | 把指定文件真正解压到当前目录 |

## 在 step 05 里验证什么 {#context}

step 05 通过 profile 属性切换 `src/main/resources-${app.env}` 资源目录：默认构建使用 `resources-dev`，`-Pprod` 使用 `resources-prod`。`deploy-note.txt` 的源文件内容是 `${app.env}`、`${db.url}`、`${banner}` 占位符，构建期资源过滤把它们替换成当前生效的属性值（见 [什么是 Maven 资源过滤](../../maven/resource-filtering/)）。

`unzip -p ... deploy-note.txt` 打印出 `profile=prod` 等内容，说明 prod 专属资源目录的过滤结果确实进入了最终 jar；`unzip -p ... META-INF/MANIFEST.MF` 则验证 `prod` profile 配置的 manifest 条目。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles/step-05-build-customization

mvn -q clean package -Pprod

# 不解压查看 jar 内指定文件
unzip -p target/maven-profiles-step-05-prod.jar deploy-note.txt
unzip -p target/maven-profiles-step-05-prod.jar META-INF/MANIFEST.MF

# 列出 jar 内文件
unzip -l target/maven-profiles-step-05-prod.jar
```
