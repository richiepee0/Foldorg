# Foldorg Technical Architecture

## 1. Architectural goals

Foldorg is an AI-assisted desktop file organizer: OpenAI optionally plans names and folders, while the Python app scans, validates, previews, applies, and undoes. It separates presentation, business logic, and persistence.

Primary goals:

1. Keep the user experience simple: folder selection triggers scanning automatically.
2. Make baseline inventory available regardless of optional analysis settings.
3. Keep Duplicate Detection and Taxonomy independent so either can run alone or both can run together.
4. Use deterministic logic for exact duplicate identification and extension-based categorization.
5. Require explicit user approval before file-moving operations.
6. Keep AI optional: scanning and analysis work without it, and nothing is sent without approval.

## 2. High-level architecture

```mermaid
flowchart TB
    subgraph Presentation[Presentation layer — PySide6]
      MW[Main window: home, loading, plan, done]
      SD[Settings dialog]
      AD[Send confirmation and data preview]
    end
    subgraph Application[Application coordination]
      SW[Background task]
      SET[Settings store]
    end
    subgraph Domain[Core processing]
      SC[Scanner]
      DD[Duplicate detector]
      TX[Taxonomy engine]
      AI[AI payload, client, and validation]
      FO[File operations]
    end
    subgraph Persistence[Local persistence]
      CFG[Settings JSON]
      J[Undo history]
      FS[User-selected filesystem folder]
    end
    MW --> SW
    MW --> SD
    SD --> SET
    SET --> CFG
    SW --> SC
    SC --> DD
    SC --> TX
    MW --> AD
    AD --> AI
    DD --> MW
    TX --> MW
    AI --> MW
    MW --> FO
    FO --> FS
    FO --> J
    J --> FO
```

## 3. Component responsibilities

| Module | Responsibility | Does not do |
|---|---|---|
| `main.py` | Creates the Qt application and main window. | File analysis or filesystem mutation. |
| `foldorg/ui/main_window.py` | The four screens (home, loading, plan preview, history), background tasks, apply and undo. | Implement duplicate or taxonomy rules. |
| `foldorg/ui/settings_dialog.py` | Collects the API key, model, and analysis options. | Persist settings directly. |
| `foldorg/ui/ai_dialogs.py` | Asks before sending data and shows exactly what will be sent. | Call the API or move files. |
| `foldorg/ui/compare_trees.py` | Shows the before and after folder trees and returns the ticked moves. | Move files. |
| `foldorg/ui/sizes_tab.py` | Pie chart and list of the biggest files, with large files in red. | Delete files. |
| `foldorg/ui/name_legend.py` | Labels the title, detail, and file type of a proposed name. | Change names. |
| `foldorg/ui/why_dialog.py` | Explains duplicate detection and grouping, using the taxonomy map itself. | Change the plan. |
| `foldorg/ui/theme.py` | Applies the light or dark palette to `resources/styles.qss`. | Store preferences. |
| `foldorg/core/scanner.py` | Builds the baseline inventory from filesystem metadata. | Read document content for semantic interpretation. |
| `foldorg/core/large_files.py` | Lists files of 100 MB or more from the inventory and checks free drive space. | Delete files or measure system performance. |
| `foldorg/core/duplicate_detector.py` | Groups exact duplicates using size as a prefilter and SHA-256 as the content comparison. | Delete duplicates. |
| `foldorg/core/taxonomy.py` | Plans local changes: sorting by type, tidier names, and setting duplicates aside. | Move files or overwrite destinations. |
| `foldorg/core/naming.py` | Cleans file names and checks that they are valid on Windows. | Rename anything. |
| `foldorg/core/file_operations.py` | Validates and applies approved moves; records created directories; removes emptied ones; performs undo; stores the history. | Decide which files should be organized. |
| `foldorg/core/settings_store.py` | Loads and saves preferences and locates the undo history file. | Contain user interface logic. |

## 4. Scan behavior

Every folder selection scans the folder and always proposes tidier file names. The two settings add to that:

| Duplicate Detection | Taxonomy | Proposed changes |
|---|---|---|
| Off | Off | Tidier names |
| On | Off | Tidier names; extra copies moved to `Duplicates` |
| Off | On | Tidier names; files sorted by type and year |
| On | On | Tidier names; files sorted by type and year; extra copies moved to `Duplicates/<type>` |

