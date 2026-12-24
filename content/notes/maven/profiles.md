---
title: Maven Profiles 是什么
date: 2026-12-24T19:58:00+08:00
description: 结合 tech-labs 中 maven/profiles 的 7 步实测，梳理 Maven Profile 的定义位置、激活方式、属性覆盖顺序、构建定制、settings.xml 与多模块继承。
tags: [maven, profiles]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「tech-labs 里有一套 `maven/profiles` 的 7 步练习，Maven Profile 到底是什么？有哪几种激活方式、能改哪些构建内容，又有哪些坑？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles) 中按 `step-01` 到 `step-07` 练习 Maven profiles，本机环境为 Maven 3.9.9、JDK 21.0.9（Temurin）。每一步都用资源过滤把当前生效的属性写进 `app.properties` 再打印出来，7 个步骤的初始状态由 `./verify.sh` 做端到端断言。

## 一句话结论 {#tldr}

Maven Profile 是写在 `pom.xml` 或 `settings.xml` 里的一组可选配置，有唯一的 `id`；当它通过命令行 `-P`、激活条件或 `activeProfiles` 生效时，其中的属性、依赖、插件、资源目录等会合并进本次构建的 Effective POM。它决定的是**本次构建怎么打**，不是运行期开关：换一套 profile 值需要重新构建。

## Profile 定义在哪里 {#where-defined}

| 位置 | 作用范围 | 本实验里用到的配置 | 对应步骤 |
| --- | --- | --- | --- |
| `pom.xml` 的 `<profiles>` | 项目级，随代码提交，团队共享 | `<properties>`、`<dependencies>`、`<build>`（资源目录、`finalName`、插件） | step 01–05、07 |
| `settings.xml` 的 `<profiles>` | 用户/机器级，通常不随项目提交 | `<properties>`、`<repositories>`、`<pluginRepositories>` | step 06 |

一个最小的 POM profile 结构如下，来自 [step-01-basic/pom.xml](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/pom.xml)：

```xml
<profiles>
    <profile>
        <id>prod</id>
        <properties>
            <app.env>prod</app.env>
            <greeting>Hello from prod</greeting>
        </properties>
    </profile>
</profiles>
```

`settings.xml` 的 profile 能用到的配置类型更少，不能声明 `<dependencies>`、`<build>`；个人镜像、仓库地址和本机路径适合放在这里，需要影响依赖或构建行为的配置仍应写在 `pom.xml`。

## 激活方式 {#activation}

| 激活方式 | 写法 | 实测行为 | 步骤 |
| --- | --- | --- | --- |
| 命令行显式激活 | `-Pprod`、`-Pdev,prod`、`-Pdev -Pprod` | 逗号写法与重复 `-P` 等价；多个 profile 是否同时激活与写法无关 | [step-01](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) |
| 按属性条件激活 | `<activation><property><name>env</name><value>prod</value></property></activation>`，配合 `-Denv=prod` | `<name>!env</name>` 表示属性未定义时激活；`-Ddebug` 定义了 `debug` 属性即激活 `debug` profile | [step-02](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-02-property-activation) |
| 默认激活 | `<activation><activeByDefault>true</activeByDefault></activation>` | 同一 POM 中有其他 profile 被激活时，`activeByDefault` 自动失效 | [step-03](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-03-active-by-default-and-order) |
| 隐式环境条件 | `<jdk>`、`<os>`、`<file><exists>` / `<missing>` | 同一个 `<activation>` 里的多个条件需要同时满足（AND） | [step-04](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-04-implicit-activators) |
| `settings.xml` 激活 | `<activeProfiles><activeProfile>id</activeProfile></activeProfiles>` | 用 `-s settings-demo.xml` 加载临时 settings，不污染 `~/.m2/settings.xml` | [step-06](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-06-settings-profile) |

需要特别注意 `-P` 与 `-D` 的区别：`-P` 按 id 直接激活 profile，`-D` 是定义属性。执行 `-Penv-prod` 并不会设置 `env=prod`，因此 `env-dev` 的 `<name>!env</name>` 条件仍然成立，两个 profile 会同时激活；用 `-Denv=prod`，或额外排除 `-P=-env-dev` 才能只保留一个。

多条 profile 同时激活时的覆盖顺序见 [Maven 多 Profile 激活与合并顺序](../profile-activation-order/)：Maven 把命令行传入的所有 `-P` 视为同一个待激活集合，真正决定 POM 内覆盖顺序的是 `<profiles>` 的声明顺序，后声明的覆盖先声明的。

## 属性覆盖优先级 {#precedence}

同一属性在多处定义时，本实验实测的覆盖顺序从低到高为：

| 优先级（低 → 高） | 来源 | 对应实验 |
| --- | --- | --- |
| 1 | POM 基础 `<properties>` | [step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) |
| 2 | 同一 POM 中激活的 `<profile>`，按声明顺序后者覆盖前者 | [step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic)、[step-03](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-03-active-by-default-and-order) |
| 3 | `settings.xml` 中激活的 `<profile>` | [step-06-settings-profile](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-06-settings-profile) |
| 4 | 命令行 `-Dkey=value` 用户属性 | 可在任意 step 直接叠加 `-Dapp.env=...` 验证 |

step-06 中同时加载 `settings-demo.xml` 并执行 `-Ppom-override` 时，同名属性 `app.env`、`db.url` 仍由 settings profile 胜出；只有 POM profile 独有、settings profile 未定义的 `pom.only` 才来自 POM profile。

## Profile 能定制哪些构建内容 {#build-customization}

