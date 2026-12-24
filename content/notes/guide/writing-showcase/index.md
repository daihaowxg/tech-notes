---
title: 写作与渲染示例
date: 2026-12-24T15:00:00+08:00
description: 集中验证代码块、Callout、Mermaid 图表、KaTeX 数学公式、Page Bundle 相对路径图片与静态反向链接。
tags: [guide, oink, markdown]
draft: false
---

这篇示例笔记用于验证 `Tech Notes` 站点的核心写作与渲染能力。后续开始写正式笔记后，可以保留作为语法速查，也可以直接删除整个 `content/notes/guide/` 目录。

> [!TIP]
> 本站开启了离线全文搜索（按 `/` 唤起）、6 套外观预设与深浅色切换、原生图片点击放大，以及右侧栏的静态反向链接（Backlinks）。

## 1. 代码块与语法高亮 {#code-blocks}

代码块默认自带一键复制按钮，并随深浅色主题自动切换配色：

```java
public final class RetryBackoff {
    public static long delayMillis(int attempt, long baseMillis) {
        return baseMillis * (1L << Math.min(attempt, 10));
    }
}
```

完整可运行实验见配套代码仓：[guide/writing-showcase](https://github.com/daihaowxg/tech-labs/tree/main/guide/writing-showcase)（源码 [RetryBackoff.java](https://github.com/daihaowxg/tech-labs/blob/main/guide/writing-showcase/RetryBackoff.java)）。

## 2. Mermaid 流程图 {#mermaid-diagram}

单向流程、时序与状态图可直接使用 `mermaid` 代码块：

```mermaid
flowchart LR
    Write["本地写作 (Markdown)"] --> Check["python3 scripts/check_site.py"]
    Check --> Push["git push origin main"]
    Push --> Actions["GitHub Actions 构建"]
    Actions --> Pages["GitHub Pages 在线发布"]
```

## 3. KaTeX 数学公式 {#math-formulas}

支持行内公式，例如二分查找的时间复杂度为 $O(\log n)$，指数退避上限为 $\min(b \cdot 2^k, T_{\max})$。

也支持块级公式（服务端构建期由 Hugo + KaTeX 渲染，未含公式的页面零额外资源开销）：

$$
T(n) = a \, T\!\left(\frac{n}{b}\right) + f(n)
$$

## 4. Page Bundle 图片与点击放大 {#bundle-image}

有图的笔记放在 `<slug>/index.md` 目录下，图片同目录存放并用相对路径引用；点击下方示意图可触发 OINK 原生图片放大预览：

![Tech Notes 写作与发布链路示意图](architecture-flow.svg)

## 5. 站内互链与静态反向链接 {#internal-links}

普通 Markdown 链接在构建期会自动为目标页生成右侧栏「反向链接」列表。点击访问 [反向链接演示页](../backlinks-demo/#overview) 即可在右侧栏看到来自本页的引用记录。
