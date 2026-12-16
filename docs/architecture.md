# Foldorg Technical Architecture

## 1. Architectural goals

Foldorg is designed as a local-first desktop application with clear separation between presentation, business logic, and persistence.

Primary goals:

1. Keep the user experience simple: folder selection triggers scanning automatically.
2. Make baseline inventory available regardless of optional analysis settings.
3. Keep Duplicate Detection and Taxonomy independent so either can run alone or both can run together.
4. Use deterministic logic for exact duplicate identification and extension-based categorization.
5. Require explicit user approval before file-moving operations.
6. Keep the current implementation independent of cloud services and AI APIs.

## 2. High-level architecture

```mermaid
flowchart TB
    subgraph Presentation[Presentation layer — PySide6]
      MW[Main window]
      SD[Settings dialog]
      SR[Scan results tabs]
      RD[Taxonomy review dialog]
    end
    subgraph Application[Application coordination]
      SW[Scan worker]
      SET[Settings store]
    end
    subgraph Domain[Core processing]
      SC[Scanner]
      DD[Duplicate detector]
      TX[Taxonomy engine]
      FO[File operations]
    end
    subgraph Persistence[Local persistence]
      CFG[Settings JSON]
      J[Latest undo journal]
      FS[User-selected filesystem folder]
    end
    MW --> SW
    MW --> SD
    SD --> SET
    SET --> CFG
    SW --> SC
    SC --> DD
    SC --> TX
    DD --> SR
    TX --> SR
    SR --> RD
    RD --> FO
    FO --> FS
    FO --> J
    J --> FO
```

## 3. Component responsibilities

| Module | Responsibility | Does not do |
|---|---|---|
| `main.py` | Creates the Qt application and main window. | File analysis or filesystem mutation. |
| `foldorg/ui/main_window.py` | Main window, folder selection, worker lifecycle, summary and results tabs. | Implement duplicate or taxonomy rules. |
| `foldorg/ui/settings_dialog.py` | Presents and collects the two optional analysis settings. | Persist settings directly. |
| `foldorg/ui/review_dialog.py` | Lets the user select proposed taxonomy moves for approval. | Move files directly. |
| `foldorg/core/scanner.py` | Builds the baseline inventory from filesystem metadata. | Read document content for semantic interpretation. |
| `foldorg/core/duplicate_detector.py` | Groups exact duplicates using size as a prefilter and SHA-256 as the content comparison. | Delete duplicates. |
| `foldorg/core/taxonomy.py` | Maps extensions to categories and proposes relative destinations. | Move files or overwrite destinations. |
| `foldorg/core/file_operations.py` | Validates and applies approved moves; records created directories; performs undo. | Decide which files should be organized. |
| `foldorg/core/settings_store.py` | Loads and saves analysis preferences and the latest undo state. | Contain user interface logic. |

## 4. Scan behavior

Every folder selection starts a baseline inventory scan. Optional analyses are then conditionally executed:

| Duplicate Detection | Taxonomy | Result |
|---|---|---|
| Off | Off | Inventory only |
| On | Off | Inventory plus exact duplicate groups |
| Off | On | Inventory plus taxonomy categories and proposed moves |
| On | On | Inventory plus both independent analyses |

The scan worker runs outside the UI thread so the main window remains responsive while scanning and hashing.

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

The planner preserves the existing relative subfolder path under the category. Unknown file types are reported as uncategorized and are not moved automatically.

## 7. File-operation safety boundary

The taxonomy engine only proposes moves. The review dialog collects the user's approval. The file-operation layer then:

- Resolves and validates source and destination paths against the selected root.
- Verifies source files still exist.
- Refuses existing destination conflicts.
- Stages source files before moving them to approved destinations.
- Records which destination directories did not exist before the operation.
- Supports undo by restoring files and deleting only recorded created directories that remain empty.

This is a best-effort local filesystem transaction, not a full ACID transaction. Future work should expand crash recovery, journal durability, and rollback testing.

## 8. Persistence

Settings and the latest undo batch are stored in the current user's application data directory, not in the repository working tree. This keeps personal configuration and local operation state out of Git.

## 9. AI integration boundary

The current version does not require an LLM. Exact duplicate detection and extension-based taxonomy are more predictable as deterministic algorithms. A future local AI service (for example, through Ollama) should be isolated behind a service interface and used only for tasks where semantic reasoning adds value. AI output must remain advisory and pass validation before it can become an operation proposal.
