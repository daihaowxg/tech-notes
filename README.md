# Tech Notes

个人技术笔记与工程沉淀，基于 Hugo + [OINK](https://oink.pgsty.com/zh/docs/) 构建，自动部署至 [GitHub Pages](https://daihaowxg.github.io/tech-notes/)。配套可运行代码示例存放于 [tech-labs](https://github.com/daihaowxg/tech-labs)。

## 本地预览

环境要求：Git、Go、Hugo `0.170.0` 或以上版本。

```bash
hugo serve --renderToMemory
```

打开终端输出的地址（默认 <http://localhost:1313/tech-notes/>）即可实时阅读、按 `/` 全文搜索、切换 6 套外观预设与深浅色模式。如需查看 `draft: true` 的草稿笔记，追加 `-D`：

```bash
hugo serve --renderToMemory -D
```

## 新建笔记

所有笔记按技术主题放在 `content/notes/<topic>/` 下，新增主题目录无需改动 `hugo.yml`：

```bash
# 无图笔记：单文件
hugo new notes/backend/spring-transaction.md

# 有图笔记：Page Bundle（图片与 index.md 放同目录，用相对路径引用）
hugo new notes/backend/spring-transaction/index.md
```

写作约定与 AI 协作规则见 [AGENTS.md](./AGENTS.md)。

## 本地底线校验

```bash
python3 scripts/check_site.py
```

脚本会检查 frontmatter 必填 `title`、中文加粗边界、Mermaid 安全边界，并在 `/tmp/tech-notes-prod` 中做隔离生产构建与站内断链/断锚审计（不会覆盖磁盘 `public/`）。
