# 中文网页助手 · Codex Local HTML

Windows 版 Codex 在调用默认浏览器时，有时无法打开含中文的本地 HTML 地址。这个插件将百分号编码的文件地址转换为 Windows 路径，再交给默认浏览器打开。无需重命名原文件。

## 安装

需要 Windows、Python 3.12 或更高版本、Git 和支持插件命令的 Codex CLI。Python 脚本只使用标准库。请先确保 Git 有权读取此私有仓库。

```powershell
git clone https://github.com/Enosensu/codex-local-html.git
Set-Location codex-local-html
codex plugin marketplace add (Get-Location).Path
codex plugin add local-html@local-browser-tools
```

保留本地仓库目录。若当前对话未加载技能，请新开对话或重启客户端。如果已从其他路径安装同名插件，请先确认本地市场来源，避免重复注册。

## 使用

在 Codex 对话中输入以下任一指令。

| 指令 | 用途 |
| --- | --- |
| `$local-html 打开「本地 HTML 的完整路径」` | 将引号中的内容替换为实际路径或 file URL |
| `$local-html 重试最近一次失败` | 从近期日志中查找一次符合条件的失败并重新打开 |
| `$local-html 启动自动补开` | 开始监听本次客户端运行期间新增的打开失败记录 |
| `$local-html 检查运行状态` | 查询辅助进程是否运行 |
| `$local-html 停止自动补开` | 结束监听 |

也可在仓库根目录直接运行 `python plugins/local-html/skills/local-html/scripts/bridge.py status`，将末尾参数换成 `start`、`stop`、`retry` 或 `open "完整路径"`。

## 范围和限制

- 仅处理用户目录下 `.codex/visualizations` 和 `Documents/Codex` 中的本地 HTML 或 HTM 文件。拒绝网络路径、目录跳转、符号链接和联接点。文件 URL 暂不支持查询参数和片段。
- 自动补开依赖 Windows 商店版客户端的日志路径和格式。它检测到按钮失败记录后再调用系统浏览器，无法直接改写按钮行为。客户端更新、日志轮换或安装路径变化可能影响识别。
- 辅助进程在本地读取日志，不上传日志，不设置开机启动。客户端退出后需重新启动监听。仅对可信页面启用自动补开，浏览器加载的页面本身可能联网。
- 卸载前先停止自动补开，然后运行 `codex plugin remove local-html@local-browser-tools`。

## 开发与许可

本项目由 Enosensu 维护，使用 OpenAI Codex 辅助开发。AI 参与了故障排查、代码编写、测试和文档整理。

采用 [MIT 许可证](LICENSE)。