Scanning, applying, and undo run on background threads so the window stays responsive; the window cannot be closed while files are moving. A folder with more than 5,000 files is rejected with a friendly message.

## 5. Duplicate detection algorithm

1. The scanner records each file's relative path and size.
2. The duplicate detector groups records by size.
3. Files in size buckets containing more than one file are hashed using SHA-256.
4. Files with the same size and SHA-256 digest are returned as an exact duplicate group.

This avoids hashing every file when its size already makes an exact match impossible. A file changing while the scan is in progress is treated as a hash error rather than silently included.

## 6. Taxonomy algorithm

Taxonomy uses `EXTENSION_CATEGORIES` in `foldorg/core/taxonomy.py`. Each known extension maps to one category, for example:

- `.ppt` and `.pptx` → `Presentations`
- `.png`, `.jpg`, and `.jpeg` → `Images`
- `.mp3` and `.wav` → `Audio`
- `.mp4` and `.mov` → `Videos`
- `.docx` and `.txt` → `Documents`
- `.xlsx` and `.csv` → `Spreadsheets`
- `.pdf` → `PDFs`

With Taxonomy on, a sorted file goes to `Category/Year`, keeping its subfolders. The year comes from a full date in the file name, otherwise from the modified date. A file already in a year folder stays there. Unknown file types are not sorted.

Names and duplicates follow fixed rules (`foldorg/core/naming.py` and `taxonomy.py`):

- Underscores and repeated spaces become single spaces, words are capitalized, and dates such as `2024_01_05` become `2024-01-05`. Extensions never change.
- One copy of each duplicate group stays, preferring one without "copy" or "(1)" in its name. The others move to `Duplicates`, and files already there are left alone.
- Code files are never moved, renamed, or set aside. A folder holding `.git` or a project file such as `package.json` or `*.sln` is left entirely as it is, and its files are not sent to AI.
- Only documents, spreadsheets, presentations, PDFs, images, audio, video, and archives are renamed or set aside. Installers and unknown types keep their names.
- A name clash gets a visible number, such as `File 1 (2).txt`.

## 7. File-operation safety boundary

The taxonomy engine only proposes moves. The plan preview screen collects the user's approval. The file-operation layer then:

- Resolves and validates source and destination paths against the selected root.
- Verifies source files still exist.
- Refuses existing destination conflicts.
- Stages source files before moving them to approved destinations.
- Records which destination directories did not exist before the operation.
- Supports undo by restoring files and deleting only recorded created directories that remain empty.

This is a best-effort local filesystem transaction, not a full ACID transaction. Future work should expand crash recovery, journal durability, and rollback testing.

## 8. Persistence

Settings and the undo history are stored in the current user's application data directory, not in the repository working tree. This keeps personal configuration and local operation state out of Git.

## 9. AI integration boundary

Exact duplicate detection and extension-based taxonomy stay deterministic. The optional AI planner (OpenAI) is used only for naming and grouping, where judgment helps. AI supplies names; the same fixed rules as without AI handle duplicates and, with Taxonomy on, folders. AI-suggested folders apply only when Taxonomy is off.

A model may word things differently each time, so each reply is saved in `ai_cache.json` in the app data folder and reused while the files, instructions, model, and prompt are unchanged.

| Module | Responsibility |
|---|---|
| `foldorg/core/ai_payload.py` | Builds the data to send; skips hidden and system files; extracts opt-in excerpts. |
| `foldorg/core/ai_client.py` | Calls the OpenAI Responses API with a strict JSON schema and `store: false`. |
| `foldorg/core/ai_plan.py` | Treats the reply as untrusted and turns it into safe moves or rejections. |
| `foldorg/core/api_key.py` | Stores the key in Windows Credential Manager. |
| `foldorg/ui/ai_dialogs.py` | Send confirmation, data preview, and per-file exclusion. |

The model can only refer to files by the IDs it was sent. It cannot change extensions, leave the selected folder, overwrite files, or delete anything. Approved moves use the same apply and undo layer as taxonomy. File names and excerpts may contain instructions aimed at the model (prompt injection), which is why validation happens in Python and approval stays with the user.
