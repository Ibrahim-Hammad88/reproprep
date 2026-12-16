"""ReproPrep's English and Arabic text. Every string the user sees lives here as (English, Arabic)."""
import re

_lang = {"code": "en"}

def set_language(code):
    _lang["code"] = "ar" if code == "ar" else "en"

def language():
    return _lang["code"]

def is_rtl():
    return _lang["code"] == "ar"

def T(key, **kw):
    pair = STRINGS.get(key)
    if pair is None:
        return key
    s = pair[1] if _lang["code"] == "ar" else pair[0]
    return s.format(**kw) if kw else s

# ── Right-to-left display ────────────────────────────────────────────────────
# Windows draws every Tk label as a left-to-right paragraph, so in Arabic text that
# contains English words, numbers or punctuation those pieces end up in the wrong
# place ("1." at the far left, «quotes» flipped, ".MOV" shown as "MOV.").
# Wrapping each Arabic line in invisible Unicode direction marks fixes the order.
RLE, LRE, PDF = "‫", "‪", "‬"
_ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
_DOT_WORD = re.compile(r"(?<![\w.])\.[A-Za-z0-9]+")        # .MOV, .MP4 … keep the dot in front

def bidi(s):
    """Text ready to display: Arabic lines get right-to-left marks; anything else is unchanged."""
    if not isinstance(s, str) or _lang["code"] != "ar" or not _ARABIC.search(s) \
            or RLE in s or PDF in s:
        return s
    lines = []
    for line in s.split("\n"):
        if _ARABIC.search(line):
            line = RLE + _DOT_WORD.sub(lambda m: LRE + m.group(0) + PDF, line) + PDF
        lines.append(line)
    return "\n".join(lines)

def G(entry):
    """Pick the current language out of a {'en': ..., 'ar': ...} guide entry."""
    return entry["ar"] if _lang["code"] == "ar" else entry["en"]

