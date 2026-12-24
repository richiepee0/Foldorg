# Foldorg

**Organize More. Stress Less.**

Foldorg is an AI-assisted Windows desktop app that turns a cluttered folder into a clear, consistently named structure. OpenAI acts as the planning agent: from the file details you agree to send, it proposes a naming convention, folders, and file names. The Python app does everything else: it scans, finds duplicates, validates each suggestion, shows a before-and-after preview, and moves files only when you confirm.

AI is optional. Without an OpenAI API key, Foldorg sorts files by type and runs entirely on your computer.

How it works:

- **Scan:** choose a folder and Foldorg builds the file inventory.
- **Analyze:** tidy file names, set extra duplicate copies aside, and sort by file type, all locally.
- **Plan:** optionally let OpenAI propose names and folders.
- **Review:** compare the folder before and after, and untick anything that should stay.
- **Apply or undo:** confirm the changes, and reverse them later if needed.

> **Project status:** Early working prototype / active development. This repository is intended to demonstrate product thinking, desktop application architecture, Python engineering, and safe local file processing. It is not yet a production-ready file-management product.

## Current feature set

| Feature | Current behavior |
|---|---|
| Automatic folder scan | Browsing to a folder starts the scan; a progress bar shows status and the user can cancel. |
| Folder size limit | Up to 5,000 files per run (AI naming: 1,000); larger folders are rejected with a message. |
| Themes | Light (default) or dark, chosen with a checkbox on the home screen. |
| File inventory | Collects file name, extension, type, size, relative path, and timestamps where available. |
| Large files | Shows files of 100 MB or more in red, with a pie chart of what takes up space, and warns when the drive has less than 10% free space. |
| Code safety | Code files are never moved or renamed, and project folders are left as they are. |
| Tidier names | Always proposed: `file_1.txt` becomes `File 1.txt`. |
| Duplicate Detection | Optional SHA-256 analysis; one copy stays and extra copies move to a `Duplicates` folder. |
| Taxonomy | Optional deterministic sorting by type and year, such as `Documents/2026`. |
| Consistent results | An unchanged folder gets the same plan; saved AI replies are reused. |
| AI planning (OpenAI) | Optional. Proposes a naming convention, folders, and file names through the OpenAI API, using your own key. |
| Why? | Explains in plain language how duplicates and file types are handled. |
| Review and apply | Before and after folder trees; users untick files or folders, then confirm. Folders emptied by the moves are removed. |
| Undo & History | Undoes the last operation or all operations on a folder, restoring the folders they removed. |
| Persistent settings | Saves analysis options, the AI model, and the theme between sessions. |

Duplicate Detection never deletes files. Unknown file types are not sorted or renamed. Nothing is overwritten; a name clash gets a numbered name that you see in the preview.

## Screenshots

Screenshots will be added here after the UI has been finalized and captured with sample data. Please do not add screenshots containing personal folder paths, private filenames, or other sensitive information.

## Architecture at a glance

```mermaid
flowchart TD
    U[User selects a folder] --> S[Local scan, duplicates, file-type sorting]
    S --> Q{Use AI?}
    Q -- No --> P[Before / after preview]
    Q -- Yes --> O[OpenAI proposes names and folders]
    O --> V[Python validates every suggestion]
    V --> P
    P --> C[User confirms]
    C --> F[Validated file operations]
    F --> H[Undo history]
```

Scanning, duplicate detection, taxonomy, and file operations run locally in Python and need no account. OpenAI is called only if you select **Use AI**. You can review and exclude data before it is sent. Its reply is treated as untrusted: it cannot delete or overwrite files, change extensions, or move anything outside the selected folder.

See [docs/architecture.md](docs/architecture.md) for component responsibilities, data flow, and safety boundaries.

## Technology stack

- **Language:** Python
- **Desktop UI:** PySide6 / Qt
- **AI:** OpenAI Responses API with a strict JSON schema; API key stored with `keyring`
- **Packaging:** PyInstaller and Inno Setup
- **File analysis:** Python standard library, including `hashlib`, `pathlib`, and filesystem APIs
- **Settings and operation state:** JSON files in the user's application data directory
- **Tests:** Python `unittest`
- **Version control:** Git and GitHub

