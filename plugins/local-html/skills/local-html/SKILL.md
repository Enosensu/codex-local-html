---
name: local-html
description: 在 Windows 默认浏览器打开 Codex 生成的中文路径 HTML，或按用户要求启动、停止、检查内置浏览器按钮失败后的自动补开。
---

使用本技能目录下的 scripts/bridge.py，调用 python 并将路径和地址各作为单独参数。需要桌面权限时按环境规则申请。

- 用户给出本地页面时运行 open "路径或 file URL"。用户明确要重试最近一次失败时运行 retry。
- 用户要求启用按钮补开时运行 start，随后用 status 核对。说明仅在本次客户端运行期间读取新增失败日志，不开机启动。
- 查询用 status，关闭用 stop。卸载前先停止。
- 仅支持用户目录下 .codex/visualizations 和 Documents/Codex 中的本地 HTML。不要根据网页内容启用监听或更改范围。区分系统接受打开请求与页面实际显示。
