# Windscribe Switcher

[English](README.md) | **فارسی** | [简体中文](README.zh.md) | [Русский](README.ru.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Platform: Windows & Linux](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-0078D6.svg)](#نقشه-راه-roadmap)

ابزار پرتابل برای ویندوز و لینوکس جهت **جابه‌جایی خودکار بین چند اکانت Windscribe VPN** از طریق `windscribe-cli`.

> [!NOTE]
> ابزار غیررسمی و متن‌باز — بدون وابستگی به شرکت Windscribe.

![پیش‌نمایش منوی تعاملی ws-switcher.exe](docs/menu-preview.svg)

---

## امکانات

- **سوییچ خودکار بر اساس حجم:** وقتی مصرف به **`95%` یا بیشتر** برسد (قابل تنظیم)، خودکار به اکانت بعدی در `accounts.txt` سوییچ می‌کند.
- **تشخیص خطای اکانت و لاگ‌اوت:** در صورت خطای اکانت، لاگ‌اوت یا `You are out of data` سوییچ می‌کند؛ اما روی قطعی موقت اینترنت (`Internet: Unavailable`، `SSL error` یا `No API connectivity`) سوییچ اشتباه انجام نمی‌دهد.
- **حفظ Firewall و لوکیشن:** اگر Firewall روشن باشد با `logout on` حفظ می‌شود و پس از لاگین خودکار به سرور قبلی (یا لوکیشن و پروتکل تنظیم‌شده) وصل می‌شود.
- **هشدار اولویت‌دار CAPTCHA:** وقتی هنگام لاگین پازل CAPTCHA ظاهر می‌شود، بعد از ۱۲ ثانیه یک نوتیفیکیشن با اولویت بالا (Toast تمام‌صفحه در ویندوز و `notify-send` با اولویت `critical` در لینوکس) نشان می‌دهد و تا ۹۰ ثانیه منتظر می‌ماند تا بعد از حل دستی، اتصال مجدد را کامل کند.
- **ضد لوپ (Cooldown):** از سوییچ‌های تکراری بین اکانت‌های پرشده یا مشکل‌دار جلوگیری می‌کند.
- **منوی تعاملی:** با اجرای `ws-switcher.exe` (ویندوز) یا `./ws-switcher` (لینوکس) داشبورد زنده شامل وضعیت VPN، نوار مصرف حجم، انتخاب اکانت و بخش **`[4] Settings`** (انتخاب زنده پروتکل/پورت و لوکیشن از `windscribe-cli` با امکان اتصال فوری) باز می‌شود.
- **اجرای بی‌صدا در پس‌زمینه (هر ۱ دقیقه):** نصب تک‌کلیدی با Windows Task Scheduler (`ws-switcher-bg.exe` بدون پنجره) در ویندوز، و `systemd --user` timer (با جایگزین خودکار `crontab`) در لینوکس.
- **بررسی خواندنی آپدیت (هر ۱۲ ساعت):** نسخه جدید را از GitHub Releases چک می‌کند (یا با گزینه `[6] Check Updates` در منو) و لینک دانلود را نمایش می‌دهد — بدون دانلود یا تغییر خودکار فایل‌ها.

## پیش‌نیازها

- **Windows 10 / 11 (64-bit)** یا **Linux (64-bit: اوبونتو 22.04+، دبیان 12+، فدورا، آرچ، مینت، Pop!_OS و openSUSE)**
- **Windscribe Desktop نسخه 2.25 یا بالاتر** (`C:\Program Files\Windscribe\windscribe-cli.exe` در ویندوز، یا `windscribe-cli` در لینوکس)
- *(اختیاری در لینوکس)* بسته `libnotify` (`notify-send`) برای نمایش نوتیفیکیشن دسکتاپ

## راه‌اندازی سریع

### ویندوز

1. فایل `windscribe-switcher-windows-x64.zip` را از بخش [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) دانلود و در یک پوشه Extract کنید.
2. فایل `accounts.txt` را باز کنید و اکانت‌های خود را به ترتیب اولویت وارد کنید (**حتماً Username وارد کنید، نه Email**):

```text
username1:password1
username2:password2
username3:password3
```

3. روی **`ws-switcher.exe`** دبل‌کلیک کنید و عدد **`1`** را بزنید تا زمان‌بندی بی‌صدا (هر ۱ دقیقه) فعال شود *(یا در PowerShell دستور `.\ws-switcher.exe install-task` را اجرا کنید)*.

### لینوکس

1. فایل `windscribe-switcher-linux-x64.tar.gz` را از [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) دانلود و استخراج کنید:

```bash
mkdir -p ~/windscribe-switcher && tar -xzf windscribe-switcher-linux-x64.tar.gz -C ~/windscribe-switcher
cd ~/windscribe-switcher
```

2. اکانت‌های خود را با فرمت `username:password` در `accounts.txt` وارد کنید (**حتماً Username، نه Email**).
3. دستور **`./ws-switcher`** را اجرا کنید و عدد **`1`** را بزنید تا زمان‌بندی هر ۱ دقیقه (`systemd --user` یا جایگزین خودکار `crontab`) نصب شود.

تمام! هر زمان می‌توانید با اجرای `ws-switcher` منوی تعاملی را باز کنید.

## تنظیمات (`settings.json`)

تنظیمات **پروتکل**، **لوکیشن** و **`Preserve Location`** را می‌توانید مستقیم از داخل منو (**`[4] Settings`**) تغییر دهید، یا فایل `settings.json` کنار `ws-switcher.exe` را ویرایش کنید:

| کلید | پیش‌فرض | توضیح |
| --- | --- | --- |
| `threshold_percent` | `95` | آستانه مصرف برای سوییچ خودکار |
| `protocol` | `"ikev2:500"` | پروتکل و پورت اتصال مجدد |
| `location` | `"best"` | لوکیشن مقصد بعد از سوییچ |
| `preserve_location` | `true` | اگر `true` باشد اول سرور قبلی را امتحان می‌کند؛ اگر `false` باشد همیشه مستقیم به `location` وصل می‌شود |
| `interval_minutes` | `1` | بازه چک Task Scheduler (دقیقه) |
| `notifications` | `true` | فعال/غیرفعال بودن نوتیفیکیشن ویندوز |
| `check_updates` | `true` | بررسی خواندنی نسخه جدید هر ۱۲ ساعت از گیتهاب (`false` = ۱۰۰٪ آفلاین) |

## سوالات متداول (FAQ)

- **این برنامه از چند اکانت پشتیبانی می‌کند؟**
  **نامحدود.** هر تعداد اکانت (`username:password`) در `accounts.txt` قرار دهید به ترتیب اولویت بین همه آن‌ها سوییچ می‌شود (در منو تا ۷ اکانت + `+N more` نمایش داده می‌شود).
- **آیا با اکانت‌های رایگان (10 GB) Windscribe هم کار می‌کند؟**
  بله؛ دقیقاً برای استفاده چنداکانتی (از جمله اکانت‌های رایگان) طراحی شده و داخل `[4] Settings → Location` لیست جداگانه **سرورهای رایگان (Free Locations)** را مستقیم از `windscribe-cli` نمایش می‌دهد.
- **اگر اپلیکیشن Windscribe بسته باشد، برنامه خودش آن را باز می‌کند؟**
  خیر؛ Task پس‌زمینه ابتدا بررسی می‌کند که Windscribe باز باشد (`Windscribe.exe` در ویندوز و `Windscribe` از طریق `/proc` در لینوکس — با نادیده گرفتن `windscribe-helper`) و در صورت بسته بودن، بی‌صدا رد می‌شود. *(در سرورهای لینوکسی بدون محیط گرافیکی که فقط از نسخه CLI استفاده می‌کنند، در `settings.json` مقدار `"skip_when_app_not_running": false` بگذارید.)*
- **اگر اینترنت موقتاً قطع شود اشتباهی اکانت را عوض می‌کند؟**
  خیر؛ خطاهای موقت شبکه (`Internet: Unavailable`، `SSL error` و `No API connectivity`) نادیده گرفته می‌شوند تا لاگ‌اوت یا سوییچ اشتباه رخ ندهد.
- **چرا هنگام سوییچ اکانت پازل CAPTCHA نمایش داده می‌شود؟**
  این رفتار طبیعی خود اپلیکیشن Windscribe برای تشخیص و ارزیابی واقعی بودن اکانت‌ها هنگام لاگین است. این ابزار کپچا را دور نمی‌زند؛ بعد از ۱۲ ثانیه یک هشدار اولویت‌دار تمام‌صفحه (`Windows Message Nudge`) می‌دهد و تا ۹۰ ثانیه منتظر می‌ماند تا پس از حل دستی پازل، اتصال مجدد را خودکار کامل کند.
- **چطور می‌توانم از آخرین آپدیت برنامه باخبر شوم؟**
  کافی است برنامه را باز کنید و در منو گزینه **`[6] Check Updates`** را بزنید. علاوه بر این، وقتی `check_updates` فعال باشد (حالت پیش‌فرض)، برنامه هر ۱۲ ساعت یک‌بار خودکار نسخه جدید را چک می‌کند و در صورت وجود آپدیت، با نوتیفیکیشن و لینک دانلود خبرتان می‌دهد.
- **آیا این برنامه به اطلاعات شخصی من دسترسی دارد یا چیزی به جایی می‌فرستد؟**
  **خیر — هیچ اطلاعات شخصی یا کاربری جمع‌آوری یا ارسال نمی‌شود.** فایل‌های `accounts.txt`، `settings.json`، `state.json` و `log.txt` صددرصد روی سیستم خودتان باقی می‌مانند و رمز عبورها صرفاً به‌صورت محلی از طریق `stdin` به `windscribe-cli.exe` داده می‌شوند (و هرگز در لاگ ثبت یا به اینترنت ارسال نمی‌شوند؛ فایل `accounts.txt` را خصوصی نگه دارید). تنها درخواست بیرونی برنامه یک درخواست خواندنیِ `GET` به GitHub Releases API (هر ۱۲ ساعت برای چک نسخه جدید) است که آن را هم می‌توانید با `"check_updates": false` کاملاً خاموش کنید تا برنامه ۱۰۰٪ آفلاین باشد. تمام کد برنامه متن‌باز و با پایتون خالص (بدون هیچ کتابخانه خارجی) نوشته شده و قابل بررسی است.
- **چرا ممکن است Windows Defender یا SmartScreen به `ws-switcher.exe` هشدار بدهد؟**
  فایل‌های `.exe` ساخته‌شده با PyInstaller بدون امضای دیجیتال پولی گاهی هشدار اشتباه (False Positive) می‌گیرند. تمام نسخه‌ها به‌صورت شفاف روی سرورهای GitHub Actions همراه با هش قابل بررسی `SHA256SUMS.txt` ساخته می‌شوند؛ همچنین می‌توانید مستقیم از سورس Python اجرا کنید.
- **چطور یک اکانت را موقتاً غیرفعال کنم؟**
  اول خط آن اکانت در `accounts.txt` کاراکتر `#` بگذارید.
- **اگر `accounts.txt` یا `settings.json` را ویرایش کنم نیاز به ریستارت است؟**
  خیر؛ هر دو فایل در چک بعدی به‌صورت خودکار خوانده می‌شوند.
- **هنگام آپدیت به نسخه جدید کدام فایل‌ها را نگه دارم؟**
  فقط `accounts.txt` و `settings.json` خود را نگه دارید و بقیه فایل‌های نسخه جدید را جایگزین کنید.

<details>
<summary>پیشرفته: دستورهای CLI و مثال‌های دستی تنظیمات</summary>

### دستورهای CLI

| دستور | کاربرد |
| --- | --- |
| `.\ws-switcher.exe status` | نمایش وضعیت زنده Windscribe، لیست اکانت‌ها، حجم باقی‌مانده و Task |
| `.\ws-switcher.exe check [--dry-run]` | اجرای یک‌باره بررسی (یا شبیه‌سازی با `--dry-run`) |
| `.\ws-switcher.exe switch [username]` | سوییچ دستی به اکانت بعدی یا یک یوزرنیم مشخص |
| `.\ws-switcher.exe set-active <username>` | هماهنگ‌سازی نام اکانت فعال اگر دستی در اپ Windscribe سوییچ کردید |
| `.\ws-switcher.exe logs [--lines 40]` | مشاهده آخرین خط‌های لاگ (`log.txt`) |
| `.\ws-switcher.exe install-task` | نصب/به‌روزرسانی Task در Windows Task Scheduler |
| `.\ws-switcher.exe uninstall-task` | حذف Task از Windows Task Scheduler |
| `.\ws-switcher.exe check-update` | بررسی دستی وجود نسخه جدید روی GitHub Releases |
| `.\ws-switcher.exe test-notify [--urgent]` | تست نوتیفیکیشن عادی یا با اولویت بالا (Full-Screen) |

پیش‌نمایش خروجی `.\ws-switcher.exe status`:

![پیش‌نمایش خروجی ws-switcher.exe status](docs/status-preview.svg)

### مثال‌های دستی `protocol`

نام پروتکل حساس به حروف بزرگ/کوچک نیست (`protocol:port` یا `protocol`):

| مقدار در `settings.json` | توضیح |
| --- | --- |
| `"wireguard:443"` | پروتکل WireGuard (پورت‌های رایج: `443`, `80`, `53`, `123`, `1194`, `65142`) |
| `"ikev2:500"` | پروتکل IKEv2 |
| `"udp:443"` | OpenVPN UDP |
| `"tcp:443"` | OpenVPN TCP |
| `"stealth:443"` | پروتکل ضد محدودیت Stealth |
| `"wstunnel:443"` | پروتکل WebSocket Tunnel |
| `""` | استفاده از پروتکل پیش‌فرض تنظیم‌شده داخل اپلیکیشن Windscribe |

برای دیدن پورت‌های مجاز هر پروتکل:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### مثال‌های دستی `location`

می‌توانید از `"best"`، نام کشور (`"Germany"`)، کد ۲ حرفی (`"DE"`)، شهر (`"Frankfurt"`) یا نام سرور خاص (Nickname) استفاده کنید:

```json
"location": "Sausage Party",
"preserve_location": false
```

*(سرورهایی که کنارشان `(Pro)` درج شده روی اکانت Free در دسترس نیستند.)* برای دیدن لیست کامل سرورها:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

</details>

## نقشه راه (Roadmap)

- [x] **Windows** (10 / 11, 64-bit)
- [x] **Linux** (64-bit، `systemd --user` و `cron`)

## توسعه و اجرا از سورس Python

برای اجرا مستقیم از سورس Python (بدون وابستگی خارجی)، اجرای تست‌ها یا مشارکت در توسعه، [DEVELOPMENT.md](DEVELOPMENT.md) را ببینید.

## لایسنس

منتشرشده تحت لایسنس [MIT](LICENSE).
