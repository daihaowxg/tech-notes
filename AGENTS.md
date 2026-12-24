# AGENTS.md

基于 Hugo + [OINK](https://oink.pgsty.com/zh/docs/) 的个人公开技术笔记仓库（GitHub Pages 自动部署）。

## 目录与写作约定

- **目录即分类**：所有笔记统一放在 `content/notes/<topic>/` 下，新增或重命名主题目录无需修改 `hugo.yml`；首页的主题卡片与最近更新列表由模板自动生成。
- **主题目录首页**：新建主题目录时放一个 `_index.md`（只需 `title`、`description`，可选 `weight` 控制排序）。
- **单文件 vs Page Bundle**：
  - 无图笔记直接写单文件：`content/notes/<topic>/<slug>.md`。
  - 有图或附件的笔记优先用 Page Bundle：`content/notes/<topic>/<slug>/index.md` + 同目录放图片，用相对路径引用（`![](diagram.png)`），确保 GitHub 网页与 `/tech-notes/` 子路径均正常加载。
- **Frontmatter 最小字段**：
  - 必填：`title`、`date`（推荐 ISO 8601，如 `2026-12-24T16:00:00+08:00`）。
  - 可选：`description`、`tags`、`draft`、`weight`、`aliases`。
  - 不强制章节编号与 `weight`；未写完的草稿可标 `draft: true`（生产构建自动隐藏，本地 `hugo serve -D` 可见）。
- **标签约定**：每篇笔记保留一个与主题目录同名的主题标签（如 `maven`、`java`），再补 1–2 个稳定的技术标签；避免为一次性表述新建标签。
- **公开脱敏底线**：本仓库为 Public，禁止写入公司内部域名/IP、内部系统代码片段、账密、Cookie、Token 或未脱敏的业务数据。
- **Markdown 与组件规范**：
  - 使用 OINK 原生 Markdown 语法（Callout 用 `> [!NOTE]` / `> [!TIP]` / `> [!WARNING]`），不使用旧版 Docsy 短代码。
  - **中文加粗边界**：避免 `**` 紧夹在汉字与中文标点之间（写 `是「**术语**」` 或 `**术语**（说明）`，不要写 `是**「术语」**` 或 `**术语（说明）**后`）。
  - **Mermaid 图表**：不嵌套 `subgraph`，任意两个 `subgraph` 之间最多保留 1 条单向主线；不要在 `hugo.yml` 配置 `params.mermaid.themeVariables`。
  - **数学公式**：支持 KaTeX 行内 `$...$` / `\(...\)` 与块级 `$$...$$` / `\[...\]`；正文出现字面美元符号且同行有多个 `$` 时，使用 `\$` 转义或放进行内代码。
  - **跨页互链**：普通相对/站内 Markdown 链接会在构建期自动生成右侧栏静态反向链接（`backlinks`）；需被跨页锚点引用时给标题加显式 ID（`## 标题 {#custom-id}`）。
  - **配套代码仓互链**：可运行代码示例统一放在配套公开仓 [tech-labs](https://github.com/daihaowxg/tech-labs)（本地同级目录 `../tech-labs`），按 `<topic>/<slug>/` 镜像笔记路径。笔记指向实验目录用 `https://github.com/daihaowxg/tech-labs/tree/main/<topic>/<slug>`，指向具体文件用 `blob/main/<topic>/<slug>/<file>`；对应实验 `README.md` 回链至 `https://daihaowxg.github.io/tech-notes/notes/<topic>/<slug>/`。

## 命令与验证

```bash
# 本地实时预览（--renderToMemory 避免污染磁盘 public/，--disableFastRender 避免侧边栏与反向链接缓存陈旧）
hugo serve --renderToMemory -D --disableFastRender --port 1313

# 站点底线校验（静态检查 + 隔离生产构建 + 站内断链/断锚审计）
python3 scripts/check_site.py
```

## 本地预览与交付流程

- **本机环境覆盖**：若仓库根目录存在未追踪的 `AGENTS.local.md`（参考模板 [AGENTS.local.example.md](./AGENTS.local.example.md)，已由 `.gitignore` 忽略），优先按其中记录的本机预览服务、端口与启停方式操作。
- **先本地预览再推送**：修改笔记（或联动修改 `../tech-labs`）后，按以下顺序交付：
  1. 执行 `python3 scripts/check_site.py`（若联动改动 `tech-labs`，同步执行对应实验验证与 `python3 ../tech-labs/scripts/check_labs.py --notes-dir .`）。
  2. 仅在本地提交（**默认不自动 `git push`**，除非用户明确要求直接推送）。
  3. 确认本地预览地址（默认 `http://localhost:1313/tech-notes/`，或以 `AGENTS.local.md` 为准）正在为本仓提供服务，并在回复中给出**本次新增/修改页面的精确本地预览 URL**（如 `http://localhost:1313/tech-notes/notes/<topic>/<slug>/`）。
  4. 待用户在本地预览确认无误后再执行 `git push`（含配套 `tech-labs` 提交）并跟踪 GitHub Pages 部署结果。

- **Git 提交**：采用 `type(scope): 中文描述`（如 `docs(backend): 补充 Spring 事务传播笔记`），专有名词、命令与路径保留原文。
