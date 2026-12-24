#!/usr/bin/env python3
"""Tech Notes 轻量站点底线校验脚本。

检查内容：
1. 配置与样式底线：hugo.yml 禁用 params.mermaid.themeVariables；项目 CSS 禁用静态亮色 token
2. Frontmatter 底线：所有内容页须有非空 title；普通笔记页须有 date
3. Markdown 底线：禁用旧版 Docsy 短代码；检查中文加粗 ** 边界（源码 + 渲染 HTML）
4. Mermaid 安全边界：禁止嵌套 subgraph、禁止跨子图多连线或双向/回环连线
5. 公开脱敏底线：拦截敏感/本地文件（.env、密钥、*.local.md、*.plist）、私钥头、常见 Token、私网 IPv4 与宿主机用户路径
6. 隔离生产构建 + HTML 审计：默认构建到 /tmp/tech-notes-prod（不污染 public/），检查构建警告、裸 **、站内断链与断锚

行内豁免语法（仅用于有明确理由和到期日的特例）：
<!-- check-site:ignore <rule-id> reason=<原因> expires=YYYY-MM-DD -->
或注释形式（YAML / 脚本）：
# check-site:ignore <rule-id> reason=<原因> expires=YYYY-MM-DD
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import os
import posixpath
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

IGNORE_RE = re.compile(
    r"(?:<!--|#)\s*check-site:ignore\s+([a-z0-9/_-]+)\s+reason=(.+?)\s+expires=(\d{4}-\d{2}-\d{2})(?:\s*-->)?"
)
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`+[^`]*?`+")
STATIC_LIGHT_TOKENS_RE = re.compile(r"var\(\s*(--td-(?:paper|soft|ink))\b")
DOCSY_SHORTCODE_RE = re.compile(
    r"\{\{[<%]\s*(?:alert|pageinfo|tabpane|tab|cardpane|card|blocks/)\b|\{\{%"
)
MERMAID_EDGE_RE = re.compile(
    r"^\s*([A-Za-z0-9_-]+)(?:\[[^\]]*\]|\([^)]*\)|\{[^}]*\})?\s*"
    r"(<-->|<-\.->|<==>|-->|-\.->|==>|---)\s*(?:\|[^|]*\|\s*)?([A-Za-z0-9_-]+)"
)
FALLBACK_IGNORED_DIRS = {".git", ".idea", ".scratch", ".vscode", "node_modules", "public", "resources"}
FORBIDDEN_FILENAMES = {".env", ".env.local", ".env.production", ".env.development"}
FORBIDDEN_SUFFIXES = {".pem", ".key", ".p12", ".jks", ".pfx", ".plist"}
SECRET_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "security/private-key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
        "检测到私钥内容片段",
    ),
    (
        "security/token",
        re.compile(
            r"\b(?:ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
            r"|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
        ),
        "检测到疑似明文 Token / Access Key",
    ),
]
PRIVATE_IPV4_RE = re.compile(
    r"(?<![0-9.])("
    r"10(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2}"
    r"|192\.168(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2}"
    r")(?![0-9.])"
)
HOST_PATH_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_])/(?:Users|home)/([A-Za-z0-9._-]+)/|"
    r"(?<![A-Za-z0-9_])[A-Za-z]:\\Users\\([A-Za-z0-9._-]+)\\)"
)
PLACEHOLDER_USERS = {"user", "username", "your-name", "yourname", "example", "alice", "bob"}


@dataclass
class Issue:
    rule: str
    location: str
    message: str
    fix: str


def is_punctuation(ch: str) -> bool:
    return bool(ch) and unicodedata.category(ch).startswith("P")


def is_word_char(ch: str) -> bool:
    if not ch or ch.isspace() or is_punctuation(ch):
        return False
    return unicodedata.category(ch)[0] in ("L", "N")


def strip_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


def parse_line_ignore(line: str, today: dt.date, location: str) -> tuple[set[str], list[Issue]]:
    ignored: set[str] = set()
    issues: list[Issue] = []
    for m in IGNORE_RE.finditer(line):
        rule_id, expires_str = m.group(1), m.group(3)
        try:
            exp = dt.date.fromisoformat(expires_str)
        except ValueError:
            issues.append(
                Issue(
                    rule="meta/ignore-syntax",
                    location=location,
                    message=f"豁免到期日格式无效：{expires_str}",
                    fix="将 expires 改为合法的 YYYY-MM-DD 日期，或删除豁免并修复原问题。",
                )
            )
            continue
        if exp < today:
            issues.append(
                Issue(
                    rule="meta/ignore-expired",
                    location=location,
                    message=f"规则 {rule_id} 的行内豁免已于 {expires_str} 过期",
                    fix="修复该行问题并移除 check-site:ignore 注释，或经人工确认后更新到期日。",
                )
            )
        else:
            ignored.add(rule_id)
    return ignored, issues


def read_base_path(root: Path) -> str:
    hugo_yml = root / "hugo.yml"
    if not hugo_yml.exists():
        return ""
    for line in hugo_yml.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*baseURL:\s*['\"]?([^'\"#\s]+)", line)
        if m:
            parsed = urlparse(m.group(1))
            path = parsed.path.rstrip("/")
            return path
    return ""


def check_hugo_config(root: Path, today: dt.date) -> list[Issue]:
    issues: list[Issue] = []
    hugo_yml = root / "hugo.yml"
    if not hugo_yml.exists():
        return issues
    for idx, line in enumerate(hugo_yml.read_text(encoding="utf-8").splitlines(), start=1):
        loc = f"hugo.yml:{idx}"
        ignored, ignore_issues = parse_line_ignore(line, today, loc)
        issues.extend(ignore_issues)
        if "config/mermaid-theme-variables" in ignored:
            continue
        stripped = line.split("#", 1)[0]
        if re.search(r"\bthemevariables\b", stripped, flags=re.I):
            issues.append(
                Issue(
                    rule="config/mermaid-theme-variables",
                    location=loc,
                    message="hugo.yml 中配置了 themeVariables，Hugo 会将 YAML 键名转为全小写导致 Mermaid 主题配置失效",
                    fix="删除 hugo.yml 中的 themeVariables 配置。",
                )
            )
    return issues


def check_project_css(root: Path, today: dt.date) -> list[Issue]:
    issues: list[Issue] = []
    css_files = sorted(root.glob("assets/css/project/*.css"))
    project_css = root / "assets/css/project.css"
    if project_css.exists():
        css_files.insert(0, project_css)

    for css_path in css_files:
        rel = css_path.relative_to(root).as_posix()
        text = css_path.read_text(encoding="utf-8")
        stripped_text = re.sub(
            r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S
        )
        raw_lines = text.splitlines()
        for lineno, line in enumerate(stripped_text.splitlines(), start=1):
            loc = f"{rel}:{lineno}"
            raw_line = raw_lines[lineno - 1] if lineno <= len(raw_lines) else ""
            ignored, ignore_issues = parse_line_ignore(raw_line, today, loc)
            issues.extend(ignore_issues)
            if "css/dark-mode-tokens" in ignored:
                continue
            for m in STATIC_LIGHT_TOKENS_RE.finditer(line):
                issues.append(
                    Issue(
                        rule="css/dark-mode-tokens",
                        location=loc,
                        message=f"使用了不随暗色模式切换的静态亮色变量 {m.group(1)}：{raw_line.strip()}",
                        fix="改用跟随 OINK / Bootstrap 暗色模式切换的语义变量（--bs-body-bg、--bs-tertiary-bg、--bs-body-color、--bs-border-color）。",
                    )
                )
    return issues


def check_frontmatter(rel_path: str, text: str) -> list[Issue]:
    issues: list[Issue] = []
    if rel_path == "content/_index.md":
        return issues

    m = FRONTMATTER_RE.match(text)
    if not m:
        issues.append(
            Issue(
                rule="frontmatter/missing",
                location=f"{rel_path}:1",
                message="缺少 YAML frontmatter",
                fix="在文件顶部补充 --- 包裹的 title、date 等 frontmatter 字段。",
            )
        )
        return issues

    fm = m.group(1)
    if not re.search(r"^title:\s*\S", fm, flags=re.M):
        issues.append(
            Issue(
                rule="frontmatter/title",
                location=f"{rel_path}:1",
                message="frontmatter 缺少非空 title 字段",
                fix="在 frontmatter 中补充非空的 title 字段。",
            )
        )

    if Path(rel_path).name != "_index.md" and not re.search(r"^date:\s*\S", fm, flags=re.M):
        issues.append(
            Issue(
                rule="frontmatter/date",
                location=f"{rel_path}:1",
                message="笔记页 frontmatter 缺少 date 字段",
                fix="在 frontmatter 中补充 date 字段（例如 2026-12-24T16:00:00+08:00）。",
            )
        )
    return issues


def check_markdown_lines(rel_path: str, text: str, today: dt.date) -> list[Issue]:
    issues: list[Issue] = []
    lines = text.splitlines()
    start_idx = 0
    fm = FRONTMATTER_RE.match(text)
    if fm:
        start_idx = fm.group(0).count("\n")

    in_fence = False
    fence_char = ""
    fence_len = 0

    for idx in range(start_idx, len(lines)):
        raw_line = lines[idx]
        lineno = idx + 1
        fm_fence = FENCE_RE.match(raw_line)
        if fm_fence:
            marker = fm_fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue

        loc = f"{rel_path}:{lineno}"
        ignored, ignore_issues = parse_line_ignore(raw_line, today, loc)
        issues.extend(ignore_issues)
        sanitized = strip_inline_code(raw_line)

        if "markdown/no-docsy-shortcodes" not in ignored and DOCSY_SHORTCODE_RE.search(sanitized):
            issues.append(
                Issue(
                    rule="markdown/no-docsy-shortcodes",
                    location=loc,
                    message=f"检测到旧版 Docsy 短代码：{raw_line.strip()}",
                    fix="改用 OINK 原生 Markdown 语法（> [!NOTE] / > [!TIP] / > [!WARNING]）。",
                )
            )

        if "markdown/cjk-bold-boundary" not in ignored:
            for m in re.finditer(r"(?<!\*)\*\*(?!\*)(.+?)(?<!\*)\*\*(?!\*)", sanitized):
                inner = m.group(1)
                if not inner:
                    continue
                open_start, close_end = m.start(), m.end()
                prev_ch = sanitized[open_start - 1] if open_start > 0 else ""
                first_inner, last_inner = inner[0], inner[-1]
                next_ch = sanitized[close_end] if close_end < len(sanitized) else ""
                snippet = raw_line[max(0, open_start - 8) : min(len(raw_line), close_end + 12)]

                if is_word_char(prev_ch) and is_punctuation(first_inner):
                    issues.append(
                        Issue(
                            rule="markdown/cjk-bold-boundary",
                            location=loc,
                            message=f"开头 ** 左侧紧贴「{prev_ch}」且右侧是标点「{first_inner}」，会触发 Goldmark 加粗失效：{snippet}",
                            fix="把开引号或括号移到 ** 外侧（例如 是「**...**」）。",
                        )
                    )
                if is_punctuation(last_inner) and is_word_char(next_ch):
                    issues.append(
                        Issue(
                            rule="markdown/cjk-bold-boundary",
                            location=loc,
                            message=f"闭合 ** 左侧是标点「{last_inner}」且右侧紧贴「{next_ch}」，会触发 Goldmark 加粗失效或错位：{snippet}",
                            fix="把括注或尾标点移到 ** 外侧（例如 **术语**（说明））。",
                        )
                    )
    return issues


def check_mermaid_diagrams(root: Path, md_files: list[Path], today: dt.date) -> list[Issue]:
    issues: list[Issue] = []
    block_re = re.compile(r"```mermaid\r?\n(.*?)```", re.S)
    for md_path in md_files:
        rel_path = md_path.relative_to(root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        for idx, m in enumerate(block_re.finditer(text), start=1):
            lineno = text.count("\n", 0, m.start()) + 1
            prev_line = text[: m.start()].splitlines()[-1] if m.start() > 0 else ""
            loc = f"{rel_path}:{lineno}"
            ignored, ignore_issues = parse_line_ignore(prev_line, today, loc)
            issues.extend(ignore_issues)

            sg_stack: list[str] = []
            node_sg: dict[str, str] = {}
            edges: list[tuple[str, str, str]] = []
            max_depth = 0
            for raw in m.group(1).splitlines():
                s = raw.strip()
                if not s or s.startswith("%%"):
                    continue
                sm = re.match(r"^subgraph\s+([A-Za-z0-9_-]+)", s)
                if sm:
                    sg_id = sm.group(1)
                    sg_stack.append(sg_id)
                    max_depth = max(max_depth, len(sg_stack))
                    node_sg[sg_id] = sg_id
                    continue
                if s == "end" and sg_stack:
                    sg_stack.pop()
                    continue
                em = MERMAID_EDGE_RE.match(s)
                if em:
                    u, op, v = em.group(1), em.group(2), em.group(3)
                    if sg_stack:
                        node_sg.setdefault(u, sg_stack[-1])
                        node_sg.setdefault(v, sg_stack[-1])
                    edges.append((u, op, v))
                    continue
                nm = re.match(r"^([A-Za-z0-9_-]+)\s*[\[\(\{]", s)
                if nm and sg_stack:
                    node_sg.setdefault(nm.group(1), sg_stack[-1])

            if max_depth > 1 and "mermaid/no-nested-subgraph" not in ignored:
                issues.append(
                    Issue(
                        rule="mermaid/no-nested-subgraph",
                        location=loc,
                        message=f"Mermaid 第 {idx} 张图存在嵌套 subgraph（深度 {max_depth}），超出安全规范上限（最多 1 层）",
                        fix="拆平为单层 subgraph，或拆分多张图表达。",
                    )
                )

            if "mermaid/cross-subgraph-edges" not in ignored:
                pair_edges: dict[tuple[str, str], list[tuple[str, str, str]]] = {}
                for u, op, v in edges:
                    su, sv = node_sg.get(u), node_sg.get(v)
                    if su and sv and su != sv:
                        key = (min(su, sv), max(su, sv))
                        pair_edges.setdefault(key, []).append((su, op, sv))
                for (a, b), plist in pair_edges.items():
                    has_bidir = any(op.startswith("<") for _, op, _ in plist)
                    dirs = {(su, sv) for su, _, sv in plist}
                    if len(plist) > 1 or has_bidir or len(dirs) > 1:
                        issues.append(
                            Issue(
                                rule="mermaid/cross-subgraph-edges",
                                location=loc,
                                message=f"Mermaid 第 {idx} 张图在子图 {a} 与 {b} 之间存在 {len(plist)} 条跨子图连线（或双向/回环连线）",
                                fix="两个 subgraph 之间最多保留 1 条单向主线，避免跨子图网状连线。",
                            )
                        )
    return issues


def iter_candidate_repo_files(root: Path) -> list[Path]:
    """返回所有可能进入公开仓库的文件（已追踪 + 未忽略的新文件）。"""
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            capture_output=True,
        )
        if proc.returncode == 0:
            files: list[Path] = []
            for entry in proc.stdout.split(b"\x00"):
                if not entry:
                    continue
                path = root / entry.decode("utf-8", errors="surrogateescape")
                if path.is_file():
                    files.append(path)
            return sorted(files)

    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in FALLBACK_IGNORED_DIRS)
        for filename in sorted(filenames):
            if filename == "AGENTS.local.md":
                continue
            files.append(Path(dirpath) / filename)
    return files


def check_public_hygiene(root: Path, today: dt.date) -> list[Issue]:
    issues: list[Issue] = []
    self_script = Path(__file__).resolve()

    for path in iter_candidate_repo_files(root):
        rel = path.relative_to(root).as_posix()
        name = path.name

        if (
            name in FORBIDDEN_FILENAMES
            or (name.startswith(".env.") and name != ".env.example")
            or name.endswith(".local.md")
            or path.suffix.lower() in FORBIDDEN_SUFFIXES
        ):
            issues.append(
                Issue(
                    rule="security/forbidden-file",
                    location=rel,
                    message=f"禁止将本机覆盖配置、环境实值或密钥/服务文件纳入公开仓库：{name}",
                    fix="移除该文件或将其加入 .gitignore（模板文件请使用脱敏的 *.example.* 命名）。",
                )
            )
            continue

        if path.resolve() == self_script or rel == "scripts/check_site.py":
            continue

        raw = path.read_bytes()
        if b"\x00" in raw[:4096]:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            loc = f"{rel}:{lineno}"
            ignored, ignore_issues = parse_line_ignore(line, today, loc)
            issues.extend(ignore_issues)

            for rule_id, pattern, desc in SECRET_PATTERNS:
                if rule_id not in ignored and pattern.search(line):
                    issues.append(
                        Issue(
                            rule=rule_id,
                            location=loc,
                            message=desc,
                            fix="删除真实密钥或凭据，改用环境变量或明显占位符。",
                        )
                    )

            if "security/private-ip" not in ignored:
                ip_match = PRIVATE_IPV4_RE.search(line)
                if ip_match:
                    issues.append(
                        Issue(
                            rule="security/private-ip",
                            location=loc,
                            message=f"检测到疑似内网 IPv4 地址：{ip_match.group(1)}",
                            fix="替换为 127.0.0.1 或 RFC 5737 示例网段（如 192.0.2.10），或添加 check-site:ignore 豁免并说明理由。",
                        )
                    )

            if "security/host-path" not in ignored:
                for hp in HOST_PATH_RE.finditer(line):
                    username = (hp.group(1) or hp.group(2) or "").lower()
                    if username and username not in PLACEHOLDER_USERS:
                        issues.append(
                            Issue(
                                rule="security/host-path",
                                location=loc,
                                message=f"检测到疑似宿主机绝对用户路径：{hp.group(0)}",
                                fix="改用相对路径、~ 或 <HOME> 占位符；若确需保留示例请添加 check-site:ignore 豁免。",
                            )
                        )
                        break
    return issues


def run_hugo_build(root: Path, dest: Path) -> list[Issue]:
    env = os.environ.copy()
    env["GOWORK"] = "off"
    env["HUGO_MODULE_WORKSPACE"] = "off"
    env.pop("HUGO_MODULE_REPLACEMENTS", None)

    cmd = [
        "hugo",
        "--cleanDestinationDir",
        "--gc",
        "--minify",
        "--environment",
        "production",
        "--printPathWarnings",
        "-d",
        str(dest),
    ]
    proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    issues: list[Issue] = []
    if proc.returncode != 0:
        issues.append(
            Issue(
                rule="build/hugo-prod",
                location="hugo",
                message=f"Hugo 生产构建失败（退出码 {proc.returncode}）：\n{combined.strip()}",
                fix="根据上述 Hugo 报错修复配置、模板或内容后重新运行 python3 scripts/check_site.py。",
            )
        )
        return issues

    warn_lines = [ln.strip() for ln in combined.splitlines() if "WARN" in ln]
    if warn_lines:
        issues.append(
            Issue(
                rule="build/hugo-warnings",
                location="hugo",
                message="Hugo 构建出现路径或渲染警告：\n" + "\n".join(warn_lines),
                fix="消除重复路径或无效配置警告后重试。",
            )
        )
    return issues


def normalize_internal_route(path_part: str, base_path: str) -> str | None:
    if base_path:
        if path_part == base_path:
            return "/"
        if path_part.startswith(base_path + "/"):
            sub = path_part[len(base_path) :]
            return sub if sub.endswith("/") else sub + "/"
        return None
    return path_part if path_part.endswith("/") else path_part + "/"


def check_rendered_html(dest: Path, base_path: str) -> list[Issue]:
    issues: list[Issue] = []
    html_files = sorted(glob.glob(str(dest / "**" / "*.html"), recursive=True))
    page_ids: dict[str, set[str]] = {}
    cleaned_pages: list[tuple[str, str, str]] = []
    id_re = re.compile(r'\bid=(?:"([^"]+)"|\'([^\']+)\'|([^\s>]+))')

    for path_str in html_files:
        rel = Path(path_str).relative_to(dest).as_posix()
        if rel.startswith("_print/") or rel.startswith("tags/"):
            continue
        html = Path(path_str).read_text(encoding="utf-8", errors="replace")
        route = "/" if rel == "index.html" else "/" + rel.removesuffix("index.html")
        ids = {g for tup in id_re.findall(html) for g in tup if g}
        page_ids[route] = ids
        clean = re.sub(r"<(script|style|pre|code)\b[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
        cleaned_pages.append((rel, route, clean))

    href_re = re.compile(r'\bhref=(?:"([^"]+)"|\'([^\']+)\'|([^\s>]+))')
    src_re = re.compile(r'\bsrc=(?:"([^"]+)"|\'([^\']+)\'|([^\s>]+))')

    for rel, current_route, clean in cleaned_pages:
        for m in re.finditer(r".{0,25}\*\*.{0,25}", clean):
            issues.append(
                Issue(
                    rule="html/broken-bold",
                    location=rel,
                    message=f"渲染后的 HTML 正文残留裸 **：{m.group(0)}",
                    fix="定位对应 Markdown 源文件，调整 ** 开合边界避免夹在标点与正文之间。",
                )
            )
        for m in re.finditer(r"<strong>(?:(?!</strong>).)*?<strong>.{0,45}", clean, flags=re.S):
            issues.append(
                Issue(
                    rule="html/nested-strong",
                    location=rel,
                    message=f"渲染后的 HTML 出现嵌套 <strong>（加粗错位配对）：{m.group(0)}",
                    fix="定位对应 Markdown 源文件，修正该段中以标点结尾紧接正文的 ** 闭合位置。",
                )
            )

        for m in href_re.finditer(clean):
            raw_href = next(g for g in m.groups() if g)
            if not raw_href or raw_href.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
                continue
            if raw_href.startswith("#"):
                anchor = unquote(raw_href[1:])
                if anchor and anchor not in page_ids[current_route]:
                    issues.append(
                        Issue(
                            rule="html/broken-internal-anchor",
                            location=rel,
                            message=f"页内锚点链接 {raw_href} 找不到对应 id=\"{anchor}\"",
                            fix=f"确认目标标题存在或补充显式锚点 {{#{anchor}}}。",
                        )
                    )
                continue

            path_part, _, raw_anchor = raw_href.partition("#")
            path_part = path_part.split("?", 1)[0]
            if not path_part:
                continue

            if path_part.startswith("/"):
                resolved_path = path_part
            else:
                resolved_path = posixpath.normpath(
                    posixpath.join(base_path + current_route, path_part)
                )
                if path_part.endswith("/") and not resolved_path.endswith("/"):
                    resolved_path += "/"

            if base_path and not (resolved_path == base_path or resolved_path.startswith(base_path + "/")):
                continue

            sub_path = resolved_path[len(base_path) :] if base_path else resolved_path
            sub_path = unquote(sub_path)
            if not sub_path.startswith("/"):
                sub_path = "/" + sub_path

            # 非目录文件（如 .md / .xml / .css / .svg / .txt）检查产物文件是否存在
            file_candidate = dest / sub_path.lstrip("/")
            if file_candidate.is_file():
                continue

            norm_route = sub_path if sub_path.endswith("/") else sub_path + "/"
            if norm_route not in page_ids and not (dest / norm_route.lstrip("/") / "index.html").is_file():
                issues.append(
                    Issue(
                        rule="html/broken-internal-link",
                        location=rel,
                        message=f"站内链接指向不存在的页面或文件：{raw_href}",
                        fix="核对目标路径是否正确，或补充 aliases。",
                    )
                )
                continue

            if raw_anchor:
                anchor = unquote(raw_anchor)
                target_ids = page_ids.get(norm_route)
                if target_ids is not None and anchor and anchor not in target_ids:
                    issues.append(
                        Issue(
                            rule="html/broken-internal-anchor",
                            location=rel,
                            message=f"站内锚点链接 {raw_href} 在目标页 {norm_route} 上找不到 id=\"{anchor}\"",
                            fix=f"在目标页标题补充显式锚点 {{#{anchor}}}，或修正链接锚点。",
                        )
                    )

        for m in src_re.finditer(clean):
            raw_src = next(g for g in m.groups() if g)
            if not raw_src or raw_src.startswith(("http://", "https://", "data:")):
                continue
            src_path = raw_src.split("?", 1)[0].split("#", 1)[0]
            if src_path.startswith("/"):
                resolved_src = src_path
            else:
                resolved_src = posixpath.normpath(
                    posixpath.join(base_path + current_route, src_path)
                )
            if base_path and not resolved_src.startswith(base_path + "/"):
                continue
            sub_src = unquote(resolved_src[len(base_path) :] if base_path else resolved_src)
            if not (dest / sub_src.lstrip("/")).is_file():
                issues.append(
                    Issue(
                        rule="html/broken-asset",
                        location=rel,
                        message=f"页面引用的静态资源不存在：{raw_src}",
                        fix="确认图片/资源已放在同目录 Page Bundle 或 static/ 下且路径正确。",
                    )
                )
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tech Notes 轻量站点底线校验工具")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="仓库根目录（默认脚本所属仓库根目录）",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=Path("/tmp/tech-notes-prod"),
        help="隔离的 Hugo 生产构建输出目录（默认 /tmp/tech-notes-prod，不触碰 public/）",
    )
    parser.add_argument(
        "--static-only",
        action="store_true",
        help="仅执行配置、脱敏与 Markdown 静态检查，跳过 Hugo 构建与 HTML 审计",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    today = dt.date.today()
    issues: list[Issue] = []

    issues.extend(check_hugo_config(root, today))
    issues.extend(check_project_css(root, today))
    issues.extend(check_public_hygiene(root, today))

    md_files = sorted(root.glob("content/**/*.md"))
    for md_path in md_files:
        rel_path = md_path.relative_to(root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        issues.extend(check_frontmatter(rel_path, text))
        issues.extend(check_markdown_lines(rel_path, text, today))

    issues.extend(check_mermaid_diagrams(root, md_files, today))

    if not args.static_only:
        build_issues = run_hugo_build(root, args.dest)
        issues.extend(build_issues)
        if not build_issues:
            base_path = read_base_path(root)
            issues.extend(check_rendered_html(args.dest, base_path))

    if issues:
        print(f"FAIL: 发现 {len(issues)} 项问题：\n", file=sys.stderr)
        for item in issues:
            print(f"[{item.rule}] {item.location}", file=sys.stderr)
            print(f"  问题: {item.message}", file=sys.stderr)
            print(f"  修复: {item.fix}\n", file=sys.stderr)
        return 1

    mode = "静态检查" if args.static_only else f"全量检查（含隔离构建到 {args.dest} 与 HTML 审计）"
    print(f"PASS: Tech Notes {mode}通过（共扫描 {len(md_files)} 个 Markdown 文件，0 项问题）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
