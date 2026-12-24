# Foldorg: Download and Get Started

Foldorg turns a cluttered folder into a clear structure that you preview and approve. With your own OpenAI API key, AI can also propose names and folders. This is an early test version for Windows 10 and 11 (64-bit). You do not need to install Python.

## Install

1. Download `FoldorgSetup.exe` from the link you were given.
2. Double-click it and select **Install**. No administrator password, Python, or account is needed.
3. Select **Finish** to open Foldorg. Later, open it from the **Foldorg** icon on your desktop or in the Start menu.

Windows may show **Windows protected your PC** because this test version is not code-signed. If you downloaded it from the official link, choose **More info**, then **Run anyway**. On a work computer, follow your IT policy and do not bypass security warnings.

## First use

**Start with a test folder that holds copies of your files, not the originals.**

1. Select **Browse folder** and choose a folder with up to 5,000 files. The scan starts automatically. Large folders can take a few minutes.
2. **Your plan** shows two folder trees: **Before** (today) and **After** (proposed, with changes in bold). Under **Before**, untick a file or a whole folder to leave it as it is. File names are always tidied, so `file_1.txt` becomes `File 1.txt`. Large files (100 MB or more) are shown in red. A **Duplicates** tab appears when identical files are found, and the **Large files** (or **File sizes**) tab is always there; extra copies move to a `Duplicates` folder, and Foldorg never deletes files.
   Select **Why?** to see how duplicates are found and how files are grouped.
3. Select **Apply Changes**, then confirm, or choose **Back to Review**. Folders left empty are removed. Keep Foldorg open while files move. If **Apply Changes** is greyed out, there is nothing to change.
4. To put things back, use **Undo Last Operation** or **Undo All**. After restarting the app, browse to the same folder and select **Undo & History**.
With **Taxonomy** on, files are grouped by type and then year, such as `Documents/2026`. The year comes from a date in the file name, otherwise from when the file was last changed. **Large files** shows a pie chart of what takes up the most space. Scanning an unchanged folder gives the same suggestions.

Code files are never moved or renamed, and a folder holding a project (for example one with `package.json` or `.git`) is left exactly as it is.

Tick **Dark theme** on the home screen to switch colors. Use **Settings** to turn **Find duplicate files** and **Taxonomy** on or off. Hidden and system files are never moved.

## AI naming (optional)

You can skip this. Foldorg works without any key.

AI naming needs your own [OpenAI API key](https://platform.openai.com/api-keys). API use is billed to your account and is separate from a ChatGPT subscription.

1. Select **Settings**, paste your key, and save.
2. Browse to a folder. After the scan, choose **Use AI** or **Continue without AI**. Instructions are optional.
3. To check or exclude data before sending, select **Review data**.
4. Select **Use AI**, or **Send to OpenAI** from the review window.

Do not send employer or client files unless you are allowed to. AI names read **Title - Detail**. With Taxonomy on, AI only names files and Foldorg's rules choose the folders. To get a different AI answer for the same files, change your instructions. AI naming handles up to 1,000 files at a time, sent in groups of 200.

## Common questions

**Does my data leave my computer?** Not unless you add a key and select **Use AI** or **Send to OpenAI**. Everything else works offline.

**How do I remove it?** Open Windows **Settings**, go to **Apps**, then **Installed apps**, and uninstall Foldorg. To also remove saved settings and undo history, delete `%APPDATA%\Foldorg`.

**Which folders should I avoid?** Do not organize Windows, Program Files, or application folders, because moving their files can break software.

## About

Foldorg uses Qt for Python (PySide6), available under the [LGPLv3](https://www.gnu.org/licenses/lgpl-3.0.html).
