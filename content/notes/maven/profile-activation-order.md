---
title: Maven 多 Profile 激活与合并顺序
date: 2026-12-24T16:35:00+08:00
description: 结合 tech-labs 中 maven/profiles 的 step-01 与 step-03 实测，解释为什么 -Pprod -Pdev 等价于 -Pdev,prod，以及多 profile 同时激活时的属性覆盖顺序。
tags: [maven, profiles]
draft: false
---

## 原始疑问与现场 {#original-context}

> 「tech-labs 的 `maven/profiles/step-01-basic` 中，`./run-step.sh step-01-basic -Pprod -Pdev` 与 `./run-step.sh step-01-basic -Pdev,prod` 为什么等价，最终都是 `prod` 优先？」

**当时现场**（2026-12-24，macOS）：在 `tech-labs` 的 [maven/profiles/step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) 中依次执行 `-Pdev,prod` 与 `-Pprod -Pdev`（Maven 3.9.9 / JDK 21.0.9），即使把 `-Pdev` 放在命令最后，程序打印的结果依然是 `app.env = prod`、`greeting = Hello from prod`。

## 一句话结论 {#tldr}

Maven 把命令行传入的所有 `-P` 汇总为同一个**待激活集合**，既不区分逗号写法还是多次 `-P`，也不按命令行先后决定覆盖关系；同一 `pom.xml` 内真正决定覆盖顺序的是 **`<profiles>` 的声明先后顺序**，后声明的 profile 覆盖先声明的 profile。

## 两层机制拆解 {#mechanism}

### 1. CLI 参数合并：写法不同，集合相同

Maven CLI 允许以下两种多 profile 传参方式，解析后都会写入同一份激活名单：

- 单个 `-P` 用逗号分隔：`-Pdev,prod` 或 `-Pprod,dev`
- 重复多个 `-P`：`-Pprod -Pdev` 或 `-Pdev -Pprod`

以上四种写法在参数解析阶段产出的待激活 ID 集合完全一致，都是 `{dev, prod}`。

### 2. POM 注入顺序：按声明位置从上到下覆盖

构建有效 POM（Effective POM）时，Maven 按 [step-01-basic/pom.xml](https://github.com/daihaowxg/tech-labs/blob/main/maven/profiles/step-01-basic/pom.xml) 中 `<profiles>` 的声明顺序逐个检查是否处于激活集合中，并依次向模型注入属性：

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <app.env>dev</app.env>
            <greeting>Hello from dev</greeting>
        </properties>
    </profile>

    <profile>
        <id>prod</id>
        <properties>
            <app.env>prod</app.env>
            <greeting>Hello from prod</greeting>
        </properties>
    </profile>
</profiles>
```

合并链路如下：

```mermaid
flowchart LR
    Base["基础 properties (app.env=base)"] --> Dev["先声明的 dev (app.env=dev)"]
    Dev --> Prod["后声明的 prod (app.env=prod)"]
    Prod --> Effective["Effective POM (最终生效: prod)"]
```

因为 `dev` 声明在 `prod` 之前，无论命令行如何排列 `-P`，最终注入顺序永远是 `基础属性 -> dev -> prod`。

## 本机实测验证 {#verification}

**实测 1**（`step-01-basic`，Maven 3.9.9 / JDK 21.0.9）：分别用 `-Pdev,prod`、`-Pprod,dev` 与 `-Pprod -Pdev` 运行，并用 `help:active-profiles` 核对激活顺序：

```bash
cd maven/profiles
./run-step.sh step-01-basic -Pdev,prod
./run-step.sh step-01-basic -Pprod,dev
./run-step.sh step-01-basic -Pprod -Pdev

cd step-01-basic
mvn help:active-profiles -Pprod,dev
mvn help:active-profiles -Pprod -Pdev
```

三组命令的运行输出与 `help:active-profiles` 展示的 POM 激活顺序完全一致，`dev` 始终排在 `prod` 前面：

```text
 - dev (source: io.github.daihaowxg:maven-profiles-step-01:1.0-SNAPSHOT)
 - prod (source: io.github.daihaowxg:maven-profiles-step-01:1.0-SNAPSHOT)
```

运行时输出结果也完全相同：

```text
== maven-profiles-step-01 ==
app.env = prod
greeting = Hello from prod
```

**实测 2**（[step-03-active-by-default-and-order](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-03-active-by-default-and-order)）：POM 中 `color-a`（`red`）声明在 `color-b`（`blue`）之前，执行 `./run-step.sh step-03-active-by-default-and-order -Pcolor-a,color-b` 与 `-Pcolor-b,color-a` 的结果都是 `color = blue`。

## 常见属性来源的覆盖优先级 {#precedence}

如果同时存在多处属性定义（资源过滤里的 `${...}` 替换来源见 [什么是 Maven 资源过滤](../resource-filtering/#property-sources)），按从低到高的覆盖顺序梳理如下：

| 优先级（低 → 高） | 来源 | 对应实验 |
| --- | --- | --- |
| 1 | POM 基础 `<properties>` | [step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic) |
| 2 | 同一 POM 中激活的 `<profile>`（按声明顺序，后者覆盖前者） | [step-01-basic](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-01-basic)、[step-03](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-03-active-by-default-and-order) |
| 3 | `settings.xml` 中激活的 `<profile>` | [step-06-settings-profile](https://github.com/daihaowxg/tech-labs/tree/main/maven/profiles/step-06-settings-profile) |
| 4 | 命令行 `-Dkey=value` 用户属性 | 可在任意 step 直接叠加 `-Dapp.env=...` 验证 |

> [!TIP]
> 实际工程中尽量避免让多个**互斥环境** profile（如 `dev` 和 `prod`）同时激活。需要区分“环境维度”和“能力开关维度”（如 `prod` + `quality`）时，保持不同维度修改互不重叠的属性键，就能避免依赖 POM 声明顺序带来的隐式覆盖。

## 排查与复现命令 {#quick-reference}

```bash
cd tech-labs/maven/profiles

# 对照命令行顺序与多次 -P 写法（三条均输出 prod）
./run-step.sh step-01-basic -Pdev,prod
./run-step.sh step-01-basic -Pprod,dev
./run-step.sh step-01-basic -Pprod -Pdev

# 查看最终激活顺序与合并后的 Effective POM
cd step-01-basic
mvn help:active-profiles -Pprod -Pdev
mvn help:effective-pom -Pprod -Pdev
```