## Run locally on Windows

### Requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.12 or a newer version supported by the installed PySide6 release
- Git (for cloning and contributing)

### 1. Clone the repository

```powershell
git clone https://github.com/richiepee0/Foldorg.git
cd Foldorg
```

### 2. Create and activate a virtual environment

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use a process-scoped execution-policy change for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

If you use another supported Python version, change `-3.15` accordingly.

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Launch Foldorg

```powershell
python main.py
```

Foldorg opens in a normal, resizable desktop window. Choosing a folder with **Browse folder** starts the scan automatically, then shows a plan to approve.

## Build the Windows installer

Users only need `FoldorgSetup.exe`; they do not need Python or an API key. To build it, install [Inno Setup 6](https://jrsoftware.org/isinfo.php) once, then run:

```powershell
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name Foldorg --icon "$PWD\resources\foldorg.ico" --specpath build --add-data "$PWD\resources;resources" main.py
Copy-Item docs\user-guide.md "dist\Foldorg\READ ME FIRST.txt"
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer\foldorg.iss
```

Share `dist\FoldorgSetup.exe`. See the [user guide](docs/user-guide.md) for installation steps.

## Run the tests

The core tests use Python's standard `unittest` framework:

```powershell
python -m unittest discover -s tests -v
```

The tests cover inventory scanning, content-based duplicate detection, deterministic taxonomy mappings, apply/undo behavior, folder cleanup, and the handling of AI requests and replies using simulated responses.

## Safety and privacy design

- Scanning, duplicate detection, and taxonomy run locally and send nothing.
- Data goes to OpenAI only when you select **Use AI** or **Send to OpenAI**: the folder's own name, relative file paths, sizes, modified dates, your instructions, and, if you opt in, short text excerpts. You can exclude files first. Do not send confidential data without permission.
- Saved AI replies (the suggested names and folders) stay in the user's app data folder.
- The OpenAI API key is stored in Windows Credential Manager, not in project or settings files.
- AI suggestions are checked for unsafe paths, invalid Windows names, changed extensions, and existing destinations before you review them.
- The scanner inventories metadata; it does not read document contents for taxonomy or duplicate detection.
- Duplicate Detection hashes file contents only for same-size candidates.
- Duplicate files are never deleted automatically.
- Taxonomy creates suggestions; files are moved only after explicit user approval.
- File operations validate paths and destination conflicts before applying changes.
- Applying removes folders that the moves leave empty; undo recreates them.
- Undo restores files and removes only directories recorded as created by the corresponding apply operation, and only when they remain empty.
- Do not test early builds against important personal folders. Use a disposable test folder with copies of files.

For security concerns, see [SECURITY.md](SECURITY.md).

## Known limitations

- Taxonomy uses a fixed extension mapping; it does not infer meaning from document contents.
- Unknown extensions remain uncategorized.
- Duplicate Detection identifies exact content matches, not visually similar images or semantically similar documents.
- Undo runs newest first. If a moved file has since been renamed or deleted, that operation and any older ones cannot be undone automatically.
- Large folders and large files may take time to hash; users can cancel a scan cooperatively during folder traversal and SHA-256 hashing.
- The Windows installer is not code-signed, so Windows shows a warning the first time it runs.
- AI planning handles up to 1,000 files, sent in groups of 200.
- AI planning has been checked against the live OpenAI API (`gpt-6-luna`) only on a small sample folder.
- A crash or power loss while files are moving is not recovered automatically; unfinished files remain in a `.foldorg_staging_…` folder.

## Roadmap

See [docs/roadmap.md](docs/roadmap.md) for planned engineering milestones and acceptance criteria.

## Contributing

This is an actively developed portfolio project. See [CONTRIBUTING.md](CONTRIBUTING.md) for the current contribution and testing workflow.

## License

No open-source license has been selected yet. Until a license is added, the code is publicly viewable on GitHub, but standard copyright restrictions still apply. A public repository is not automatically permission for others to reuse, modify, or redistribute the code.
