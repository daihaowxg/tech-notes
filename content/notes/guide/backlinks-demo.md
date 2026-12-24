---
title: 静态反向链接演示
date: 2026-12-24T15:10:00+08:00
description: 演示 OINK 构建期静态反向链接（ui.backlinks）效果。
tags: [guide, backlinks]
draft: false
---

## 什么是静态反向链接 {#overview}

在 `hugo.yml` 中开启 `params.ui.backlinks: true` 后，OINK 会在静态构建期扫描全站的普通 Markdown 链接。

只要其他笔记里链接了本页（例如 [写作与渲染示例](../writing-showcase/#internal-links)），本页右侧栏目录下方就会自动出现「链接至此」的反向引用列表，无需额外插件或运行时脚本。
