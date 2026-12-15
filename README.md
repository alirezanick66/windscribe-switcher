# Windscribe Switcher

ابزار خط فرمان سبک، Portable و بدون وابستگی خارجی (فقط کتابخانه استاندارد Python) برای **سوییچ خودکار به اکانت پشتیبان Windscribe** از طریق `windscribe-cli`.

> *Unofficial community tool — not affiliated with Windscribe.*

## امکانات
- **بررسی خودکار حجم اکانت:** وقتی مصرف به **`95%` یا بیشتر** برسد، خودکار به اکانت بعدی در `accounts.txt` سوییچ می‌کند.
- **تشخیص خطای اکانت و لاگ‌اوت:** در صورت خطای اکانت، لاگ‌اوت یا `You are out of data` سوییچ می‌کند؛ اما روی قطعی اینترنت (`Internet: Unavailable`) یا خطاهای `SSL / No API connectivity` سوییچ اشتباه انجام نمی‌دهد.
- **عدم باز کردن Windscribe بسته:** اگر خودت `Windscribe.exe` را بسته باشی، بی‌صدا رد می‌شود و اپ را باز نمی‌کند.
- **هشدار CAPTCHA:** اگر هنگام لاگین پازل CAPTCHA ظاهر شود (که نیاز به حل دستی دارد)، بعد از ۱۲ ثانیه با نوتیفیکیشن ویندوز خبرت می‌کند و تا ۹۰ ثانیه منتظر می‌ماند تا بعد از حل دستی، اتصال مجدد را خودش کامل کند.
- **کاملاً Portable:** همه فایل‌ها (`accounts.txt`، `settings.json`، `state.json`، `switcher.log`) داخل همین پوشه هستند.

## راه‌اندازی (فقط ۲ قدم)

1. فایل `accounts.txt` را کنار پروژه بسازید (یا از `accounts.example.txt` کپی بگیرید) و اکانت‌ها را به ترتیب اولویت وارد کنید:
   ```text
   username1:password1
   username2:password2
   ```
   *(خط‌های شروع‌شده با `#` نادیده گرفته می‌شوند؛ برای غیرفعال کردن موقت یک اکانت کافی است اولش `#` بگذارید.)*

2. زمان‌بندی بی‌صدا (هر ۱ دقیقه با `pythonw.exe`) را فعال کنید:
   ```powershell
   cd windscribe-switcher
   .\ws-switcher.cmd install-task
   ```

## تنظیمات (`settings.json`)
تنظیمات ساده و قابل ویرایش کنار پروژه هستند:
- `threshold_percent`: آستانه مصرف برای سوییچ (پیش‌فرض `95`)
- `protocol`: پروتکل و پورت اتصال مجدد (پیش‌فرض `"ikev2:500"`)
- `location`: لوکیشن مقصد بعد از سوییچ (پیش‌فرض `"best"`)
- `preserve_location`: اگر `true` باشد ابتدا سعی می‌کند به همان لوکیشن قبل از سوییچ وصل شود و در صورت خطا سراغ `location` می‌رود؛ اگر `false` باشد همیشه مستقیم به `location` وصل می‌شود.
- `interval_minutes`: بازه چک Task Scheduler (پیش‌فرض `1`)
- `notifications`: فعال/غیرفعال بودن نوتیفیکیشن ویندوز (`true`)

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

*(توجه: سرورهایی که در لیست کنارشان `(Pro)` درج شده روی اکانت Free در دسترس نیستند.)*
برای دیدن لیست کامل سرورها:
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

## دستورهای CLI

| دستور | کاربرد |
|---|---|
| `.\ws-switcher.cmd status` | نمایش وضعیت زنده Windscribe، لیست اکانت‌ها، حجم باقی‌مانده و Task |
| `.\ws-switcher.cmd check [--dry-run]` | اجرای یک‌باره بررسی (یا شبیه‌سازی با `--dry-run`) |
| `.\ws-switcher.cmd switch [username]` | سوییچ دستی به اکانت بعدی یا یک یوزرنیم مشخص |
| `.\ws-switcher.cmd set-active <username>` | هماهنگ‌سازی نام اکانت فعال اگر دستی در اپ سوییچ کردید |
| `.\ws-switcher.cmd logs [--lines 40]` | مشاهده آخرین خط‌های لاگ (`switcher.log`) |
| `.\ws-switcher.cmd install-task` | نصب/به‌روزرسانی Task در Windows Task Scheduler |
| `.\ws-switcher.cmd uninstall-task` | حذف Task از Windows Task Scheduler |
| `.\ws-switcher.cmd test-notify` | تست نمایش نوتیفیکیشن ویندوز |
