# Foldorg

**Organize More. Stress Less.**

Foldorg is a local-first Windows desktop application prototype for making cluttered folders easier to understand and organize. It uses a PySide6 interface and a modular Python backend.

The current version focuses on a small set of predictable, reviewable operations:

- Build a file inventory whenever a user selects a folder.
- Optionally identify exact duplicate files using SHA-256 content hashes.
- Optionally classify files into folders using deterministic extension-to-category rules.
- Combine Duplicate Detection and Taxonomy results in a single scan.
- Preview and approve proposed file moves before applying them.
- Keep a record of the latest successful move batch so it can be undone.

> **Project status:** Early working prototype / active development. This repository is intended to demonstrate product thinking, desktop application architecture, Python engineering, and safe local file processing. It is not yet a production-ready file-management product.

## Current feature set

| Feature | Current behavior |
|---|---|
| Automatic folder scan | Selecting a folder starts the scan; there is no separate Scan button. Users can cancel an active scan. |
| File inventory | Collects file name, extension, type, size, relative path, and timestamps where available. |
| Duplicate Detection | Optional SHA-256 analysis; files are first grouped by size to reduce unnecessary hashing. |
| Taxonomy | Optional deterministic extension mapping, such as `.pptx` → `Presentations`, `.png` → `Images`, and `.mp3` → `Audio`. |
| Combined analysis | Both optional analyses run independently and their results are displayed together. |
| No optional analyses | Foldorg still performs and displays the baseline inventory. |
| Review and apply | Taxonomy moves are displayed for user review and approval before files are moved. |
| Undo | Reverses the latest successful move batch and removes only recorded, Foldorg-created directories that are still empty. |
| Persistent settings | Saves the two analysis preferences between sessions. |

Duplicate Detection reports files; it does not delete them. Unknown file extensions are shown as uncategorized and are not moved automatically. Existing destination conflicts are flagged rather than overwritten or silently renamed.

## Screenshots

Screenshots will be added here after the UI has been finalized and captured with sample data. Please do not add screenshots containing personal folder paths, private filenames, or other sensitive information.

## Architecture at a glance

```mermaid
flowchart TD
    U[User selects a folder] --> UI[PySide6 desktop UI]
    UI --> C[Scan controller / worker]
    C --> S[File inventory scanner]
    S --> D{Duplicate Detection enabled?}
    D -- Yes --> H[SHA-256 duplicate detector]
    D -- No --> N[Skip duplicate analysis]
    H --> P[Combined scan results]
    N --> T{Taxonomy enabled?}
    T -- Yes --> X[Extension-based taxonomy engine]
    T -- No --> R[Baseline inventory results]
    X --> P
    R --> P
    P --> V[Review proposed taxonomy moves]
    V --> A[User approval]
    A --> F[Validated file operations]
    F --> J[Undo journal]
```

The application is local-first. The current implementation does **not** require a cloud backend, remote API, or AI model. Duplicate detection and extension-based taxonomy are deterministic tasks, so they are implemented locally in Python. A local AI integration may be added later for more advanced semantic organization suggestions.

See [docs/architecture.md](docs/architecture.md) for component responsibilities, data flow, and safety boundaries.

## Technology stack

- **Language:** Python
- **Desktop UI:** PySide6 / Qt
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
cd foldorg-desktop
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

Foldorg opens in a normal, resizable desktop window. Selecting a folder using **Browse** starts the scan automatically.

## Run the tests

The core tests use Python's standard `unittest` framework:

```powershell
python -m unittest discover -s tests -v
```

The tests cover inventory scanning, content-based duplicate detection, deterministic taxonomy mappings, apply/undo behavior, and cleanup safeguards for created directories.

## Safety and privacy design

- File analysis runs locally; the current version does not send file metadata or contents to a remote service.
- The scanner inventories metadata; it does not read document contents for taxonomy or duplicate detection.
- Duplicate Detection hashes file contents only for same-size candidates.
- Duplicate files are reported, never automatically deleted.
- Taxonomy creates suggestions; files are moved only after explicit user approval.
- File operations validate paths and destination conflicts before applying changes.
- Undo restores files and removes only directories recorded as created by the corresponding apply operation, and only when they remain empty.
- Do not test early builds against important personal folders. Use a disposable test folder with copies of files.

For security concerns, see [SECURITY.md](SECURITY.md).

## Known limitations

- Taxonomy uses a fixed extension mapping; it does not infer meaning from document contents.
- Unknown extensions remain uncategorized.
- Duplicate Detection identifies exact content matches, not visually similar images or semantically similar documents.
- The current undo system retains the latest successful move batch rather than a complete multi-session history.
- Large folders and large files may take time to hash; users can cancel a scan cooperatively during folder traversal and SHA-256 hashing.
- The application has not yet been packaged into a signed Windows installer.
- The optional local AI integration is a future extension, not part of the current working feature set.

## Roadmap

See [docs/roadmap.md](docs/roadmap.md) for planned engineering milestones and acceptance criteria.

## Contributing

This is an actively developed portfolio project. See [CONTRIBUTING.md](CONTRIBUTING.md) for the current contribution and testing workflow.

## License

No open-source license has been selected yet. Until a license is added, the code is publicly viewable on GitHub, but standard copyright restrictions still apply. A public repository is not automatically permission for others to reuse, modify, or redistribute the code.