STRINGS = {
    # ── General ──
    "tools_hdr":      ("TOOLS", "الأدوات"),
    "version":        ("Version {v}", "الإصدار {v}"),
    "drop_anywhere":  ("Drop files anywhere on the window", "أفلت الملفات في أي مكان على النافذة"),
    "made_with":      ("Made with ❤ for bug reporters", "صُنع بـ ❤ لمُبلّغي الأخطاء"),
    "lang_switch":    ("العربية", "English"),
    "browse":         ("Browse", "استعراض"),
    "clear":          ("Clear", "مسح"),
    "activity":       ("ACTIVITY", "سجل النشاط"),
    "idle":           ("Idle", "متوقف"),
    "stopped":        ("Stopped.", "تم الإيقاف."),
    "folder_not_found": ("Folder not found: {folder}", "المجلد غير موجود: {folder}"),
    "watching_log":   ("Watching: {folder}", "بدأت مراقبة: {folder}"),
    "btn_stop":       ("■  Stop", "■  إيقاف"),
    "btn_cancel":     ("Cancel", "إلغاء"),
    "auto_sub":       ("Starts watching now and every time ReproPrep opens",
                       "تبدأ المراقبة الآن وفي كل مرة يُفتح فيها ReproPrep"),
    "ft_recordings":  ("Recordings & photos", "التسجيلات والصور"),
    "ft_videos":      ("Videos", "مقاطع الفيديو"),
    "ft_all":         ("All files", "كل الملفات"),
    "mb":             ("MB", "ميجابايت"),
    "px":             ("px", "بكسل"),
    "unknown_error":  ("unknown error", "خطأ غير معروف"),
    "notif_open":     ("Open folder", "فتح المجلد"),
    "tray_show":      ("Show ReproPrep", "إظهار ReproPrep"),
    "tray_quit":      ("Quit", "إنهاء"),
    "tray_hint":      ("Still running in the tray. Right-click the icon to quit.",
                       "ما زال ReproPrep يعمل بجانب الساعة. انقر بزر الماوس الأيمن على الأيقونة لإنهائه."),
    "already_running": ("{app} is already running.\nLook for its icon next to the clock.",
                        "{app} قيد التشغيل بالفعل.\nابحث عن أيقونته بجانب الساعة."),

    # ── Work done in the background ──
    "orig_recycled":  ("Original moved to Recycle Bin: {name}", "نُقل الملف الأصلي إلى سلة المحذوفات: {name}"),
    "orig_recycle_fail": ("Couldn't recycle {name}; kept it", "تعذّر نقل {name} إلى سلة المحذوفات، فتم الاحتفاظ به"),
    "orig_deleted":   ("Original deleted: {name}", "حُذف الملف الأصلي: {name}"),
    "orig_remove_fail": ("Couldn't remove {name}: {err}", "تعذّر حذف {name}: {err}"),
    "ffmpeg_missing": ("FFmpeg not found: {path}", "لم يتم العثور على FFmpeg: {path}"),
    "bad_time":       ("Can't read time '{text}'. Use seconds or mm:ss",
                       "لا يمكن قراءة الوقت '{text}'. استخدم الثواني أو صيغة mm:ss"),
    "failed":         ("Failed: {name}", "فشلت العملية: {name}"),
    "failed_err":     ("Failed: {name} ({err})", "فشلت العملية: {name} ({err})"),
    "shrunk":         ("Shrunk {a:.1f} MB → {b:.1f} MB", "تم تصغير الحجم من {a:.1f} إلى {b:.1f} ميجابايت"),
    "shrink_fail":    ("Couldn't shrink the video; kept full size", "تعذّر تصغير الفيديو، فتم الإبقاء على حجمه الكامل"),
    "skip_exists":    ("Skipped {src}: {dst} already exists", "تم تخطي {src}: الاسم {dst} موجود مسبقاً"),
    "rename_fail":    ("Couldn't rename {name}: {err}", "تعذّرت إعادة تسمية {name}: {err}"),
    "renamed_n":      ("Done — {n} file(s) renamed.", "تم — أُعيدت تسمية {n} ملف."),
    "nothing_to_rename": ("No files needed renaming.", "لا توجد ملفات تحتاج إلى إعادة تسمية."),
    "nothing_to_undo": ("Nothing to undo.", "لا يوجد ما يمكن التراجع عنه."),
    "restore_fail":   ("Couldn't restore {name}: {err}", "تعذّرت استعادة {name}: {err}"),
    "undo_skipped":   ("Skipped {name} (moved or name taken)", "تم تخطي {name} (نُقل أو أن الاسم مستخدم)"),
    "undo_done":      ("Undo finished — {n} file(s) restored.", "اكتمل التراجع — استُعيد {n} ملف."),

    # ── Video Converter ──
    "nav_video":      ("Video Converter", "محوّل الفيديو"),
    "v_sub":          ("Turns recordings into .MP4 and iPhone photos into .JPG",
                       "يحوّل التسجيلات إلى MP4 وصور الآيفون إلى JPG"),
    "v_watch_folder": ("WATCH FOLDER", "المجلد المراقَب"),
    "v_save_to":      ("SAVE CONVERTED FILES TO", "حفظ الملفات المحوّلة في"),
    "v_save_hint":    ("Leave empty to save next to the original. Pick a folder (for example "
                       "Documents\\Bug Reports) to keep Downloads empty.",
                       "اتركه فارغاً للحفظ بجانب الملف الأصلي، أو اختر مجلداً آخر ليبقى مجلد التنزيلات فارغاً."),
    "v_auto":         ("Auto-convert on file arrival", "التحويل التلقائي عند وصول الملفات"),
    "btn_start":      ("▶  Start Watching", "▶  ابدأ المراقبة"),
    "btn_convert_files": ("Convert Files…", "تحويل ملفات…"),
    "heic_missing":   ("HEIC support isn't available in this build.", "دعم صيغة HEIC غير متاح في هذا الإصدار."),
    "v_ready":        ("Ready — press Start, enable auto-convert, or drop files here.",
                       "جاهز — اضغط «ابدأ المراقبة»، أو فعّل التحويل التلقائي، أو أفلت الملفات هنا."),
    "v_status_watching": ("Watching — converts the moment a file finishes arriving",
                          "قيد المراقبة — يتم التحويل فور اكتمال وصول الملف"),
    "found":          ("Found: {name}", "تم العثور على: {name}"),
    "queued":         ("Queued: {name}", "في قائمة الانتظار: {name}"),
    "cant_convert":   ("Can't convert {name} (not a .mov/.webm/.mkv/.heic)",
                       "لا يمكن تحويل {name} (ليس بصيغة mov أو webm أو mkv أو heic)"),
    "converting":     ("Converting: {name}…", "جارٍ التحويل: {name}…"),
    "converted":      ("Converted: {name}", "تم التحويل: {name}"),
    "n_converted":    ("Converted", "تم التحويل"),

    # ── File Renamer ──
    "nav_rename":     ("File Renamer", "إعادة تسمية الملفات"),
    "r_sub":          ("Renames images (00001…) and videos (Vid 001…) in date order",
                       "يعيد تسمية الصور (00001…) والفيديوهات (Vid 001…) حسب ترتيب التاريخ"),
    "r_target":       ("TARGET FOLDER", "المجلد المستهدف"),
    "r_move_to":      ("MOVE RENAMED FILES TO", "نقل الملفات بعد إعادة تسميتها إلى"),
    "r_hint":         ("Leave empty to rename in place. With a folder, numbering continues after "
                       "the highest number already there.",
                       "اتركه فارغاً لإعادة التسمية في المكان نفسه. عند اختيار مجلد، يستمر الترقيم بعد أعلى رقم موجود فيه."),
    "r_auto":         ("Auto-rename on file arrival", "إعادة التسمية تلقائياً عند وصول الملفات"),
    "r_only_new":     ("Only rename new files while watching", "إعادة تسمية الملفات الجديدة فقط أثناء المراقبة"),
    "r_only_new_sub": ("Leaves files that were already in the folder untouched",
                       "لا يغيّر الملفات الموجودة مسبقاً في المجلد"),
    "btn_rename_now": ("Rename Now…", "إعادة التسمية الآن…"),
    "btn_undo":       ("Undo Last", "تراجع عن الأخيرة"),
    "btn_watch":      ("▶  Watch", "▶  مراقبة"),
    "btn_rename":     ("Rename", "إعادة التسمية"),
    "r_ready":        ("Ready — Rename Now shows a preview first. Drop files here to rename just those.",
                       "جاهز — يعرض زر «إعادة التسمية الآن» معاينة أولاً. أفلت ملفات هنا لإعادة تسميتها هي فقط."),
    "prev_n":         ("{n} file(s) will be renamed", "ستتم إعادة تسمية {n} ملف"),
    "prev_same":      ("Renamed in the same folder. You can undo this afterwards.",
                       "ستتم إعادة التسمية في المجلد نفسه، ويمكنك التراجع عن ذلك لاحقاً."),
    "prev_moved":     ("Renamed and moved to {dest}. You can undo this afterwards.",
                       "ستتم إعادة التسمية والنقل إلى {dest}، ويمكنك التراجع عن ذلك لاحقاً."),
    "prev_title":     ("Rename preview", "معاينة إعادة التسمية"),
    "prev_title_drop": ("Rename dropped files", "إعادة تسمية الملفات المُفلتة"),
    "drop_none":      ("None of the dropped files are images or videos.", "لا يوجد بين الملفات المُفلتة صور أو مقاطع فيديو."),
    "undo_title":     ("Undo last rename", "التراجع عن آخر إعادة تسمية"),
    "undo_q":         ("Put back the original names of {n} file(s) renamed at {time}?",
                       "هل تريد إرجاع الأسماء الأصلية لـ {n} ملف أُعيدت تسميتها في {time}؟"),
    "r_status_watching": ("Watching for new files", "قيد المراقبة بحثاً عن ملفات جديدة"),
    "r_batch":        ("{n} new file(s) detected — renaming…", "تم اكتشاف {n} ملف جديد — جارٍ إعادة التسمية…"),
    "n_renamed":      ("Renamed", "تمت إعادة التسمية"),
    "n_renamed_msg":  ("{n} file(s) renamed", "أُعيدت تسمية {n} ملف"),

    # ── Trim & GIF ──
    "nav_tools":      ("Trim & GIF", "القص وصور GIF"),
    "t_sub":          ("Cut a clip, make a GIF, or shrink a video for Jira and email",
                       "اقتطع مقطعاً، أو اصنع صورة GIF، أو صغّر الفيديو لإرفاقه في Jira والبريد"),
    "t_video":        ("VIDEO", "الفيديو"),
    "t_hint":         ("Browse for a video, or drop one on this page. Results go to the Video Converter's "
                       "save folder, or next to the video if that's empty.",
                       "اختر فيديو أو أفلته على هذه الصفحة. تُحفظ النتائج في مجلد الحفظ الخاص بمحوّل الفيديو، "
                       "أو بجانب الفيديو إن كان فارغاً."),
    "t_clip":         ("CLIP  ·  OPTIONAL", "المقطع  ·  اختياري"),
    "t_start":        ("Start", "البداية"),
    "t_end":          ("End", "النهاية"),
    "t_gw":           ("GIF width", "عرض GIF"),
    "t_gf":           ("GIF fps", "إطارات/ثانية"),
    "t_times_hint":   ("Times as seconds or mm:ss, e.g. 0:05 to 0:20. Leave empty to use the whole video.",
                       "أدخل الوقت بالثواني أو بصيغة mm:ss، مثل 0:05 إلى 0:20. اتركه فارغاً لاستخدام الفيديو كاملاً."),
    "btn_trim":       ("✂  Trim to MP4", "✂  قص إلى MP4"),
    "btn_gif":        ("Make GIF", "إنشاء GIF"),
    "btn_shrink":     ("Shrink", "تصغير الحجم"),
    "t_target":       ("Shrink targets {mb} MB (change it in Settings).",
                       "حجم التصغير المستهدف {mb} ميجابايت (يمكن تغييره من الإعدادات)."),
    "t_pick_first":   ("Pick a video first.", "اختر فيديو أولاً."),
    "t_whole":        ("GIF width and fps must be whole numbers.", "يجب أن يكون عرض GIF وعدد الإطارات أرقاماً صحيحة."),
    "t_end_after":    ("End must be after start.", "يجب أن تكون النهاية بعد البداية."),
    "t_trimming":     ("Trimming: {name}…", "جارٍ القص: {name}…"),
    "t_gifing":       ("Making GIF: {name}…", "جارٍ إنشاء GIF: {name}…"),
    "t_shrinking":    ("Shrinking: {name}…", "جارٍ تصغير الحجم: {name}…"),
    "t_saved":        ("Saved: {name} ({mb:.1f} MB)", "تم الحفظ: {name} ({mb:.1f} ميجابايت)"),
    "t_failed":       ("Failed: {err}", "فشلت العملية: {err}"),
    "t_loaded":       ("Loaded: {name}", "تم تحميل: {name}"),
    "n_done":         ("Done", "تم"),

    # ── Phone Upload ──
    "nav_phone":      ("Phone Upload", "الرفع من الهاتف"),
    "p_sub":          ("Send screenshots and recordings from your phone. No cables, email or Bluetooth",
                       "أرسل لقطات الشاشة والتسجيلات من هاتفك، دون كابلات أو بريد إلكتروني أو بلوتوث"),
    "p_scan":         ("Scan with your phone", "امسح الرمز بهاتفك"),
    "p_step1":        ("1.  Join the same Wi-Fi as this PC", "1.  اتصل بشبكة Wi-Fi نفسها التي يتصل بها هذا الكمبيوتر"),
    "p_step2":        ("2.  Scan the code with the camera", "2.  امسح الرمز بكاميرا الهاتف"),
    "p_step3":        ("3.  Pick photos or videos, tap Upload", "3.  اختر الصور أو الفيديوهات ثم اضغط «رفع»"),
    "p_save_to":      ("SAVE PHONE UPLOADS TO", "حفظ الملفات المرفوعة من الهاتف في"),
    "p_hint":         ("Uploads only go to this folder on your PC, over your Wi-Fi. Nothing is sent to the "
                       "internet. If Windows asks about network access the first time, allow it on private networks.",
                       "تصل الملفات إلى هذا المجلد على جهازك فقط عبر شبكة Wi-Fi، ولا يُرسل أي شيء إلى الإنترنت. "
                       "إذا سألك Windows عن الوصول إلى الشبكة في المرة الأولى، فاسمح به على الشبكات الخاصة."),
    "p_toggle":       ("Phone upload", "الرفع من الهاتف"),
    "p_toggle_sub":   ("Lets phones on your Wi-Fi send files with the QR code",
                       "يتيح للهواتف المتصلة بشبكتك إرسال الملفات عبر رمز QR"),
    "p_convert":      ("Convert iPhone formats after upload", "تحويل صيغ الآيفون بعد الرفع"),
    "p_convert_sub":  (".MOV becomes .MP4 and .HEIC becomes .JPG, in the same folder",
                       "يتحوّل MOV إلى MP4 و HEIC إلى JPG في المجلد نفسه"),
    "btn_open_folder": ("Open Folder", "فتح المجلد"),
    "btn_new_qr":     ("New QR Code", "رمز QR جديد"),
    "p_start_fail":   ("Couldn't start phone upload: {err}", "تعذّر تشغيل الرفع من الهاتف: {err}"),
    "p_on":           ("Phone upload is on. Scan the QR code to send files.",
                       "الرفع من الهاتف مفعّل. امسح رمز QR لإرسال الملفات."),
    "p_off_log":      ("Phone upload is off.", "تم إيقاف الرفع من الهاتف."),
    "p_new_qr_log":   ("New QR code made. The old one no longer works.", "تم إنشاء رمز QR جديد، ولم يعد الرمز القديم يعمل."),
    "p_off_qr":       ("Phone upload is off", "الرفع من الهاتف متوقف"),
    "p_off_status":   ("Off. Turn on Phone upload below", "متوقف. فعّل «الرفع من الهاتف» بالأسفل"),
    "p_no_qr":        ("QR codes aren't available in this build. Type the link on the phone.",
                       "رموز QR غير متاحة في هذا الإصدار. اكتب الرابط في الهاتف."),
    "p_or_type":      ("Or type this on the phone:", "أو اكتب هذا الرابط في الهاتف:"),
    "p_network":      ("Network", "الشبكة"),
    "p_ready":        ("Ready. Waiting for files on {ip}", "جاهز. بانتظار الملفات على {ip}"),
    "p_received":     ("Received from phone: {name} ({mb:.1f} MB)", "تم الاستلام من الهاتف: {name} ({mb:.1f} ميجابايت)"),
    "n_received":     ("Received from phone", "تم الاستلام من الهاتف"),

    # ── The page the phone opens ──
    "w_title":        ("Send to your PC", "أرسل إلى الكمبيوتر"),
    "w_intro":        ("Pick screenshots or screen recordings. They go straight to ReproPrep on your computer over Wi-Fi.",
                       "اختر لقطات الشاشة أو تسجيلات الشاشة، وستصل مباشرة إلى ReproPrep على جهاز الكمبيوتر عبر شبكة Wi-Fi."),
    "w_pick":         ("Tap to choose photos or videos", "اضغط لاختيار الصور أو الفيديوهات"),
    "w_pick_sub":     ("You can pick several at once", "يمكنك اختيار عدة ملفات معاً"),
    "w_upload":       ("Upload", "رفع"),
    "w_upload_n":     ("Upload {n} files", "رفع {n} ملفات"),
    "w_ready":        ("ready", "جاهز"),
    "w_sending":      ("Sending… {a} of {b}", "جارٍ الإرسال… {a} من {b}"),
    "w_sent":         ("✓ Sent to PC", "✓ تم الإرسال إلى الكمبيوتر"),
    "w_failed":       ("Failed: ", "فشل: "),
    "w_lost":         ("Failed: lost connection to the PC. Is ReproPrep still open?",
                       "فشل: انقطع الاتصال بالكمبيوتر. هل ما زال ReproPrep مفتوحاً؟"),
    "w_uploading":    ("Uploading…", "جارٍ الرفع…"),
    "w_done":         ("Done — pick more above", "تم — يمكنك اختيار المزيد بالأعلى"),
    "srv_expired":    ("This link has expired. Scan the QR code in ReproPrep again.",
                       "انتهت صلاحية هذا الرابط. امسح رمز QR في ReproPrep مرة أخرى."),
    "srv_too_big":    ("File is empty or bigger than 4 GB.", "الملف فارغ أو أكبر من 4 جيجابايت."),
    "srv_interrupted": ("Upload was interrupted.", "انقطع الرفع قبل اكتماله."),
    "srv_save_fail":  ("The PC couldn't save the file: {err}", "تعذّر على الكمبيوتر حفظ الملف: {err}"),

    # ── Settings ──
    "nav_settings":   ("Settings", "الإعدادات"),
    "s_sub":          ("Changes are saved automatically", "تُحفظ التغييرات تلقائياً"),
    "s_language":     ("LANGUAGE", "اللغة"),
    "s_orig":         ("AFTER CONVERTING, THE ORIGINAL FILE IS", "بعد التحويل، الملف الأصلي"),
    "s_recycle":      ("Moved to Recycle Bin", "يُنقل إلى سلة المحذوفات"),
    "s_keep":         ("Kept", "يُحتفظ به"),
    "s_delete":       ("Deleted permanently", "يُحذف نهائياً"),
    "s_formats":      ("FILE TYPES TO CONVERT AUTOMATICALLY", "أنواع الملفات التي تُحوَّل تلقائياً"),
    "s_heic":         (".HEIC photos", "صور HEIC"),
    "s_formats_hint": (".MOV is repackaged instantly with no quality loss. .WEBM and .MKV are re-encoded to H.264.",
                       "يُعاد تغليف MOV فوراً دون فقدان للجودة، بينما يُعاد ترميز WEBM و MKV إلى H.264."),
    "s_shrink":       ("SHRINK LARGE VIDEOS", "تصغير الفيديوهات الكبيرة"),
    "s_shrink_t":     ("Shrink converted videos that are too big", "تصغير الفيديوهات المحوّلة كبيرة الحجم"),
    "s_shrink_sub":   ("Handy for Jira and email attachment limits", "مفيد لحدود المرفقات في Jira والبريد الإلكتروني"),
    "s_size":         ("Size limit", "الحد الأقصى للحجم"),
    "s_height":       ("Max height", "أقصى ارتفاع"),
    "s_app":          ("APP", "التطبيق"),
    "s_notify":       ("Notifications", "الإشعارات"),
    "s_notify_sub":   ("A Windows notification when a file is converted or renamed",
                       "إشعار من Windows عند تحويل ملف أو إعادة تسميته"),
    "s_tray":         ("Keep running in the tray", "الاستمرار في العمل بجانب الساعة"),
    "s_tray_sub":     ("Closing the window hides ReproPrep next to the clock", "إغلاق النافذة يخفي ReproPrep بجانب الساعة"),
    "s_na":           ("Not available in this build", "غير متاح في هذا الإصدار"),
    "s_startup":      ("Launch on Windows startup", "التشغيل مع بدء Windows"),
    "s_startup_sub":  ("ReproPrep opens automatically when you log in", "يفتح ReproPrep تلقائياً عند تسجيل الدخول"),
    "s_startup_blocked": ("Windows didn't allow {app} to start automatically. It was probably turned off in "
                          "Settings › Apps › Startup or in Task Manager: switch it back on there.",
                          "لم يسمح Windows بتشغيل {app} تلقائياً، وربما تم إيقافه من الإعدادات › التطبيقات › بدء التشغيل "
                          "أو من مدير المهام. أعد تفعيله من هناك."),
    "s_min":          ("Start in the tray at login", "البدء مخفياً عند تسجيل الدخول"),
    "s_min_sub":      ("Opens quietly without showing the window", "يعمل بهدوء دون إظهار النافذة"),
    "s_footer":       ("{app} {ver}  ·  Settings file: {path}", "{app} {ver}  ·  ملف الإعدادات: {path}"),

    # ── Guide ──
    "nav_guide":      ("Guide", "دليل الاستخدام"),
    "g_sub":          ("What each feature does and how to use it", "ما تقدّمه كل ميزة وكيفية استخدامها"),
    "g_how":          ("HOW TO USE", "طريقة الاستخدام"),
    "g_tip":          ("Tip", "نصيحة"),
    "g_open":         ("Open {page}", "فتح {page}"),
}

