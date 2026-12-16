# Third-party notices

ReproPrep's own source code is under the MIT licence (see `LICENSE`). The ready-made `ReproPrep.exe` on the Releases page also contains the components below, each under its own licence.

| Component | Licence | Source |
|---|---|---|
| FFmpeg (gyan.dev "essentials" build, includes x264) | GPL-3.0 | https://ffmpeg.org · build: https://www.gyan.dev/ffmpeg/builds/ |
| Python | PSF License | https://www.python.org |
| Tcl/Tk | Tcl/Tk License (BSD-style) | https://www.tcl.tk |
| Pillow | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow |
| pillow-heif (includes libheif, libde265, x265) | BSD-3-Clause; bundled libraries LGPL-3.0 / GPL-2.0 | https://github.com/bigcat88/pillow_heif |
| pystray | LGPL-3.0 | https://github.com/moses-palmer/pystray |
| tkinterdnd2 (includes tkdnd) | MIT | https://github.com/Eliav2/tkinterdnd2 |
| watchdog | Apache-2.0 | https://github.com/gorakhargosh/watchdog |
| winotify | MIT | https://github.com/versa-syahptr/winotify |
| qrcode | BSD-3-Clause | https://github.com/lincolnloop/python-qrcode |
| PyWinRT (winrt-runtime, Windows.ApplicationModel) | MIT | https://github.com/pywinrt/pywinrt |
| PyInstaller bootloader | GPL-2.0 with bootloader exception | https://pyinstaller.org |

Because `ReproPrep.exe` bundles GPL components (FFmpeg with x264), the executable as a whole is distributed under the terms of the GPL-3.0. Its complete corresponding source is this repository together with the sources linked above. You can rebuild it yourself with `python -m PyInstaller reproprep.spec`, and you may replace any of the bundled libraries.
