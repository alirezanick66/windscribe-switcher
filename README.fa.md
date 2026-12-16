<div align="center">

# Windscribe Switcher

[English](README.md) | **فارسی** | [简体中文](README.zh.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#نقشه-راه-roadmap)

ابزار پرتابل ویندوز برای **جابه‌جایی خودکار بین چند اکانت Windscribe VPN** از طریق `windscribe-cli`.

*ابزار غیررسمی و متن‌باز — بدون وابستگی به شرکت Windscribe.*

</div>

---

## امکانات
- **سوییچ خودکار بر اساس حجم:** وقتی مصرف به **`95%` یا بیشتر** برسد (قابل تنظیم)، خودکار به اکانت بعدی در `accounts.txt` سوییچ می‌کند.
- **تشخیص خطای اکانت و لاگ‌اوت:** در صورت خطای اکانت، لاگ‌اوت یا `You are out of data` سوییچ می‌کند؛ اما روی قطعی موقت اینترنت (`Internet: Unavailable`، `SSL error` یا `No API connectivity`) سوییچ اشتباه انجام نمی‌دهد.
- **حفظ Firewall و لوکیشن:** اگر Firewall روشن باشد با `logout on` حفظ می‌شود و پس از لاگین خودکار به سرور قبلی (یا لوکیشن و پروتکل تنظیم‌شده) وصل می‌شود.
- **هشدار اولویت‌دار CAPTCHA:** اگر هنگام لاگین پازل CAPTCHA ظاهر شود (که نیاز به حل دستی دارد)، بعد از ۱۲ ثانیه یک نوتیفیکیشن با اولویت بالا (قابل مشاهده حتی در حالت Full-Screen) نشان می‌دهد و تا ۹۰ ثانیه منتظر می‌ماند تا بعد از حل دستی، اتصال مجدد را کامل کند.
- **ضد لوپ (Cooldown):** از سوییچ‌های تکراری بین اکانت‌های پرشده یا مشکل‌دار جلوگیری می‌کند.
- **منوی تعاملی با دبل‌کلیک:** با دبل‌کلیک روی `ws-switcher.exe` داشبورد زنده شامل وضعیت VPN، نوار مصرف حجم، انتخاب اکانت و بخش **`[4] Settings`** (انتخاب زنده پروتکل/پورت و لوکیشن از `windscribe-cli` با امکان اتصال فوری) باز می‌شود.
- **اجرای بی‌صدا در پس‌زمینه (هر ۱ دقیقه):** نصب یک‌دستوری در Windows Task Scheduler با فایل بدون پنجره (`ws-switcher-bg.exe`).
- **بررسی خواندنی آپدیت (هر ۱۲ ساعت):** فقط نسخه جدید را از GitHub Releases چک می‌کند و لینک دانلود را با نوتیفیکیشن می‌دهد تا خودت با مرورگر دانلود کنی (بدون دانلود خودکار فایل؛ قابل خاموش کردن در `settings.json`).

## پیش‌نیازها
- **Windows 10 / 11 (64-bit)**
- **Windscribe Desktop نسخه 2.25 یا بالاتر** (`C:\Program Files\Windscribe\windscribe-cli.exe`)

## راه‌اندازی سریع

1. فایل `windscribe-switcher-windows-x64.zip` را از بخش [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) دانلود و در یک پوشه Extract کنید.
2. فایل `accounts.txt` را باز کنید و اکانت‌های خود را به ترتیب اولویت وارد کنید (**حتماً Username وارد کنید، نه Email**):
   ```text
   username1:password1
   username2:password2
   username3:password3
   ```
3. روی **`ws-switcher.exe`** دبل‌کلیک کنید و عدد **`1`** را بزنید تا زمان‌بندی بی‌صدا (هر ۱ دقیقه) فعال شود *(یا در PowerShell دستور `.\ws-switcher.exe install-task` را اجرا کنید)*.

تمام! هر زمان می‌توانید با دبل‌کلیک روی `ws-switcher.exe` منوی تعاملی را باز کنید، یا با `.\ws-switcher.exe status` وضعیت کامل را در PowerShell ببینید:

<p align="center">
  <img src="docs/menu-preview.svg" alt="پیش‌نمایش منوی تعاملی ws-switcher.exe" width="700">
</p>

<details>
<summary>مشاهده پیش‌نمایش خروجی کامل <code>ws-switcher.exe status</code></summary>
<p align="center">
  <img src="docs/status-preview.svg" alt="پیش‌نمایش خروجی ws-switcher.exe status" width="760">
</p>
</details>

## تنظیمات (`settings.json`)
تنظیمات **پروتکل**، **لوکیشن** و **`Preserve Location`** را می‌توانید مستقیم از داخل منو (`[4] Settings`) تغییر دهید، یا فایل `settings.json` کنار `ws-switcher.exe` را ویرایش کنید:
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

| دستور | کاربرد |
|---|---|
| `.\ws-switcher.exe status` | نمایش وضعیت زنده Windscribe، لیست اکانت‌ها، حجم باقی‌مانده و Task |
| `.\ws-switcher.exe check [--dry-run]` | اجرای یک‌باره بررسی (یا شبیه‌سازی با `--dry-run`) |
| `.\ws-switcher.exe switch [username]` | سوییچ دستی به اکانت بعدی یا یک یوزرنیم مشخص |
| `.\ws-switcher.exe set-active <username>` | هماهنگ‌سازی نام اکانت فعال اگر دستی در اپ سوییچ کردید |
| `.\ws-switcher.exe logs [--lines 40]` | مشاهده آخرین خط‌های لاگ (`log.txt`) |
| `.\ws-switcher.exe install-task` | نصب/به‌روزرسانی Task در Windows Task Scheduler |
| `.\ws-switcher.exe uninstall-task` | حذف Task از Windows Task Scheduler |
| `.\ws-switcher.exe check-update` | بررسی دستی وجود نسخه جدید روی GitHub Releases |
| `.\ws-switcher.exe test-notify [--urgent]` | تست نوتیفیکیشن عادی یا با اولویت بالا (Full-Screen) |

## سوالات متداول (FAQ)
- **چطور یک اکانت را موقتاً غیرفعال کنم؟**
  اول خط آن اکانت در `accounts.txt` کاراکتر `#` بگذارید.
- **اگر `accounts.txt` یا `settings.json` را ویرایش کنم نیاز به ریستارت است؟**
  خیر؛ هر دو فایل در چک بعدی به‌صورت خودکار خوانده می‌شوند.
- **هنگام آپدیت به نسخه جدید کدام فایل‌ها را نگه دارم؟**
  فقط `accounts.txt` و `settings.json` خود را نگه دارید و بقیه فایل‌های نسخه جدید را جایگزین کنید.

## نکات امنیتی و محدودیت‌ها
- **ذخیره‌سازی محلی:** رمزهای داخل `accounts.txt` فقط روی سیستم خودتان هستند و صرفاً از طریق `stdin` به `windscribe-cli login` ارسال می‌شوند (هیچ‌وقت در لاگ یا آرگومان‌های سیستم ثبت نمی‌شوند).
- **حداقل ارتباط با بیرون:** تنها ارتباط بیرونی برنامه (در صورت فعال بودن `check_updates`) یک درخواست `GET` خواندنی به GitHub Releases API هر ۱۲ ساعت است؛ هیچ اطلاعاتی ارسال نمی‌شود و هیچ فایلی خودکار دانلود نمی‌شود. با `"check_updates": false` برنامه ۱۰۰٪ آفلاین کار می‌کند.
- **پازل CAPTCHA:** ممکن است Windscribe گاهی هنگام لاگین (به‌خصوص پس از چند سوییچ پشت‌سرهم) پازل CAPTCHA نشان دهد. این ابزار کپچا را دور نمی‌زند و فقط با نوتیفیکیشن خبرتان می‌کند تا دستی حلش کنید.
- **هشدار احتمالی Windows Defender:** فایل‌های `.exe` ساخته‌شده با PyInstaller بدون امضای دیجیتال پولی گاهی False Positive می‌گیرند. تمام نسخه‌ها به‌صورت شفاف روی سرورهای GitHub Actions همراه با `SHA256SUMS.txt` ساخته می‌شوند؛ همچنین می‌توانید مستقیم از سورس Python اجرا کنید.

## نقشه راه (Roadmap)
- [x] **Windows** (10 / 11, 64-bit)
- [ ] **Linux** *(به‌زودی)*
- [ ] **macOS** *(به‌زودی)*

## توسعه و اجرا از سورس Python
برای اجرا مستقیم از سورس Python (بدون وابستگی خارجی)، اجرای تست‌ها یا مشارکت در توسعه، [DEVELOPMENT.md](DEVELOPMENT.md) را ببینید.

## لایسنس
منتشرشده تحت لایسنس [MIT](LICENSE).
