---
title: META-INF/MANIFEST.MF 是什么
date: 2026-12-24T19:56:00+08:00
description: 结合 tech-labs 中 java/jar-manifest-mf 的实测，解释 JAR 包内 META-INF/MANIFEST.MF 的结构、常用属性、Main-Class 与 Class-Path 行为、72 字节折行以及读取方式。
tags: [java, jar]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「JAR 包里的 `META-INF/MANIFEST.MF` 是啥？」

**当时现场**（2026-12-24，macOS）：前面用 `unzip -p` 查看过 Maven 打包产出的清单（见 [unzip -p 是什么](../../tools/unzip-p/)），也在 `maven/profiles/step-05-build-customization` 里见过 Maven 向清单写入 `Build-Profile: prod`。为了弄清这份文件到底管什么，把最小场景拆出来做成了实验 [java/jar-manifest-mf](https://github.com/daihaowxg/tech-labs/tree/main/java/jar-manifest-mf)。本机环境为 JDK 21.0.9（Temurin）。

## 一句话结论 {#tldr}

`META-INF/MANIFEST.MF` 是 JAR 包内的一份 UTF-8 文本清单，用 `Key: Value` 声明这个包的元数据和启动方式。`java -jar` 靠 `Main-Class` 找入口，类加载器靠 `Class-Path` 找依赖，程序和构建工具也会读取其中的实现信息、模块名和自定义属性。它本质上只是 zip 包里的一条普通文件：没有它 JAR 仍可解压或放进 `-cp`，但 `java -jar` 会报没有主清单属性，也不会自动加载额外依赖。

## 文件长什么样 {#format}

实测 `build/hello.jar` 里的清单：

```text
Manifest-Version: 1.0
Main-Class: demo.Hello
Implementation-Title: manifest-demo
Implementation-Version: 1.0.0

Name: demo/Hello.class
X-Role: entry-point
```

清单由若干段组成：

- **主段**：空行之前的 `Key: Value`，声明整个 JAR 的属性和启动方式。`Manifest-Version: 1.0` 是格式版本。
- **分段**：空行之后以 `Name: ...` 开头，声明某个 JAR 内条目或目录的属性，例如分段 `Name: demo/Hello.class` 下的 `X-Role`。签名摘要、`Sealed` 封口也放在分段里。
- **续行**：每行按 UTF-8 编码不超过 72 字节，超长值折到下一行，续行以一个空格开头，读取时拼回原值。JDK 写清单时会自动折行和拼回。
- 换行符为 CRLF，文件以空行结束。

> [!NOTE]
> 72 字节按 UTF-8 编码后的字节数计算，不是字符数。JDK 21 写超长中文属性时，实测会把一个 3 字节汉字切在两行之间（第一行在 72 字节处硬截断，剩余字节放在带前导空格的续行里），用 `Manifest` API 读取能正确拼回。手工拼清单时交给工具生成，不要按字符数截断。

## 常用属性 {#common-attributes}

| 属性 | 作用 |
| --- | --- |
| `Manifest-Version` | 清单格式版本，通常为 `1.0` |
| `Main-Class` | `java -jar` 启动的主类全名，如 `demo.Hello` |
| `Class-Path` | 依赖 JAR/目录列表，空格分隔，相对路径以当前 JAR 所在目录为基准 |
| `Implementation-Title` / `Implementation-Version` | 实现名称与版本，程序可在运行时读取 |
| `Created-By` / `Build-Jdk-Spec` | 构建工具与 JDK 信息 |
| `Automatic-Module-Name` | 未提供 `module-info.class` 时为自动模块命名 |
| `Multi-Release: true` | 声明多版本 JAR，配合 `META-INF/versions/<N>/` 按 JDK 版本加载 |
| `Sealed` | 包封口，常写在 `Name: demo/` 分段中，禁止其他 JAR 向该包追加类 |
| `Premain-Class` / `Agent-Class` | Java Agent 的入口类 |
| 自定义属性 | 构建工具与框架自行约定，如 Spring Boot 的 `Start-Class`、OSGi 的 `Bundle-*`、Maven `manifestEntries` 写入的 `Build-Profile` |

## 实测：四个关键行为 {#measured}

实验入口是 [run.sh](https://github.com/daihaowxg/tech-labs/blob/main/java/jar-manifest-mf/run.sh)，构建与断言逻辑在 [ManifestDemo.java](https://github.com/daihaowxg/tech-labs/blob/main/java/jar-manifest-mf/ManifestDemo.java)，示例类在 [src/demo/](https://github.com/daihaowxg/tech-labs/tree/main/java/jar-manifest-mf/src/demo)。运行 `./run.sh` 会编译示例、生成 JAR、调用真实 `java -jar` 并逐项断言。

### 1. 没有 Main-Class，`java -jar` 找不到入口 {#main-class-missing}

`build/plain.jar` 的清单只有 `Manifest-Version: 1.0`：

```bash
java -jar build/plain.jar
```

```text
build/plain.jar中没有主清单属性
```

JAR 仍能正常解压，只是 `java -jar` 不知道从哪个 `main` 方法启动。

### 2. Main-Class 启动，程序可读取自身清单 {#main-class}

给 `build/hello.jar` 加上 `Main-Class: demo.Hello`、`Implementation-Title` 与 `Implementation-Version` 后：

```bash
java -jar build/hello.jar
```

```text
Hello from demo.Hello
Implementation-Title = manifest-demo
Implementation-Version = 1.0.0
```

`Hello` 通过 `Hello.class.getResourceAsStream("/META-INF/MANIFEST.MF")` 读取自身清单，再用 `new Manifest(in)` 和 `getMainAttributes().getValue("Implementation-Version")` 取版本号，这就是很多程序在运行时暴露构建版本的做法。`Manifest` API 也能读分段属性：`jar.getManifest().getAttributes("demo/Hello.class").getValue("X-Role")` 返回 `entry-point`。

### 3. Class-Path 相对 JAR 所在目录解析 {#class-path}

`build/app.jar` 只包含 `demo.App`，依赖类 `demo.Greeter` 放在 `build/libs/greet.jar`，清单写：

```text
Main-Class: demo.App
Class-Path: libs/greet.jar
```

从 `build/somewhere-else` 目录启动：

```bash
(cd build/somewhere-else && java -jar ../app.jar)
```

```text
App says: Hello from libs/greet.jar
```

`libs/greet.jar` 相对 `../app.jar` 所在目录（`build/`）解析，而不是相对当前工作目录 `build/somewhere-else/`。同样的 `App` 如果清单里不写 `Class-Path`（`build/app-no-classpath.jar`），即使命令行带上 `-cp`，`java -jar` 也会忽略它并失败：

```bash
java -cp build/libs/greet.jar -jar build/app-no-classpath.jar
```

```text
Exception in thread "main" java.lang.NoClassDefFoundError: demo/Greeter
	at demo.App.main(App.java:5)
Caused by: java.lang.ClassNotFoundException: demo.Greeter
	...
```

### 4. 超长属性自动折行 {#line-wrap}

`build/wrapped.jar` 写入超过 72 字节的 `X-Description`，按物理行查看：

```text
 1 | 21 bytes | Manifest-Version: 1.0
 2 | 72 bytes | X-Description: This value is deliberately longer than seventy-two bytes 
 3 | 65 bytes |  so the JDK manifest writer must wrap it onto continuation lines.
 4 |  0 bytes | 
```

第 2 行到 72 字节后折行，第 3 行以空格开头表示它属于上一行。用 `JarFile.getManifest()` 读回时，`X-Description` 仍是完整的原字符串。

## 怎么读、怎么写 {#read-write}

- 命令行查看：`unzip -p build/hello.jar META-INF/MANIFEST.MF`（见 [unzip -p 是什么](../../tools/unzip-p/)），或 `jar xf` 后查看 `META-INF/MANIFEST.MF`。
- Java 代码读取：`new JarFile(file).getManifest()` 或 `new Manifest(inputStream)`；主段用 `getMainAttributes()`，分段用 `getEntries()` 或 `getAttributes(name)`。写 JAR 时把 `Manifest` 传给 `new JarOutputStream(out, manifest)`。
- 构建工具生成：Maven JAR Plugin 的 `<manifestEntries>`（如 [maven/profiles/step-05-build-customization/pom.xml](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-05-build-customization/pom.xml) 写入 `Build-Profile: prod`）、Spring Boot 打包插件、Gradle 都会生成或合并清单，不需要手工把文件塞进 JAR。

## 容易混淆的点 {#pitfalls}

- `Main-Class` 写的是类全名 `demo.Hello`，不是 JAR 内文件路径 `demo/Hello.class`。
- `Class-Path` 的相对路径以 JAR 所在目录为基准，不是当前工作目录；它也不能替代打包依赖，分发时要连同被引用的 JAR 一起带上，或者打成包含依赖的 fat JAR。
- `java -jar` 会忽略命令行的 `-cp` / `-classpath`，依赖只能来自清单的 `Class-Path` 或 JAR 自身内容。这与直接用 `java -cp ... MainClass` 的查找方式不同（参见 [java 命令里的 -cp 是什么](../java-command-classpath/)）。
- `jar` 工具或构建插件会自动生成 `META-INF/MANIFEST.MF` 并处理折行；手工修改清单要用 UTF-8 并注意续行空格，签名 JAR 修改清单内容会使签名校验失效。

## 复现命令速查 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/java/jar-manifest-mf

# 编译、构建 4 组 JAR、运行并断言
./run.sh

# 查看清单与验证行为
unzip -p build/hello.jar META-INF/MANIFEST.MF
java -jar build/hello.jar
(cd build/somewhere-else && java -jar ../app.jar)
java -jar build/plain.jar
```
