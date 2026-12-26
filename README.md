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

## 随 Codex 启动和退出（v1.3.0）

安装后在 Codex 中输入 `$local-html 启用随 Codex 启动和退出`。也可在仓库根目录执行以下命令。任务会引用执行命令时所用的插件目录和 Python 路径，移动这些文件或更换插件版本后需重新启用。

```powershell
$bridge = 'plugins/local-html/skills/local-html/scripts/bridge.py'
python -I $bridge auto-on
python -I $bridge auto-status
python -I $bridge status
# 取消自动启动并删除该计划任务
# python -I $bridge auto-off
```

- 仅适用于使用对应应用标识的 Windows 商店版桌面客户端，需要 Windows 任务计划程序、Windows PowerShell 和 pythonw.exe。启用时将原监听切换到当前用户的普通权限任务。电脑登录时不会自动启动辅助进程。
- 任务依据 AppModel-Runtime/Admin 事件 201 中的应用标识 OpenAI.Codex_2p2nqsd0c76g0!App 触发，不绑定客户端版本号。启动后最多等待 90 秒以识别主进程和日志。重复触发时已有实例继续运行。
- 主进程结束后辅助进程退出。仅关闭窗口时，若主进程仍在托盘中运行，监听也会继续。若今后应用标识、安装结构或日志格式改变，可能需要更新插件。
- `auto-status` 查询任务注册和状态（4 表示运行中），`status` 查询辅助进程。`stop` 仅停止本次监听。卸载前请先运行 `auto-off`，确认任务已删除。

## 手动使用

在 Codex 对话中输入以下任一指令。

| 指令 | 用途 |
| --- | --- |
| `$local-html 打开「本地 HTML 的完整路径」` | 将引号中的内容替换为实际路径或 file URL |
| `$local-html 重试最近一次失败` | 从近期日志中查找一次符合条件的失败并重新打开 |
| `$local-html 启动自动补开` | 开始监听本次客户端运行期间新增的打开失败记录 |
| `$local-html 检查运行状态` | 查询辅助进程和当前可识别的客户端日志 |
| `$local-html 停止自动补开` | 结束监听 |

如果希望退出客户端后继续等待，先关闭自动启动，再输入 `$local-html 跟随 Codex 重启自动补开`。该模式在当前 Windows 登录期间运行。退出客户端后，辅助进程会等待客户端重新启动。注销或重启电脑后需要再次启用。切换模式前请先停止原进程。

也可在仓库根目录直接运行 `python plugins/local-html/skills/local-html/scripts/bridge.py status`，将末尾参数换成 `start`、`follow`、`stop`、`retry` 或 `open "完整路径"`。

### 添加可信目录

默认目录以外的文件需要授权。请将示例目录替换为你信任的本地项目子目录。授权包含子目录，配置保存在当前用户的 `%LOCALAPPDATA%\CodexLocalHtml\folders.json`，无需重启进程。该配置独立于插件安装目录。移除授权后该目录下的文件将不再自动打开，默认目录仍然有效。

```powershell
$bridge = 'plugins/local-html/skills/local-html/scripts/bridge.py'
python -I $bridge allow-dir "D:\Projects\Demo"
python -I $bridge folders
# 需要撤销时执行下行
# python -I $bridge remove-dir "D:\Projects\Demo"
```

## 范围和限制

- 默认处理用户目录下 `.codex/visualizations` 和 `Documents/Codex` 中的本地 HTML 或 HTM 文件。拒绝网络路径、目录跳转、符号链接和联接点。从 v1.3.0 起支持查询参数和片段，例如 `file:///D:/Demo/页面.html?at=pair#step`。校验文件后，带参数或片段的地址作为一个完整 URL 传给 Windows 的 HTML 关联浏览器，无需启动 HTTP 服务。支持识别 Chrome、Edge、Firefox、Brave、Vivaldi、Opera 和 Chromium 的常见可执行文件名，实际联调使用 Chrome。其他处理器不会自动接收带参数的地址。普通路径沿用原系统打开方式。
- 自动补开依赖 Windows 商店版客户端的日志路径和格式。它检测到按钮失败记录后再调用系统浏览器，无法直接改写按钮行为。客户端更新、日志轮换或安装路径变化可能影响识别。
- 辅助进程在本地读取日志，不上传日志，不设置开机启动。`start` 随客户端退出，`follow` 等待客户端重启。仅对可信页面启用自动补开，浏览器加载的页面本身可能联网。
- 卸载前先运行 `auto-off` 并停止自动补开，然后运行 `codex plugin remove local-html@local-browser-tools`。

## 测试

在 Windows 上运行 `python -B tests/test_bridge.py`。测试使用临时目录和模拟日志，覆盖中文地址、查询参数、片段、授权撤销、目录限制、跳过历史记录、客户端重启、启动超时、主进程退出和短时间内重复点击。测试不会真正启动浏览器。

## 开发与许可

本项目由 Enosensu 维护，使用 OpenAI Codex 辅助开发。AI 参与了故障排查、代码编写、测试和文档整理。

采用 [MIT 许可证](LICENSE)。
