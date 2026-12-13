# Build the Windows .exe on your own PC (no GitHub, no git)

You need: Windows 10/11 64-bit, ~15 GB free disk space, an internet
connection, and roughly 45-90 minutes on a typical PC (mostly waiting; more
CPU cores = faster, and a slow PC can take 2+ hours). Nothing to sign up for.

The FIRST build is the slow one. After that, rebuilding (for example after
I change something) only recompiles what changed: usually a few minutes.

By default a "fast" build is made: a complete ART without a few optional
extras (newest-camera RAW decoding through LibRaw, OpenColorIO LUTs, ACES
CTL, GPU/Vulkan backend). For everything, run `build-windows.bat full`
from a Command Prompt (slower).

NOTE: this builds ART from source. I could not test it on a real Windows PC,
so if a step fails, send me the last ~50 lines of
`art-build-work\build.log` and I will fix it.

## Step 1 - Put the folder in a short path
1. Unzip `ART-1.26.11-lightroom.zip`.
2. Move the `ART-1.26.11` folder to `C:\ART-src`  (so you have
   `C:\ART-src\build-windows.bat`). No spaces in the path!

## Step 2 - Install MSYS2 (the build toolbox)
1. Download the installer from https://www.msys2.org
2. Run it. When it asks for the installation folder, type:
   `C:\msys2-art`
   (a separate folder on purpose: the build changes its package settings).
3. Finish the installer. If it opens a terminal at the end, just close it.

## Step 3 - Build
1. Double-click `C:\ART-src\build-windows.bat`.
2. A black window runs for roughly 45-90 minutes. It downloads libraries, compiles
   everything and prints `DONE` at the end.
   - It is safe to close the window and run the .bat again: finished steps
     are skipped.
3. Result: the folder `C:\ART-portable` containing **ART.exe**.
   Double-click `ART.exe` to run it. You can copy that whole folder
   anywhere (USB stick, Desktop...).

## Where do I see errors?
`C:\art-build-work\build.log` (the whole log). Send me the end of it.

## Optional: AI masks
1. Install Python 3 from python.org (tick "Add python.exe to PATH").
2. Open "Command Prompt" and run:
   `pip install numpy pillow onnxruntime`
3. For Subject/Background, copy a model file such as `u2net.onnx` into
   `C:\ART-portable\ai\models`. (Sky works without a model.)
4. If ART says it cannot start Python, set the command in
   Preferences -> General -> "AI masks: Python command" (e.g. `python` or
   `py -3`).
