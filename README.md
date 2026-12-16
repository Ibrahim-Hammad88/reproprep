<p align="center"><img src="clipkit.ico" width="96" alt="ClipKit icon"></p>

<h1 align="center">ClipKit</h1>
<p align="center">Free Windows toolkit for bug evidence: convert recordings, rename screenshots, trim clips, make GIFs and send files from your phone with a QR code.</p>
<p align="center"><a href="#العربية">العربية</a></p>

---

## Features

| | |
|---|---|
| **Video Converter** | Turns `.MOV`, `.WEBM` and `.MKV` into `.MP4`, and iPhone `.HEIC` photos into `.JPG`. Can watch a folder (for example Downloads) and convert new files the moment they finish downloading. |
| **File Renamer** | Gives screenshots and recordings tidy numbered names in date order (`00001.png`, `Vid 001.mp4`…). Shows a preview first and can undo the last rename. |
| **Trim & GIF** | Cut out the part of a video that shows the bug, turn it into an animated GIF, or shrink a large video to fit Jira and email attachment limits. |
| **Phone Upload** | Scan a QR code with an iPhone or Android phone, pick photos or videos and they arrive on the PC. No cable, email, Bluetooth or app to install. Files travel only over your Wi-Fi. |
| **English and Arabic** | Switch the whole app between English and Arabic (right-to-left) at any time. A built-in Guide explains every feature. |

It also runs quietly next to the clock, can start with Windows, and shows a notification when a file is ready.

## Download

Get **ClipKit.exe** from the [Releases](../../releases) page and run it. No installation is needed.

Windows may show "Windows protected your PC" because the app isn't code-signed. Click **More info → Run anyway**.
The first time you use Phone Upload, Windows may ask about network access: allow it on **private networks**.

## Run from source

Requires Windows 10/11, Python 3.11 or newer, and [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) at `C:\ffmpeg\bin\ffmpeg.exe` (or on your PATH).

```powershell
pip install -r requirements.txt
python clipkit.py
```

## Build the .exe

```powershell
pip install pyinstaller
python -m PyInstaller clipkit.spec
```

The result is `dist\ClipKit.exe`, with FFmpeg bundled inside.

## Translations

All text lives in [`clipkit_lang.py`](clipkit_lang.py) as English/Arabic pairs. Corrections are welcome.

## Licence

ClipKit is free software under the [MIT licence](LICENSE). The ready-made `ClipKit.exe` bundles FFmpeg and other open-source components; see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

---

<div dir="rtl" align="right">

## العربية

**ClipKit** أداة مجانية لنظام Windows لتجهيز أدلة الأخطاء: تحويل التسجيلات، وإعادة تسمية لقطات الشاشة، وقص المقاطع، وإنشاء صور GIF، وإرسال الملفات من الهاتف عبر رمز QR.

### المزايا

- **محوّل الفيديو:** يحوّل ملفات MOV و WEBM و MKV إلى MP4، وصور HEIC من الآيفون إلى JPG. ويمكنه مراقبة مجلد (مثل مجلد التنزيلات) وتحويل الملفات الجديدة فور اكتمال تنزيلها.
- **إعادة تسمية الملفات:** يمنح لقطات الشاشة والتسجيلات أسماءً مرقّمة ومرتبة حسب التاريخ، مع معاينة قبل التنفيذ وإمكانية التراجع.
- **القص وصور GIF:** اقتطع الجزء الذي يُظهر الخطأ، أو حوّله إلى صورة GIF متحركة، أو صغّر حجم الفيديو ليناسب حدود المرفقات في Jira والبريد الإلكتروني.
- **الرفع من الهاتف:** امسح رمز QR بهاتف آيفون أو أندرويد، واختر الصور أو الفيديوهات، فتصل إلى الكمبيوتر دون كابل أو بريد أو بلوتوث أو تثبيت تطبيق. تنتقل الملفات عبر شبكة Wi-Fi فقط.
- **العربية والإنجليزية:** بدّل لغة التطبيق بالكامل بين العربية والإنجليزية في أي وقت، مع دليل استخدام مدمج يشرح كل ميزة.

### التنزيل

نزّل **ClipKit.exe** من صفحة [Releases](../../releases) وشغّله مباشرة دون تثبيت.

قد يظهر تنبيه «Windows protected your PC» لأن التطبيق غير موقّع رقمياً، اضغط **More info** ثم **Run anyway**.
عند استخدام «الرفع من الهاتف» لأول مرة، اسمح للتطبيق بالوصول إلى **الشبكات الخاصة**.

### الترخيص

ClipKit برنامج مجاني بموجب [ترخيص MIT](LICENSE).

</div>
