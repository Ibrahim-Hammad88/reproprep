<p align="center"><img src="store/Assets/Square150x150Logo.scale-200.png" width="110" alt="ReproPrep icon"></p>

<h1 align="center">ReproPrep</h1>
<p align="center">Free Windows toolkit for QA bug evidence: convert recordings, rename screenshots, trim clips, make GIFs and send files from your phone with a QR code.</p>
<p align="center"><a href="#العربية">العربية</a> · <a href="PRIVACY.md">Privacy policy</a> · <a href="../../releases/latest">Download</a></p>

<p align="center"><img src="store/Screenshots/en_4_phone.png" width="760" alt="ReproPrep phone upload screen"></p>

---

## Features

| | |
|---|---|
| **Phone Upload** | Scan a QR code with an iPhone or Android phone, pick photos or videos and they arrive on the PC. No cable, email, Bluetooth or app to install. Files travel only over your Wi-Fi. |
| **Video Converter** | Turns `.MOV`, `.WEBM` and `.MKV` into `.MP4`, and iPhone `.HEIC` photos into `.JPG`. Can watch a folder (for example Downloads) and convert new files the moment they finish downloading. |
| **File Renamer** | Gives screenshots and recordings tidy numbered names in date order (`00001.png`, `Vid 001.mp4`…). Shows a preview first and can undo the last rename. |
| **Trim & GIF** | Cut out the part of a video that shows the bug, turn it into an animated GIF, or shrink a large video to fit Jira and email attachment limits. |
| **English and Arabic** | Switch the whole app between English and Arabic (right-to-left) at any time. A built-in Guide explains every feature. |

It also runs quietly next to the clock, can start with Windows, and shows a notification when a file is ready.
No account, no tracking, no cloud: see the [privacy policy](PRIVACY.md).

<p align="center"><img src="store/Screenshots/en_2_rename.png" width="49%" alt="File renamer preview"> <img src="store/Screenshots/ar_5_guide.png" width="49%" alt="Arabic guide"></p>

## Download

Get **ReproPrep.exe** from the [Releases](../../releases/latest) page and run it. No installation is needed.

Windows may show "Windows protected your PC" because the app isn't code-signed. Click **More info → Run anyway**.
The first time you use Phone Upload, Windows may ask about network access: allow it so your phone can reach the PC.

ReproPrep was previously called **ClipKit** (and before that Konverta). Settings carry over automatically.

## Run from source

Requires Windows 10/11, Python 3.11 or newer, and [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) at `C:\ffmpeg\bin\ffmpeg.exe` (or on your PATH).

```powershell
pip install -r requirements.txt
python reproprep.py
```

## Build

```powershell
pip install pyinstaller
python -m PyInstaller reproprep.spec          # → dist\ReproPrep.exe (single file, FFmpeg inside)
```

Microsoft Store package (MSIX): see [store/README.md](store/README.md).

## Translations

All text lives in [`reproprep_lang.py`](reproprep_lang.py) as English/Arabic pairs. Corrections are welcome.

## Licence

ReproPrep is free software under the [MIT licence](LICENSE). The ready-made `ReproPrep.exe` bundles FFmpeg and other open-source components; see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

---

<div dir="rtl" align="right">

## العربية

**ReproPrep** أداة مجانية لنظام Windows لتجهيز أدلة الأخطاء لفرق ضمان الجودة: تحويل التسجيلات، وإعادة تسمية لقطات الشاشة، وقص المقاطع، وإنشاء صور GIF، وإرسال الملفات من الهاتف عبر رمز QR.

### المزايا

- **الرفع من الهاتف:** امسح رمز QR بهاتف آيفون أو أندرويد، واختر الصور أو الفيديوهات، فتصل إلى الكمبيوتر دون كابل أو بريد أو بلوتوث أو تثبيت تطبيق. تنتقل الملفات عبر شبكة Wi-Fi فقط.
- **محوّل الفيديو:** يحوّل ملفات MOV و WEBM و MKV إلى MP4، وصور HEIC من الآيفون إلى JPG، ويمكنه مراقبة مجلد وتحويل الملفات الجديدة تلقائياً.
- **إعادة تسمية الملفات:** أسماء مرقّمة ومرتبة حسب التاريخ، مع معاينة قبل التنفيذ وإمكانية التراجع.
- **القص وصور GIF:** اقتطع الجزء الذي يُظهر الخطأ، أو حوّله إلى صورة GIF، أو صغّر الفيديو ليناسب حدود المرفقات.
- **العربية والإنجليزية:** بدّل لغة التطبيق بالكامل في أي وقت، مع دليل استخدام مدمج.

لا حساب ولا تتبّع ولا سحابة. راجع [سياسة الخصوصية](PRIVACY.md).

### التنزيل

نزّل **ReproPrep.exe** من صفحة [Releases](../../releases/latest) وشغّله مباشرة دون تثبيت.
قد يظهر تنبيه «Windows protected your PC» لأن التطبيق غير موقّع رقمياً، اضغط **More info** ثم **Run anyway**.

### الترخيص

ReproPrep برنامج مجاني بموجب [ترخيص MIT](LICENSE).

</div>
