# Get the Windows .exe using GitHub (no commands)

You need a free GitHub account (github.com) and the free GitHub Desktop app.
GitHub builds the .exe on its own computers; you just wait.
Time: ~15 min of clicking + ~1-1.5 hours of waiting (you can close
everything while it builds).

NOTE: nobody (including me) has run this build with my changes yet. If it
fails, send me the last ~50 lines of the red step (see "If it fails").

## 1. Unzip
Unzip `ART-1.26.11-lightroom.zip`. Keep the hidden `.github` folder inside
(in Windows Explorer: View -> Show -> Hidden items).

## 2. Install GitHub Desktop
Download from https://desktop.github.com, install, and sign in with your
GitHub account.

## 3. Upload the folder
1. GitHub Desktop: **File -> Add local repository...** -> choose the
   `ART-1.26.11` folder.
2. It says "not a Git repository" -> click **create a repository** ->
   **Create repository**.
3. Bottom-left: type a summary (e.g. `ART lightroom style`) ->
   **Commit to main** (about 1,450 files, that is normal).
4. Click **Publish repository**. Tick "Keep this code private" if you want
   (public = faster build), then **Publish repository**.

## 4. Allow the build to publish the .exe
On github.com open your repository ->
**Settings -> Actions -> General -> Workflow permissions** ->
**Read and write permissions** -> **Save**.

## 5. Start the build
1. Click the **Actions** tab (if asked, click "I understand my workflows,
   enable them").
2. Left list: **Windows Builds** -> **Run workflow** -> **Run workflow**.
3. Wait ~1-1.5 hours. A green tick means it worked. (Click the run to see
   progress. You may close the page.)

## 6. Download
Repository main page -> **Releases** (right side) -> **nightly** ->
* `ART_xxxxxxx_Win64.exe` = installer
* `ART_xxxxxxx_Win64_portable.7z` = no install; unpack with 7-Zip, run
  `ART.exe`

## If it fails (red cross)
Actions -> click the failed run -> click the step with the red cross ->
copy the last ~50 lines and send them to me.

## AI masks (optional)
Install Python 3 (python.org, tick "Add python.exe to PATH"), then in
Command Prompt: `pip install numpy pillow onnxruntime`. Put a model file
such as `u2net.onnx` into the `ai\models` folder of the installed ART.
Sky selection works without a model.

## Troubleshooting: "include could not find requested file FindX87Math" /
## "add_subdirectory given source src/engine which is not an existing directory"
Your GitHub repository is missing folders. On github.com open your repository:
the file list must show these folders: `.github`, `cmake`, `data`, `doc`,
`licenses`, `src`, `tools` (and files such as `CMakeLists.txt`).

Easiest fix - start clean (about 10 minutes):
1. On github.com: repository -> **Settings** -> scroll to the bottom ->
   **Delete this repository**.
2. Re-unzip `ART-1.26.11-lightroom.zip` into a NEW folder and check that the
   `src`, `data` and `cmake` folders are inside `ART-1.26.11`.
3. Repeat steps 3-6 above with **GitHub Desktop** (not the website: the website
   silently drops files beyond 100 per upload).
