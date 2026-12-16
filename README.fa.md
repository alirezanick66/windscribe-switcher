<div align="center">

# Windscribe Switcher

[English](README.md) | **فارسی** | [简体中文](README.zh.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

ابزار خط فرمان سبک، Portable و بدون وابستگی خارجی برای **سوییچ خودکار به اکانت پشتیبان Windscribe** از طریق `windscribe-cli`.

*ابزار غیررسمی و متن‌باز — بدون وابستگی به شرکت Windscribe.*

</div>

---

## امکانات
- **بررسی خودکار حجم اکانت:** وقتی مصرف به **`95%` یا بیشتر** برسد (قابل تنظیم)، خودکار به اکانت بعدی در `accounts.txt` سوییچ می‌کند.
- **تشخیص خطای اکانت و لاگ‌اوت:** در صورت خطای اکانت، لاگ‌اوت یا `You are out of data` سوییچ می‌کند؛ اما روی قطعی موقت اینترنت (`Internet: Unavailable`، `SSL error` یا `No API connectivity`) سوییچ اشتباه انجام نمی‌دهد.
- **عدم باز کردن Windscribe بسته:** اگر خودت `Windscribe.exe` را بسته باشی، بی‌صدا رد می‌شود و اپ را باز نمی‌کند.
- **حفظ Firewall و لوکیشن:** اگر Firewall روشن باشد با `logout on` حفظ می‌شود و پس از لاگین خودکار به سرور قبلی (یا لوکیشن و پروتکل تنظیم‌شده) وصل می‌شود.
- **هشدار CAPTCHA:** اگر هنگام لاگین پازل CAPTCHA ظاهر شود (که نیاز به حل دستی دارد)، بعد از ۱۲ ثانیه با نوتیفیکیشن ویندوز خبرت می‌کند و تا ۹۰ ثانیه منتظر می‌ماند تا بعد از حل دستی، اتصال مجدد را خودش کامل کند.
- **بررسی خواندنی آپدیت (هر ۱۲ ساعت):** فقط نسخه جدید را از GitHub Releases چک می‌کند و در صورت وجود آپدیت، لینک دانلود را با نوتیفیکیشن به تو می‌دهد تا خودت با مرورگر دانلود کنی (بدون دانلود یا دستکاری خودکار فایل‌ها؛ قابل خاموش کردن در `settings.json`).
- **کاملاً Portable:** همه فایل‌ها (`accounts.txt`، `settings.json`، `state.json`، `switcher.log`) کنار خود برنامه هستند.

## پیش‌نیازها
- **Windows 10 / 11** *(پشتیبانی Linux و macOS به‌زودی اضافه می‌شود)*
- **Windscribe Desktop نسخه 2.25 یا بالاتر** (`C:\Program Files\Windscribe\windscribe-cli.exe`)
- **Python 3.10+** *(فقط در صورت اجرا از سورس؛ برای نسخه `.exe` نیازی به نصب Python نیست)*

## راه‌اندازی سریع

### روش ۱: نسخه آماده ویندوز (`.exe` — بدون نیاز به Python)
1. فایل `windscribe-switcher-windows-x64.zip` را از بخش [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) دانلود و در یک پوشه Extract کنید.
2. فایل `accounts.example.txt` را با نام `accounts.txt` کپی کنید و اکانت‌ها را به ترتیب اولویت وارد کنید (**حتماً Username وارد کنید، نه Email**):
   ```text
   username1:password1
   username2:password2
   ```
   *(خط‌های شروع‌شده با `#` نادیده گرفته می‌شوند؛ برای غیرفعال کردن موقت یک اکانت کافی است اولش `#` بگذارید.)*
3. زمان‌بندی بی‌صدا (هر ۱ دقیقه با `ws-switcher-bg.exe` بدون پنجره سیاه) را فعال کنید:
   ```powershell
   .\ws-switcher.exe install-task
   ```

### روش ۲: اجرا از سورس Python (پیشنهادی برای برنامه‌نویسان)
```powershell
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
copy accounts.example.txt accounts.txt
# اکانت‌های خود را در accounts.txt وارد کنید
.\ws-switcher.cmd install-task
```

## تنظیمات (`settings.json`)
تنظیمات ساده و قابل ویرایش کنار برنامه هستند:
- `threshold_percent`: آستانه مصرف برای سوییچ (پیش‌فرض `95`)
- `protocol`: پروتکل و پورت اتصال مجدد (پیش‌فرض `"ikev2:500"`)
- `location`: لوکیشن مقصد بعد از سوییچ (پیش‌فرض `"best"`)
- `preserve_location`: اگر `true` باشد ابتدا سعی می‌کند به همان لوکیشن قبل از سوییچ وصل شود و در صورت خطا سراغ `location` می‌رود؛ اگر `false` باشد همیشه مستقیم به `location` وصل می‌شود.
- `interval_minutes`: بازه چک Task Scheduler (پیش‌فرض `1`)
- `notifications`: فعال/غیرفعال بودن نوتیفیکیشن ویندوز (`true`)
- `check_updates`: بررسی خواندنی نسخه جدید هر ۱۲ ساعت از گیتهاب (`true`؛ برای ۱۰۰٪ آفلاین بودن روی `false` بگذارید)

### راهنما و مثال‌های `protocol`
نام پروتکل حساس به حروف بزرگ/کوچک نیست و می‌توان با `:پورت` یا بدون پورت نوشت:

| مقدار در `settings.json` | توضیح |
|---|---|
| `"wireguard"` یا `"wireguard:443"` | پروتکل WireGuard (پورت‌های رایج: `443`, `80`, `53`, `123`, `1194`, `65142`) |
| `"ikev2"` یا `"ikev2:500"` | پروتکل IKEv2 |
| `"udp"` یا `"udp:443"` | OpenVPN UDP |
| `"tcp"` یا `"tcp:443"` | OpenVPN TCP |
| `"stealth"` یا `"stealth:443"` | پروتکل ضد محدودیت Stealth |
| `"wstunnel"` یا `"wstunnel:443"` | پروتکل WebSocket Tunnel |
| `""` | استفاده از پروتکل پیش‌فرض تنظیم‌شده داخل اپلیکیشن Windscribe |

برای دیدن پورت‌های مجاز هر پروتکل:
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### راهنما و مثال‌های `location`
نیازی به نوشتن نام کامل سرور نیست؛ هر کدام از حالت‌های زیر قابل استفاده است:
- **بهترین سرور خودکار:** `"best"`
- **نام کشور یا کد ۲ حرفی (ISO):** `"Germany"` یا `"DE"`
- **نام شهر:** `"Frankfurt"`
- **نام سرور خاص (Nickname):** فرض کنید آلمان دو سرور زیر را دارد:
  ```text
  Germany - Frankfurt - Sausage Party (10 Gbps)
  Germany - Frankfurt - Wurstchen (10 Gbps)
  ```
  برای اتصال مستقیم و همیشگی به `Sausage Party` کافی است در `settings.json` بنویسید:
  ```json
  "location": "Sausage Party",
  "preserve_location": false
  ```

*(توجه: سرورهایی که کنارشان `(Pro)` درج شده روی اکانت Free در دسترس نیستند.)*
برای دیدن لیست کامل سرورها:
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

## دستورهای CLI

در نسخه `.exe` از `.\ws-switcher.exe` و در نسخه Python از `.\ws-switcher.cmd` استفاده کنید:

| دستور | کاربرد |
|---|---|
| `status` | نمایش وضعیت زنده Windscribe، لیست اکانت‌ها، حجم باقی‌مانده و Task |
| `check [--dry-run]` | اجرای یک‌باره بررسی (یا شبیه‌سازی با `--dry-run`) |
| `switch [username]` | سوییچ دستی به اکانت بعدی یا یک یوزرنیم مشخص |
| `set-active <username>` | هماهنگ‌سازی نام اکانت فعال اگر دستی در اپ سوییچ کردید |
| `logs [--lines 40]` | مشاهده آخرین خط‌های لاگ (`switcher.log`) |
| `install-task` | نصب/به‌روزرسانی Task در Windows Task Scheduler |
| `uninstall-task` | حذف Task از Windows Task Scheduler |
| `check-update` | بررسی دستی وجود نسخه جدید روی GitHub Releases |
| `test-notify` | تست نمایش نوتیفیکیشن ویندوز |

## نکات امنیتی و محدودیت‌ها
- **ذخیره‌سازی محلی:** رمزهای داخل `accounts.txt` فقط روی سیستم خودتان هستند و صرفاً از طریق `stdin` به `windscribe-cli login` ارسال می‌شوند (هیچ‌وقت در لاگ یا آرگومان‌های سیستم ثبت نمی‌شوند). فایل `accounts.txt` را به اشتراک نگذارید.
- **حداقل ارتباط با بیرون:** تنها ارتباط بیرونی برنامه (در صورت فعال بودن `check_updates`) یک درخواست `GET` خواندنی به GitHub Releases API هر ۱۲ ساعت است؛ هیچ اطلاعاتی ارسال نمی‌شود و هیچ فایلی خودکار دانلود نمی‌شود. با `"check_updates": false` برنامه ۱۰۰٪ آفلاین کار می‌کند.
- **پازل CAPTCHA:** ممکن است Windscribe گاهی هنگام لاگین (به‌خصوص پس از چند سوییچ پشت‌سرهم) پازل CAPTCHA نشان دهد. این ابزار کپچا را دور نمی‌زند و فقط با نوتیفیکیشن خبرتان می‌کند تا دستی حلش کنید.
- **هشدار احتمالی Windows Defender:** فایل‌های `.exe` ساخته‌شده با PyInstaller بدون امضای دیجیتال پولی گاهی False Positive می‌گیرند. تمام نسخه‌ها به‌صورت شفاف روی سرورهای GitHub Actions همراه با `SHA256SUMS.txt` ساخته می‌شوند؛ همچنین همیشه می‌توانید مستقیم از سورس Python اجرا کنید.

## نقشه راه (Roadmap)
- [x] **ویندوز** (نسخه `.exe` و Python + Task Scheduler + Toast Notification)
- [ ] **لینوکس** (`systemd` / `cron` + `notify-send`) — *به‌زودی*
- [ ] **مک (macOS)** (`launchd` + `osascript`) — *به‌زودی*

## لایسنس
منتشرشده تحت لایسنس [MIT](LICENSE).
