<div align="center">

# Windscribe Switcher

[English](README.md) | [فارسی](README.fa.md) | **简体中文**

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#路线图-roadmap)

便携式 Windows 工具，通过 `windscribe-cli` 实现 **Windscribe VPN 多账号自动切换**。

*非官方开源工具 —— 与 Windscribe 官方无任何隶属关系。*

</div>

---

## 功能特性

- **流量配额自动切换：** 当已用流量达到 **`95%`**（可在配置中修改）时，自动切换到 `accounts.txt` 中的下一个账号。
- **账号异常检测：** 检测到账号登录错误、意外退出登录或 `You are out of data` 时自动切换；同时忽略临时网络中断（如 `Internet: Unavailable`、`SSL error`、`No API connectivity`）。
- **保留防火墙与节点：** 若开启了 Windscribe 防火墙，会使用 `logout on` 保持开启状态；切换完成后自动重连至之前的节点（或配置的 `location` 与 `protocol`）。
- **高优先级 CAPTCHA 提醒：** 如果登录时弹出人工拼图验证码（CAPTCHA），程序会在 12 秒后发送高优先级 Windows 通知（全屏模式下也能弹出），并等待最多 90 秒，手动完成后自动继续重连。
- **防频繁切换冷却（Cooldown）：** 账号流量耗尽或出错后进入冷却期，避免在失效账号之间死循环。
- **双击交互式菜单：** 直接双击 `ws-switcher.exe` 打开实时仪表盘，展示 VPN 状态、流量进度条、账号切换选择器与内置 **`[4] Settings`**（直接从 `windscribe-cli` 选择协议/端口与节点，并支持立即重连）。
- **静默后台检测（每 1 分钟）：** 一条命令注册 Windows 定时任务，使用无窗口程序（`ws-switcher-bg.exe`），后台运行无黑框闪烁。
- **只读更新检查：** 每 12 小时（或手动执行 `check-update`）仅向 GitHub Releases API 发起只读查询；有新版本时通过通知提供链接由用户自行下载，绝不自动下载或替换文件。

## 环境要求

- **Windows 10 / 11（64 位）**
- 已安装 **Windscribe Desktop 2.25+**（`C:\Program Files\Windscribe\windscribe-cli.exe`）

## 快速开始

1. 前往 [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) 下载 `windscribe-switcher-windows-x64.zip` 并解压到任意目录。
2. 打开 `accounts.txt`，按优先级填入账号（格式为 `username:password` —— **请填写用户名，不要填写邮箱**）：
   ```text
   username1:password1
   username2:password2
   username3:password3
   ```
3. 双击 **`ws-switcher.exe`** 并按 **`1`** 安装每 1 分钟的静默后台任务 *(或在 PowerShell 中运行 `.\ws-switcher.exe install-task`)*。

完成！随时双击 `ws-switcher.exe` 打开交互式菜单，或在 PowerShell 中运行 `.\ws-switcher.exe status` 查看详细状态：

<p align="center">
  <img src="docs/menu-preview.svg" alt="ws-switcher.exe 交互式菜单预览" width="700">
</p>

<details>
<summary>查看完整 <code>ws-switcher.exe status</code> 命令行输出预览</summary>
<p align="center">
  <img src="docs/status-preview.svg" alt="ws-switcher.exe status 输出预览" width="760">
</p>
</details>

## 配置说明（`settings.json`）

可直接在交互式菜单（`[4] Settings`）中修改 **协议**、**节点位置** 与 **`Preserve Location`**，或手动编辑 `ws-switcher.exe` 同级目录下的 `settings.json`：

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `threshold_percent` | `95` | 流量使用达到该百分比时触发切换 |
| `protocol` | `"ikev2:500"` | 重连使用的协议及可选端口 |
| `location` | `"best"` | 切换后的目标节点位置 |
| `preserve_location` | `true` | 为 `true` 时优先重连切换前的节点；为 `false` 时始终连接 `location` |
| `interval_minutes` | `1` | 任务计划程序检测间隔（分钟） |
| `notifications` | `true` | 是否开启 Windows 系统通知 |
| `check_updates` | `true` | 每 12 小时只读检查 GitHub 新版本（设为 `false` 可完全离线） |

### `protocol` 示例
不区分大小写，可只写协议名或 `协议:端口`：

