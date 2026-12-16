<div align="center">

# Windscribe Switcher

[English](README.md) | [فارسی](README.fa.md) | **简体中文**

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D6.svg)](#路线图-roadmap)

轻量、便携、零第三方依赖的命令行工具，通过 `windscribe-cli` 实现 **Windscribe VPN 备用账号自动切换**。

*非官方开源工具 —— 与 Windscribe 官方无任何隶属关系。*

</div>

---

## 功能特性

- **流量配额自动切换：** 当已用流量达到 **`95%`**（可在配置中修改）时，自动切换到 `accounts.txt` 中的下一个备用账号。
- **账号异常检测：** 检测到账号登录错误、意外退出登录或 `You are out of data` 时自动切换；同时会智能**忽略临时网络中断**（如 `Internet: Unavailable`、`SSL error`、`No API connectivity`），避免误切。
- **不唤醒已关闭的客户端：** 调用 `windscribe-cli` 前会先检测 `Windscribe.exe` 是否正在运行，手动关闭客户端后不会在后台反复拉起。
- **保留防火墙与节点：** 若开启了 Windscribe 防火墙，会使用 `logout on` 保持开启状态；切换完成后自动重连至之前的节点（或配置的默认 `location` 与 `protocol`）。
- **CAPTCHA 拼图提醒：** 如果登录时 Windscribe 弹出人工拼图验证码（CAPTCHA），程序会在 12 秒后发送 Windows 系统通知提醒，并等待最多 90 秒，手动完成验证后自动继续重连。
- **防频繁切换冷却（Cooldown）：** 账号流量耗尽或出错后会进入冷却期，避免在多个失效账号之间死循环。
- **静默后台检测（每 1 分钟）：** 一条命令注册 Windows 任务计划程序（使用无窗口的 `ws-switcher-bg.exe` 或 `pythonw.exe`），后台运行无黑框闪烁。
- **只读更新检查：** 每 12 小时（或手动执行 `check-update`）仅向 GitHub Releases API 发起只读查询；有新版本时通过通知提供官网链接由用户自行下载，绝不自动下载或替换程序。

## 环境要求

- **Windows 10 / 11** *(Linux 与 macOS 支持即将推出，见 [路线图](#路线图-roadmap))*
- 已安装 **Windscribe Desktop 2.25+**（`C:\Program Files\Windscribe\windscribe-cli.exe`）
- **Python 3.10+** *(仅源码运行需要；使用便携版 `.exe` 无需安装 Python)*

## 快速开始

### 方式一：Windows 便携版（`.exe`，无需安装 Python）
1. 前往 [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) 下载 `windscribe-switcher-windows-x64.zip` 并解压到任意目录。
2. 将 `accounts.example.txt` 复制为 `accounts.txt`，按优先级填入账号（格式为 `username:password` —— **请填写用户名，不要填写邮箱**）：
   ```text
   username1:password1
   username2:password2
   ```
   *(以 `#` 开头的行会被忽略，可用于临时禁用某个账号。)*
3. 安装静默后台定时任务（每 1 分钟检测一次）：
   ```powershell
   .\ws-switcher.exe install-task
   ```

### 方式二：直接运行 Python 源码（零依赖）
```powershell
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
copy accounts.example.txt accounts.txt
# 编辑 accounts.txt 填入 username:password
.\ws-switcher.cmd install-task
```

## 配置说明（`settings.json`）

所有配置文件均存放在程序同级目录下：

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `threshold_percent` | `95` | 流量使用达到该百分比时触发切换 |
| `protocol` | `"ikev2:500"` | 重连使用的协议及可选端口 |
| `location` | `"best"` | 切换后的目标节点位置 |
| `preserve_location` | `true` | 为 `true` 时优先重连切换前的节点；为 `false` 时始终连接 `location` |
| `interval_minutes` | `1` | 任务计划程序检测间隔（分钟） |
| `notifications` | `true` | 是否开启 Windows 系统弹窗通知 |
| `check_updates` | `true` | 每 12 小时只读检查 GitHub 新版本（设为 `false` 可完全离线） |
| `skip_when_app_not_running` | `true` | `Windscribe.exe` 未运行时跳过检测 |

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

便携版请使用 `.\ws-switcher.exe`，源码版请使用 `.\ws-switcher.cmd`：

| 命令 | 说明 |
|---|---|
| `status` | 查看 Windscribe 实时状态、账号列表、剩余流量与定时任务状态 |
| `check [--dry-run]` | 执行一次检测（加 `--dry-run` 仅模拟不实际切换） |
| `switch [username]` | 手动切换到下一个账号或指定用户名 |
| `set-active <username>` | 若在客户端内手动切过账号，用于同步当前活跃账号记录 |
| `logs [--lines 40]` | 查看 `switcher.log` 最近日志 |
| `install-task` | 安装或更新 Windows 定时任务 |
| `uninstall-task` | 删除 Windows 定时任务 |
| `check-update` | 手动检查 GitHub Releases 是否有新版本 |
| `test-notify` | 发送一条测试 Windows 通知 |

## 安全说明与注意事项

- **本地凭证保护：** `accounts.txt` 仅保存在本地，密码通过标准输入（`stdin`）传递给 `windscribe-cli login`，绝不出现在命令行参数或日志中。请妥善保管 `accounts.txt`，切勿提交至 Git（已加入 `.gitignore`）。
- **最小网络访问：** 除本地调用 `windscribe-cli` 外，本工具唯一的外部请求是可选的每 12 小时一次 GitHub Releases 只读查询（不收集、不上传任何数据，也不会自动下载文件）。将 `"check_updates"` 设为 `false` 即可完全离线运行。
- **CAPTCHA 验证码：** 短时间内频繁切换账号可能触发 Windscribe 拼图验证码。本工具**不会**绕过验证码，仅弹窗提醒由用户手动完成。
- **杀毒软件误报说明：** 未经付费代码签名的 PyInstaller `.exe` 文件偶尔可能被 Windows Defender 误报。所有 Release 均由 GitHub Actions 自动透明构建并附带 `SHA256SUMS.txt` 校验和；如介意误报，推荐直接运行零依赖的 Python 源码版。

## 路线图 (Roadmap)

- [x] **Windows**（便携版 `.exe` + Python 源码 + 任务计划程序 + 系统通知）
- [ ] **Linux**（`systemd` / `cron` + `notify-send`）— *即将推出*
- [ ] **macOS**（`launchd` + `osascript`）— *即将推出*
- [ ] 可选隧道连通性健康检查

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
