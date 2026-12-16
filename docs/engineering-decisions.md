# Engineering Decisions

This file records important implementation choices and why they were made.

## Deterministic algorithms before AI

Duplicate detection is based on file-content SHA-256 hashes. Taxonomy is based on a documented extension-to-category mapping. These tasks do not need an LLM, and deterministic implementations are easier to test and explain.

## Baseline inventory always runs

The scan inventory is the foundation of every scan. Duplicate Detection and Taxonomy are optional analyses, not prerequisites for seeing the contents of a selected folder.

## Independent optional analyses

Duplicate Detection and Taxonomy run independently. Enabling both should produce both sets of findings without one feature suppressing the other.

## Review before mutation

Taxonomy produces a proposed move list. The user reviews and approves selected operations before the file-operation layer is called.

## Never delete duplicates automatically

Duplicate detection is informational. Deletion is intentionally excluded from the current behavior because an identical file may still be important in its current context.

## Conflict means stop, not overwrite

Existing destination files and ambiguous destination collisions are surfaced as conflicts. The application does not silently overwrite or invent a new filename.

## Keep user state out of the repository

Preferences and the latest undo journal are stored in the operating system's application data directory. Runtime state, user data, virtual environments, and local logs must not be committed to Git.