GUIDE_INTRO = {
    "title": {"en": "Welcome to ReproPrep", "ar": "مرحباً بك في ReproPrep"},
    "text": {
        "en": "ReproPrep collects and prepares bug evidence (screenshots and screen recordings) so it's ready to "
              "attach to a ticket. Here is what each feature does and how to use it.",
        "ar": "يجمع ReproPrep أدلة الأخطاء (لقطات الشاشة وتسجيلات الشاشة) ويجهّزها لتكون جاهزة للإرفاق في التذكرة. "
              "إليك ما تقدّمه كل ميزة وكيفية استخدامها.",
    },
    "flow_title": {"en": "A typical bug report", "ar": "سير العمل المعتاد لتقرير خطأ"},
    "flow": {
        "en": ["Record the bug on your phone or PC.",
               "Send phone files to the PC with Phone Upload.",
               "ReproPrep converts them to MP4 or JPG and numbers them.",
               "Trim the important part or make a GIF, then attach it to the ticket."],
        "ar": ["سجّل الخطأ على هاتفك أو جهاز الكمبيوتر.",
               "أرسل ملفات الهاتف إلى الكمبيوتر عبر «الرفع من الهاتف».",
               "يحوّل ReproPrep الملفات إلى MP4 أو JPG ويرقّمها.",
               "اقتطع الجزء المهم أو اصنع صورة GIF، ثم أرفقها بالتذكرة."],
    },
}

