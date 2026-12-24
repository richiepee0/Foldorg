# Security Policy

## Scope

Foldorg operates on folders selected by the user. Bugs that could cause files to be moved outside the selected folder, overwritten, lost, or exposed are security-relevant and should be reported privately.

## Reporting a concern

Please do not publish sensitive exploit details in a public issue. Use GitHub's private vulnerability reporting feature if it is enabled for this repository. If it is not enabled, contact the repository owner privately through their GitHub profile.

## Current safety model

- Scanning and analysis run locally. Optional AI planning sends the folder name, relative file paths, sizes, dates, user instructions, and opt-in text excerpts to the OpenAI API only after the user chooses to use AI. The data can be reviewed and files excluded first.
- AI replies are treated as untrusted and validated before the user sees them.
- Applying removes folders left empty by the moves; undo recreates them.
- The API key is kept in Windows Credential Manager. Never commit a key.
- Saved AI replies, which contain suggested file and folder names, are stored in the user's app data folder.
- The scanner collects file metadata; duplicate detection reads bytes only to calculate hashes for candidate files.
- Duplicate Detection never deletes files.
- Taxonomy changes require explicit user review and approval.
- Existing files are never overwritten; clashes get a numbered name or are skipped.
- Undo only removes directories recorded as created by Foldorg and only when they are empty.

Foldorg is an early prototype. Do not use it as the only protection for important files; keep backups and test with disposable folders.