Profile 不只是改属性。以 [step-05-build-customization/pom.xml](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-05-build-customization/pom.xml) 为例：

- `<finalName>${project.artifactId}-${app.env}</finalName>`：产物 jar 名随 profile 从 `...-dev.jar` 变成 `...-prod.jar`。
- `<resources>` 声明 `src/main/resources-${app.env}` 专属资源目录：`-Pprod` 时加载 `resources-prod`，同名文件覆盖基础资源目录中的版本。资源里的 `${...}` 替换规则见 [什么是 Maven 资源过滤](../resource-filtering/)。
- `prod` profile 追加 `commons-lang3` 依赖，`mvn help:effective-pom -Pprod` 可以看到它进入有效 POM。
- `prod` profile 配置 `maven-jar-plugin`，在 `META-INF/MANIFEST.MF` 写入 `Build-Profile: prod`。

## 多模块项目中的 profile 继承 {#multi-module}

[step-07-multi-module](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-07-multi-module) 验证了三件事：

- 父 POM 的 profile 被激活后，其效果（属性、插件配置）会继承给子模块：`-Denv=prod` 让 `app` 和 `lib` 都输出 `app.env = prod`。
- 子模块自己的 profile 只影响自己：`-Pchild-greeting` 改变 `app` 的 `greeting`，`lib` 仍使用父 POM profile 提供的值。
- 在子模块目录单独构建时仍会加载父 POM，`cd app && mvn -q clean compile -Denv=prod` 依然能触发父 POM 的 `env-prod`。

## 常见坑与建议 {#pitfalls}

1. **不要把关键默认值只放在 `activeByDefault` 里**：同一 POM 中任何其他 profile 被激活都会让它失效。step-03 中执行 `-Pquality` 后默认 profile 退出，且基础属性没有兜底，`app.properties` 里直接残留了 `${app.env}`、`${greeting}`。应把通用默认值放到 profile 外的 `<properties>`，或用 `<name>!env</name>` 这类互补条件激活默认 profile。
2. **避免多个互斥环境 profile 同时激活**：`dev` 和 `prod` 同时生效时只能依赖 POM 声明顺序决定覆盖，隐蔽且易错；需要组合时让不同维度（如环境与质量开关）修改的属性键互不重叠。
3. **`-P` 不负责定义属性**：`-Penv-prod` 可能让 `!env` 默认 profile 一起激活；按属性设计时优先用 `-Denv=prod`，或显式排除不需要的 profile。
4. **`settings.xml` profile 不适合承载团队构建差异**：它只在本机生效且配置类型受限；同事拉下仓库后无法复现。环境差异用 `pom.xml`，个人路径与仓库配置放 `settings.xml`。
5. **profile 是构建期的**：属性值在编译、打包阶段经资源过滤写进产物，改 profile 后需要重新构建；不要把它当运行期配置中心。

## 7 步练习与相关笔记 {#steps}

| 步骤 | 主题 | 关键命令 |
| --- | --- | --- |
| [step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) | 定义 profile、`-P` 显式激活、多个 profile 与声明顺序 | `-Pdev`、`-Pprod`、`-Pdev,prod` |
| [step-02-property-activation](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-02-property-activation) | 按属性激活、`!env` 默认环境、`-P` 与 `-D` 的区别 | `-Denv=prod`、`-Ddebug` |
| [step-03-active-by-default-and-order](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-03-active-by-default-and-order) | `activeByDefault` 失效的坑、profile 声明顺序 | `-Pquality`、`-Pcolor-a,color-b` |
| [step-04-implicit-activators](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-04-implicit-activators) | JDK、OS、文件条件激活与多条件 AND | `-Dcombo`、增删 `feature.flag` |
| [step-05-build-customization](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-05-build-customization) | profile 控制资源目录、`finalName`、依赖、插件 | `mvn clean package -Pprod` |
| [step-06-settings-profile](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-06-settings-profile) | `settings.xml` 中的用户级 profile 与优先级 | `-s settings-demo.xml` |
| [step-07-multi-module](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-07-multi-module) | 多模块项目中 profile 效果的继承与子模块独立性 | `mvn compile -Denv=prod -Pchild-greeting` |

延伸阅读：

- [什么是 Maven 资源过滤](../resource-filtering/)：step-01 打印 profile 属性用到的 `<filtering>true</filtering>`。
- [Maven 多 Profile 激活与合并顺序](../profile-activation-order/)：多 profile 同时激活时的覆盖规则与 `help:active-profiles` 实测。
- [mvn 命令参数速查](../mvn-cli-options/)：`-P`、`-D`、`-s`、`-q` 等命令行选项。
- [unzip -p 是什么](../../tools/unzip-p/)：查看 step-05 产出的 jar 内 `deploy-note.txt` 和 manifest。

## 排查与复现命令 {#quick-reference}

在本地检出配套代码仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（已检出可跳过 `git clone`）：

```bash
git clone https://github.com/daihaowxg/tech-labs.git
cd tech-labs/maven/profiles

# 端到端校验 7 个 step 的初始状态
./verify.sh

# 逐步体验显式激活、属性激活、activeByDefault 与隐式条件
./run-step.sh step-01-basic -Pprod
./run-step.sh step-02-property-activation -Denv=prod -Ddebug
./run-step.sh step-03-active-by-default-and-order -Pquality
./run-step.sh step-04-implicit-activators -Dcombo

# 查看当前激活的 profile 与合并后的 Effective POM
cd step-01-basic
mvn help:active-profiles -Pprod
mvn help:effective-pom -Pprod
```
