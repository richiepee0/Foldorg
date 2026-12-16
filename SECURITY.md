# Security Policy

## Scope

Foldorg operates on folders selected by the user. Bugs that could cause files to be moved outside the selected folder, overwritten, lost, or exposed are security-relevant and should be reported privately.

## Reporting a concern

Please do not publish sensitive exploit details in a public issue. Use GitHub's private vulnerability reporting feature if it is enabled for this repository. If it is not enabled, contact the repository owner privately through their GitHub profile.

## Current safety model

- The current prototype performs local processing and does not send file contents to a remote API.
- The scanner collects file metadata; duplicate detection reads bytes only to calculate hashes for candidate files.
- Duplicate Detection never deletes files.
- Taxonomy changes require explicit user review and approval.
- Existing destination conflicts are rejected rather than overwritten.
- Undo only removes directories recorded as created by Foldorg and only when they are empty.

Foldorg is an early prototype. Do not use it as the only protection for important files; keep backups and test with disposable folders.