GUIDE = [
    {"page": "video",
     "summary": {
         "en": "Turns screen recordings and iPhone media into formats that open everywhere: .MOV, .WEBM and .MKV "
               "become .MP4, and .HEIC photos become .JPG. It can watch a folder and convert new files the moment "
               "they finish downloading.",
         "ar": "يحوّل تسجيلات الشاشة وملفات الآيفون إلى صيغ تعمل في كل مكان: تتحوّل ملفات MOV و WEBM و MKV إلى MP4، "
               "وصور HEIC إلى JPG. ويمكنه مراقبة مجلد وتحويل الملفات الجديدة فور اكتمال تنزيلها."},
     "steps": {
         "en": ["Choose the folder to watch (Downloads by default).",
                "Optionally choose where converted files are saved, to keep Downloads empty.",
                "Press Start Watching, or switch on Auto-convert so it also starts with ReproPrep.",
                "To convert specific files, click Convert Files… or drop them on the window."],
         "ar": ["اختر المجلد المراد مراقبته (مجلد التنزيلات افتراضياً).",
                "اختر إن شئت مجلداً لحفظ الملفات المحوّلة، ليبقى مجلد التنزيلات فارغاً.",
                "اضغط «ابدأ المراقبة»، أو فعّل «التحويل التلقائي» ليبدأ أيضاً مع تشغيل ReproPrep.",
                "لتحويل ملفات محددة، اضغط «تحويل ملفات…» أو اسحبها وأفلتها على النافذة."]},
     "tip": {
         "en": "iPhone .MOV files are repackaged in seconds with no quality loss. Turn on Shrink in Settings to keep "
               "videos under Jira and email size limits.",
         "ar": "تتم إعادة تغليف ملفات MOV من الآيفون خلال ثوانٍ دون فقدان للجودة. فعّل «تصغير الفيديوهات الكبيرة» من "
               "الإعدادات لتبقى الفيديوهات ضمن حدود المرفقات في Jira والبريد."}},
    {"page": "rename",
     "summary": {
         "en": "Gives screenshots and recordings tidy, numbered names in date order: images become 00001.png, "
               "00002.png… and videos become Vid 001.mp4, Vid 002.mp4…, so evidence is easy to refer to in a bug report.",
         "ar": "يمنح لقطات الشاشة والتسجيلات أسماءً مرتبة ومرقّمة حسب التاريخ: تصبح الصور 00001.png و 00002.png… "
               "والفيديوهات Vid 001.mp4 و Vid 002.mp4…، ليسهل الإشارة إليها في تقرير الخطأ."},
     "steps": {
         "en": ["Choose the target folder.",
                "Click Rename Now… to preview every new name before anything changes.",
                "Or switch on Auto-rename to number new files as they arrive.",
                "Made a mistake? Undo Last puts the original names back."],
         "ar": ["اختر المجلد المستهدف.",
                "اضغط «إعادة التسمية الآن…» لمعاينة كل الأسماء الجديدة قبل تغيير أي شيء.",
                "أو فعّل «إعادة التسمية تلقائياً» لترقيم الملفات الجديدة فور وصولها.",
                "هل أخطأت؟ زر «تراجع عن الأخيرة» يعيد الأسماء الأصلية."]},
     "tip": {
         "en": "Set a 'Move renamed files to' folder to collect evidence in one place. Numbering continues from the "
               "highest number already there.",
         "ar": "اختر مجلداً في «نقل الملفات بعد إعادة تسميتها إلى» لتجميع الأدلة في مكان واحد، وسيستمر الترقيم من أعلى "
               "رقم موجود فيه."}},
    {"page": "tools",
     "summary": {
         "en": "Prepares a video for sharing: cut out just the part that shows the bug, turn it into an animated GIF "
               "that plays inside tickets and chats, or shrink a large video to fit an attachment limit.",
         "ar": "يجهّز الفيديو للمشاركة: اقتطع الجزء الذي يُظهر الخطأ فقط، أو حوّله إلى صورة GIF متحركة تعمل مباشرة "
               "داخل التذاكر والمحادثات، أو صغّر حجم فيديو كبير ليناسب حد المرفقات."},
     "steps": {
         "en": ["Browse for a video or drop it on the Trim & GIF page.",
                "Optionally enter a start and end time, such as 0:05 and 0:20.",
                "Click Trim to MP4, Make GIF or Shrink.",
                "The result is saved next to the video, or in the Video Converter's save folder."],
         "ar": ["اختر فيديو أو أفلته على صفحة «القص وصور GIF».",
                "أدخل إن شئت وقت البداية والنهاية، مثل 0:05 و 0:20.",
                "اضغط «قص إلى MP4» أو «إنشاء GIF» أو «تصغير الحجم».",
                "تُحفظ النتيجة بجانب الفيديو، أو في مجلد الحفظ الخاص بمحوّل الفيديو."]},
     "tip": {
         "en": "Short GIFs (under 15 seconds, 480 px wide) stay small and play automatically in Azure DevOps, Jira and Teams.",
         "ar": "صور GIF القصيرة (أقل من 15 ثانية وبعرض 480 بكسل) تبقى صغيرة الحجم وتعمل تلقائياً في Azure DevOps و Jira و Teams."}},
    {"page": "phone",
     "summary": {
         "en": "Moves screenshots and screen recordings from an iPhone or Android phone to this PC in seconds, with "
               "no cable, email, Bluetooth or app to install. Files travel only over your Wi-Fi and are never sent "
               "to the internet.",
         "ar": "ينقل لقطات الشاشة وتسجيلاتها من هاتف آيفون أو أندرويد إلى هذا الكمبيوتر خلال ثوانٍ، دون كابل أو بريد "
               "إلكتروني أو بلوتوث أو تثبيت أي تطبيق. تنتقل الملفات عبر شبكة Wi-Fi فقط ولا تُرسل إلى الإنترنت أبداً."},
     "steps": {
         "en": ["Make sure the phone and this PC are on the same Wi-Fi.",
                "Open Phone Upload and scan the QR code with the phone's camera.",
                "On the page that opens, pick photos or videos and tap Upload.",
                "Files appear in the chosen folder. iPhone .MOV and .HEIC files can be converted automatically."],
         "ar": ["تأكد أن الهاتف وهذا الكمبيوتر متصلان بشبكة Wi-Fi نفسها.",
                "افتح «الرفع من الهاتف» وامسح رمز QR بكاميرا الهاتف.",
                "في الصفحة التي تفتح، اختر الصور أو الفيديوهات واضغط «رفع».",
                "تظهر الملفات في المجلد المختار، ويمكن تحويل ملفات MOV و HEIC من الآيفون تلقائياً."]},
     "tip": {
         "en": "The QR code holds a private link. Click New QR Code at any time to cancel the old one. The first time, "
               "allow ReproPrep through Windows Firewall on private networks.",
         "ar": "يحتوي رمز QR على رابط خاص، ويمكنك الضغط على «رمز QR جديد» في أي وقت لإلغاء الرمز القديم. في المرة "
               "الأولى، اسمح لـ ReproPrep بالمرور عبر جدار حماية Windows على الشبكات الخاصة."}},
    {"page": "settings",
     "summary": {
         "en": "Controls how ReproPrep behaves: what happens to original files after converting, which file types "
               "convert automatically, video size limits, notifications, the app language, and whether ReproPrep "
               "starts with Windows.",
         "ar": "يتحكم في طريقة عمل ReproPrep: ما يحدث للملفات الأصلية بعد التحويل، وأنواع الملفات التي تُحوَّل تلقائياً، "
               "وحدود حجم الفيديو، والإشعارات، ولغة التطبيق، وتشغيله مع بدء Windows."},
     "steps": {
         "en": ["Choose whether originals are moved to the Recycle Bin, kept, or deleted.",
                "Pick the file types to convert automatically.",
                "Set a size limit to shrink large videos.",
                "Switch the language between English and Arabic at any time."],
         "ar": ["اختر ما إذا كانت الملفات الأصلية تُنقل إلى سلة المحذوفات أو يُحتفظ بها أو تُحذف.",
                "حدّد أنواع الملفات التي تُحوَّل تلقائياً.",
                "اضبط حداً للحجم لتصغير الفيديوهات الكبيرة.",
                "بدّل اللغة بين العربية والإنجليزية في أي وقت."]},
     "tip": {
         "en": "Closing the window keeps ReproPrep running next to the clock, so folder watching and phone upload keep "
               "working. Right-click its icon and choose Quit to close it completely.",
         "ar": "إغلاق النافذة يُبقي ReproPrep يعمل بجانب الساعة لتستمر مراقبة المجلدات والرفع من الهاتف. انقر بزر الماوس "
               "الأيمن على أيقونته واختر «إنهاء» لإغلاقه تماماً."}},
]
