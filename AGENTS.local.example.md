# AGENTS.local.md（本机环境配置模板）

将本文件复制为同目录的 `AGENTS.local.md`（已在 `.gitignore` 中忽略，不会提交到公开仓库），按当前机器填写本地预览服务与路径信息。

## 本地预览服务

- **预览地址**：`http://localhost:1313/tech-notes/`
- **启动方式**：<!-- 例如：macOS LaunchAgent / Linux systemd --user / 手动终端运行 -->
- **服务标识 / 配置路径**：<!-- 例如：~/Library/LaunchAgents/io.github.<user>.tech-notes.plist -->
- **日志路径**：<!-- 例如：/tmp/tech-notes-hugo.log -->
- **重启命令**：
  ```bash
  # 示例（macOS LaunchAgent）：
  # launchctl kickstart -k gui/$(id -u)/io.github.<user>.tech-notes
  #
  # 示例（Linux systemd --user）：
  # systemctl --user restart tech-notes-preview.service
  #
  # 示例（手动启动）：
  # hugo serve --renderToMemory -D --disableFastRender --port 1313
  ```

## macOS LaunchAgent 参考（可选）

若在 macOS 上希望开机常驻本地预览，可将以下 plist 保存到 `~/Library/LaunchAgents/io.github.<user>.tech-notes.plist`（将 `<HOME>` 与 `<HUGO_BIN_DIR>` 替换为本机实际路径，并确认 `PATH` 包含 `go` 所在目录以支持 Hugo Modules），再执行 `launchctl bootstrap gui/$(id -u) <plist路径>`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>io.github.&lt;user&gt;.tech-notes</string>
    <key>ProgramArguments</key>
    <array>
        <string>&lt;HUGO_BIN_DIR&gt;/hugo</string>
        <string>serve</string>
        <string>--renderToMemory</string>
        <string>-D</string>
        <string>--disableFastRender</string>
        <string>--port</string>
        <string>1313</string>
        <string>--bind</string>
        <string>127.0.0.1</string>
    </array>
    <key>WorkingDirectory</key>
    <string>&lt;HOME&gt;/path/to/tech-notes</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>&lt;HUGO_BIN_DIR&gt;:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
        <key>HOME</key>
        <string>&lt;HOME&gt;</string>
    </dict>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>ThrottleInterval</key>
    <integer>5</integer>
    <key>StandardOutPath</key>
    <string>/tmp/tech-notes-hugo.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/tech-notes-hugo.log</string>
</dict>
</plist>
```