| 配置值 | 说明 |
|---|---|
| `"wireguard"` / `"wireguard:443"` | WireGuard（常用端口：`443`, `80`, `53`, `123`, `1194`, `65142`） |
| `"ikev2"` / `"ikev2:500"` | IKEv2 |
| `"udp"` / `"udp:443"` | OpenVPN UDP |
| `"tcp"` / `"tcp:443"` | OpenVPN TCP |
| `"stealth"` / `"stealth:443"` | Stealth 抗封锁协议 |
| `"wstunnel"` / `"wstunnel:443"` | WebSocket 隧道 |
| `""` | 使用 Windscribe 客户端中设置的默认协议 |

查看某协议支持的端口：
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### `location` 示例
支持 `"best"`、国家名（`"Germany"`）、两位国家代码（`"DE"`）、城市名（`"Frankfurt"`）或具体节点昵称（Nickname）：

例如德国节点列表如下：
```text
Germany - Frankfurt - Sausage Party (10 Gbps)
Germany - Frankfurt - Wurstchen (10 Gbps)
```
若希望切换后始终固定连接到 `Sausage Party`，在 `settings.json` 中填写：
```json
"location": "Sausage Party",
"preserve_location": false
```
*(带有 `(Pro)` 标记的节点仅限 Pro 会员使用。)* 查看全部节点列表：
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

## 常用命令

| 命令 | 说明 |
|---|---|
| `.\ws-switcher.exe status` | 查看 Windscribe 实时状态、账号列表、剩余流量与定时任务状态 |
| `.\ws-switcher.exe check [--dry-run]` | 执行一次检测（加 `--dry-run` 仅模拟不实际切换） |
| `.\ws-switcher.exe switch [username]` | 手动切换到下一个账号或指定用户名 |
| `.\ws-switcher.exe set-active <username>` | 若在客户端内手动切过账号，用于同步当前活跃账号记录 |
| `.\ws-switcher.exe logs [--lines 40]` | 查看 `log.txt` 最近日志 |
| `.\ws-switcher.exe install-task` | 安装或更新 Windows 定时任务 |
| `.\ws-switcher.exe uninstall-task` | 删除 Windows 定时任务 |
| `.\ws-switcher.exe check-update` | 手动检查 GitHub Releases 是否有新版本 |
| `.\ws-switcher.exe test-notify [--urgent]` | 测试普通通知或全屏高优先级通知 |

## 常见问题 (FAQ)

- **如何临时禁用某个账号？**
  在 `accounts.txt` 中该行开头加上 `#` 即可。
- **修改 `accounts.txt` 或 `settings.json` 后需要重启吗？**
  不需要，下一次检测周期会自动读取最新配置。
- **升级新版本时如何保留配置？**
  保留现有的 `accounts.txt` 和 `settings.json`，将新版本压缩包中的其他文件覆盖解压即可。

## 安全说明与注意事项

- **本地凭证保护：** `accounts.txt` 仅保存在本地，密码通过标准输入（`stdin`）传递给 `windscribe-cli login`，绝不出现在命令行参数或日志中。请妥善保管 `accounts.txt`。
- **最小网络访问：** 除本地调用 `windscribe-cli` 外，本工具唯一的外部请求是可选的每 12 小时一次 GitHub Releases 只读查询（不上传任何数据，也不自动下载文件）。将 `"check_updates"` 设为 `false` 即可完全离线运行。
- **CAPTCHA 验证码：** 短时间内频繁切换账号可能触发 Windscribe 拼图验证码。本工具**不会**绕过验证码，仅弹窗提醒由用户手动完成。
- **杀毒软件误报说明：** 未经付费代码签名的 PyInstaller `.exe` 文件偶尔可能被 Windows Defender 误报。所有 Release 均由 GitHub Actions 透明构建并附带 `SHA256SUMS.txt` 校验和；也可直接运行 Python 源码版。

## 路线图 (Roadmap)

- [x] **Windows**（10 / 11，64 位）
- [ ] **Linux** *(即将推出)*
- [ ] **macOS** *(即将推出)*

## 开发者与源码运行

如需直接运行 Python 源码（零第三方依赖）、运行单元测试或参与贡献，请查看 [DEVELOPMENT.md](DEVELOPMENT.md)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
