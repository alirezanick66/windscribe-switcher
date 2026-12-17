# Windscribe Switcher

[English](README.md) | [فارسی](README.fa.md) | **简体中文** | [Русский](README.ru.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Platform: Windows & Linux](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-0078D6.svg)](#路线图-roadmap)

便携式 Windows / Linux 工具，通过 `windscribe-cli` 实现 **Windscribe VPN 多账号自动切换**。

> [!NOTE]
> 非官方开源工具 —— 与 Windscribe 官方无任何隶属关系。

![ws-switcher.exe 交互式菜单预览](docs/menu-preview.svg)

---

## 功能特性

- **流量配额自动切换：** 当已用流量达到 **`95%`**（可在配置中修改）时，自动切换到 `accounts.txt` 中的下一个账号。
- **账号异常检测：** 检测到账号登录错误、意外退出登录或 `You are out of data` 时自动切换；同时忽略临时网络中断（如 `Internet: Unavailable`、`SSL error`、`No API connectivity`）。
- **保留防火墙与节点：** 若开启了 Windscribe 防火墙，会使用 `logout on` 保持开启状态；切换完成后自动重连至之前的节点（或配置的 `location` 与 `protocol`）。
- **高优先级 CAPTCHA 提醒：** 登录弹出人工拼图验证码（CAPTCHA）时，程序会在 12 秒后发送高优先级桌面通知（Windows 全屏高优先级通知 / Linux `notify-send` `critical` 通知），并等待最多 90 秒，手动完成后自动继续重连。
- **防频繁切换冷却（Cooldown）：** 账号流量耗尽或出错后进入冷却期，避免在失效账号之间死循环。
- **交互式菜单：** 在 Windows 上双击 `ws-switcher.exe`（或在 Linux 上运行 `./ws-switcher`）打开实时仪表盘，展示 VPN 状态、流量进度条、账号切换选择器与内置 **`[4] Settings`**（直接从 `windscribe-cli` 选择协议/端口与节点，并支持立即重连）。
- **静默后台检测（每 1 分钟）：** 一键注册后台任务 —— Windows 使用无窗口任务计划程序（`ws-switcher-bg.exe`），Linux 自动使用 `systemd --user` 定时器（并在无 systemd 环境下自动回退到 `crontab`）。
- **只读更新检查：** 每 12 小时（或在菜单中选择 `[6] Check Updates`）仅向 GitHub Releases API 发起只读查询；有新版本时通过通知提供链接由用户自行下载，绝不自动下载或替换文件。

## 环境要求

- **Windows 10 / 11（64 位）** 或 **Linux（64 位：Ubuntu 22.04+、Debian 12+、Fedora、Arch、Mint、Pop!_OS、openSUSE）**
- 已安装 **Windscribe Desktop 2.25+**（Windows：`C:\Program Files\Windscribe\windscribe-cli.exe`；Linux：`windscribe-cli`）
- *（Linux 可选）* 安装 `notify-send`（`libnotify-bin` / `libnotify`）以接收桌面通知

## 快速开始

### Windows

1. 前往 [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) 下载 `windscribe-switcher-windows-x64.zip` 并解压到任意目录。
2. 打开 `accounts.txt`，按优先级填入账号（格式为 `username:password` —— **请填写用户名，不要填写邮箱**）：

```text
username1:password1
username2:password2
username3:password3
```

3. 双击 **`ws-switcher.exe`** 并按 **`1`** 安装每 1 分钟的静默后台任务 *(或在 PowerShell 中运行 `.\ws-switcher.exe install-task`)*。

### Linux

1. 前往 [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) 下载 `windscribe-switcher-linux-x64.tar.gz` 并解压：

```bash
mkdir -p ~/windscribe-switcher && tar -xzf windscribe-switcher-linux-x64.tar.gz -C ~/windscribe-switcher
cd ~/windscribe-switcher
```

2. 编辑 `accounts.txt`，按 `username:password` 格式填入账号（**请填写用户名，不要填写邮箱**）。
3. 运行 **`./ws-switcher`** 并按 **`1`** 安装每 1 分钟的后台定时任务（自动使用 `systemd --user`，无 systemd 时自动回退到 `crontab`）。

完成！随时打开 `ws-switcher` 即可进入交互式菜单。

## 配置说明（`settings.json`）

可直接在交互式菜单（**`[4] Settings`**）中修改 **协议**、**节点位置** 与 **`Preserve Location`**，或手动编辑 `ws-switcher.exe` 同级目录下的 `settings.json`：

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `threshold_percent` | `95` | 流量使用达到该百分比时触发切换 |
| `protocol` | `"ikev2:500"` | 重连使用的协议与端口 |
| `location` | `"best"` | 切换后的目标节点位置 |
| `preserve_location` | `true` | 为 `true` 时优先重连切换前的节点；为 `false` 时始终连接 `location` |
| `interval_minutes` | `1` | 任务计划程序检测间隔（分钟） |
| `notifications` | `true` | 是否开启 Windows 系统通知 |
| `check_updates` | `true` | 每 12 小时只读检查 GitHub 新版本（设为 `false` 可完全离线） |

## 常见问题 (FAQ)

- **最多支持多少个账号？**
  **无上限。** 你可以在 `accounts.txt` 中添加任意数量的 `username:password` 账号，程序会按顺序自动轮换（交互式菜单最多显示 7 个账号并标注 `+N more`）。
- **支持 Windscribe 免费版（10 GB）账号吗？**
  支持，专为多账号场景（含免费版）设计；`[4] Settings → Location` 内置独立的 **Free Locations** 免费节点列表，直接读取自 `windscribe-cli`。
- **如果我关闭了 Windscribe 客户端，后台任务会自动启动它吗？**
  不会。后台任务会先检测 Windscribe 客户端是否正在运行（Windows 检测 `Windscribe.exe`，Linux 通过 `/proc` 检测 `Windscribe` 并忽略后台 `windscribe-helper`），未运行时直接静默跳过。*（若在无桌面环境的 Linux 服务器仅使用 CLI 版 Windscribe，请在 `settings.json` 中设置 `"skip_when_app_not_running": false`。）*
- **网络临时断线时会被误判并切换账号吗？**
  不会。临时网络异常（`Internet: Unavailable`、`SSL error`、`No API connectivity`）会被安全忽略，不会退出登录或错误切换。
- **为什么切换账号时会出现 CAPTCHA 拼图验证码？**
  这是 Windscribe 客户端在登录时用于验证真实账号的正常机制。本工具**不会**绕过验证码；等待 12 秒后会弹出全屏高优先级通知（`Windows Message Nudge`）并最多等待 90 秒，手动完成拼图后会自动继续重连。
- **如何获知程序的最新版本？**
  只需打开 `ws-switcher.exe`，在菜单中选择 **`[6] Check Updates`** 即可。启用 `check_updates`（默认开启）时，后台任务也会每 12 小时自动检查 GitHub Releases，并在有新版本时发送带下载链接的通知。
- **本工具会访问或上传我的个人数据吗？**
  **不会 —— 绝不收集或发送任何个人数据。** `accounts.txt`、`settings.json`、`state.json` 与 `log.txt` 全部保存在本地，密码仅通过本地 `stdin` 传递给 `windscribe-cli.exe`（绝不写入日志或上传网络；请妥善保管 `accounts.txt`）。程序唯一的外部请求是可选的每 12 小时一次 GitHub Releases 只读版本检查，将 `"check_updates"` 设为 `false` 即可 100% 离线运行。全部代码均为零第三方依赖的开源纯 Python，可随时审计。
- **为什么 Windows Defender / SmartScreen 有时会误报 `ws-switcher.exe`？**
  未经付费代码签名的 PyInstaller `.exe` 文件偶尔可能被杀毒软件误报。所有 Release 均由 GitHub Actions 透明构建并附带可校验的 `SHA256SUMS.txt`；你也可以直接运行零依赖的 Python 源码版。
- **如何临时禁用某个账号？**
  在 `accounts.txt` 中该行开头加上 `#` 即可。
- **修改 `accounts.txt` 或 `settings.json` 后需要重启吗？**
  不需要，下一次检测周期会自动读取最新配置。
- **升级新版本时如何保留配置？**
  保留现有的 `accounts.txt` 和 `settings.json`，将新版本压缩包中的其他文件覆盖解压即可。

<details>
<summary>进阶：CLI 命令与手动配置示例</summary>

### CLI 常用命令

| 命令 | 说明 |
| --- | --- |
| `.\ws-switcher.exe status` | 查看 Windscribe 实时状态、账号列表、剩余流量与定时任务状态 |
| `.\ws-switcher.exe check [--dry-run]` | 执行一次检测（加 `--dry-run` 仅模拟不实际切换） |
| `.\ws-switcher.exe switch [username]` | 手动切换到下一个账号或指定用户名 |
| `.\ws-switcher.exe set-active <username>` | 若在客户端内手动切过账号，用于同步当前活跃账号记录 |
| `.\ws-switcher.exe logs [--lines 40]` | 查看 `log.txt` 最近日志 |
| `.\ws-switcher.exe install-task` | 安装或更新 Windows 定时任务 |
| `.\ws-switcher.exe uninstall-task` | 删除 Windows 定时任务 |
| `.\ws-switcher.exe check-update` | 手动检查 GitHub Releases 是否有新版本 |
| `.\ws-switcher.exe test-notify [--urgent]` | 测试普通通知或全屏高优先级通知 |

`.\ws-switcher.exe status` 输出预览：

![ws-switcher.exe status 输出预览](docs/status-preview.svg)

### 手动 `protocol` 示例

不区分大小写（`协议:端口` 或 `协议`）：

| 配置值 | 说明 |
| --- | --- |
| `"wireguard:443"` | WireGuard（常用端口：`443`, `80`, `53`, `123`, `1194`, `65142`） |
| `"ikev2:500"` | IKEv2 |
| `"udp:443"` | OpenVPN UDP |
| `"tcp:443"` | OpenVPN TCP |
| `"stealth:443"` | Stealth 抗封锁协议 |
| `"wstunnel:443"` | WebSocket 隧道 |
| `""` | 使用 Windscribe 客户端中设置的默认协议 |

查看某协议支持的端口：

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### 手动 `location` 示例

支持 `"best"`、国家名（`"Germany"`）、两位国家代码（`"DE"`）、城市名（`"Frankfurt"`）或具体节点昵称（Nickname）：

```json
"location": "Sausage Party",
"preserve_location": false
```

*(带有 `(Pro)` 标记的节点仅限 Pro 会员使用。)* 查看全部节点列表：

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

</details>

## 路线图 (Roadmap)

- [x] **Windows**（10 / 11，64 位）
- [x] **Linux**（64 位，`systemd --user` 与 `cron`）

## 开发者与源码运行

如需直接运行 Python 源码（零第三方依赖）、运行单元测试或参与贡献，请查看 [DEVELOPMENT.md](DEVELOPMENT.md)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
