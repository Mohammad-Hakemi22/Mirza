# Portable Linux build · میرزا

From the repository root, run `make portable` on Linux x86-64 with current stable Rust and Cargo, GCC with static libc, Python 3.14+, Bash, GNU Make, Git, gzip, curl, bsdtar, pkg-config, binutils and glib-compile-schemas. The build verifies each download against [debian.lock](debian.lock), compiles an audio-only FFmpeg and stages a private GTK runtime. The output is `dist/Mirza-x86_64` and its SHA-256 checksum.

Run `make test-portable` with the [native test dependencies](../CONTRIBUTING.md#test-changes), X11, XTest, xkbcomp, bubblewrap and the freedesktop speech samples. The checks exercise a private X server, GNOME settings in a temporary store, a simulated portal and a minimal filesystem. Check the [distribution requirements](../CONTRIBUTING.md#distribution) before sharing a build.

## ساخت فایل مستقل میرزا برای لینوکس

خروجی `dist/Mirza-x86_64` یک فایل اجرایی ELF با راه‌انداز استاتیک است. برای اجرا به FUSE، دسترسی ریشه، پایتون سیستم یا اینترنت احتیاج ندارد. فایل با دو بار کلیک یا اجرای مستقیم، تنظیمات را باز می‌کند. گزینهٔ `--toggle` ضبط را شروع یا تمام می‌کند.

## ساخت

روی Linux x86-64 از Rust با پشتیبانی از ویرایش ۲۰۲۴، Cargo، GCC و کتابخانهٔ استاتیک libc، Python 3.14، Bash، GNU Make، Git، gzip، curl، bsdtar، pkg-config، binutils و glib-compile-schemas استفاده کنید. وابستگی‌ها در پوشهٔ ساخت دریافت می‌شوند. برای ساخت دوباره با همان کش، نیازی به دریافت مجدد نیست.

```sh
./portable/build.sh
(cd dist && sha256sum -c Mirza-x86_64.sha256)
```

- بسته‌های زمان اجرا از بخش main در فهرست امضاشدهٔ Debian Bookworm برای amd64 در ۱۱ ژوئیهٔ ۲۰۲۶ انتخاب شده‌اند. فایل `debian.lock` مسیرها و SHA-256 آن‌ها را ثبت می‌کند. بسته‌های توسعه، Xvfb و ابزارهای آزمون فقط در محل ساخت استفاده می‌شوند.
- `media.sh` از سورس FFmpeg یک نسخهٔ مخصوص رمزگشایی فایل‌های صوتی محلی می‌سازد. شبکه و بیشتر قابلیت‌های ویدئویی غیرفعال‌اند. این نسخه همهٔ فرمت‌های یک نصب کامل FFmpeg را پوشش نمی‌دهد.
- `stage.py` وابستگی‌های اجرایی را از مسیر مجزای Debian جمع می‌کند. کتابخانه‌های GTK، ابزارهای صدا، Python، مدل‌ها، فونت‌ها و مجوزها در بسته قرار می‌گیرند. `pack.py` تمام فایل‌ها را با Zstandard فشرده می‌کند. راه‌انداز Rust هر نسخه را یک بار در پوشهٔ خصوصی زیر `$XDG_CACHE_HOME/mirza/runtime` استخراج می‌کند. در نبود این متغیر مسیر پیش‌فرض `~/.cache/mirza/runtime` است.
- برای حذف کش پس از بستن کامل برنامه، پوشهٔ runtime را پاک کنید. این کار تنظیمات شخصی و تاریخچه را پاک نمی‌کند. در صورت منع اجرای فایل در پوشهٔ کش، `XDG_CACHE_HOME` را به مسیر خصوصی قابل اجرا تغییر دهید.
- برای انتشار عمومی، شرایط مجوزها و دسترسی به سورس متناظر میرزا، TinyASR، FFmpeg و وابستگی‌های بازتوزیع‌شده را رعایت کنید. به‌روزرسانی کتابخانه‌های بسته به ساخت یک خروجی جدید نیاز دارد.

## آزمون

```sh
MIRZA_PORTABLE=1 MIRZA_BIN="$PWD/dist/Mirza-x86_64" ./tests/run.sh
MIRZA_PORTABLE=1 ./tests/panel.sh
./tests/desktops.sh
./tests/minimal.sh /usr/share/sounds/freedesktop/stereo/audio-channel-front-left.oga
```

آزمون پنل از Broadway و D-Bus خصوصی استفاده می‌کند. برای آزمون دسکتاپ، ابزارهای xkbcomp، X11 و XTest، PyGObject و D-Bus روی سیستم ساخت لازم‌اند. ورودی ضبط و پورتال شبیه‌سازی می‌شوند و Xvfb از پوشهٔ ساخت اجرا می‌شود. آزمون حداقلی با bubblewrap فقط فایل اجرایی، یک نمونهٔ صوتی، پوستهٔ سیستم و کتابخانه‌های لازم همان پوسته را در اختیار برنامه می‌گذارد.
