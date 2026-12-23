# Foldorg Development Roadmap

This roadmap distinguishes current prototype capabilities from future work. Items below are plans, not claims that the feature is already implemented.

## Milestone 1 — Local desktop foundation

**Current prototype scope**

- [x] PySide6 desktop shell and normal resizable window
- [x] Persistent Duplicate Detection and Taxonomy preferences
- [x] Automatic scan after folder selection
- [x] Baseline file inventory
- [x] SHA-256 exact duplicate detection
- [x] Deterministic extension-to-category taxonomy
- [x] Combined analysis behavior
- [x] Review and approval for taxonomy moves
- [x] Multi-operation undo history with conservative empty-folder cleanup
- [x] Core unit tests for scan, duplicates, taxonomy, apply, and undo safeguards

## Milestone 2 — Reliability and usability

- [ ] Add scan cancellation and more detailed progress reporting
- [ ] Improve handling of permissions, locked files, junctions, and symbolic links
- [ ] Add stronger race-condition and rollback tests
- [ ] Add a durable multi-operation history with recovery after interrupted operations
- [ ] Improve accessibility, keyboard navigation, and responsive layout
- [ ] Add safe sample data and polished screenshots

## Milestone 3 — Advanced organization assistance

- [x] Large-file and low-disk-space report
- [x] Add an optional OpenAI API adapter, with the API key stored in Windows Credential Manager
- [x] Send file metadata and opt-in text excerpts, with a preview and per-file exclusion before sending
- [x] Let the AI propose a naming convention, file names, and folder names based on the folder's contents
- [x] Validate all AI responses against a strict schema and selected-folder boundaries
- [x] Keep AI recommendations advisory; require review and approval for filesystem changes

## Milestone 4 — Release engineering

- [ ] Add a Windows packaging pipeline
- [ ] Produce and test an installer on a clean Windows machine
- [ ] Add application versioning and release notes
- [ ] Add signing and update strategy decisions
- [ ] Complete privacy, security, and user documentation

## Explicitly out of scope for the current product definition

- Version Management
- Renaming without user approval
- Automatic duplicate deletion
- Uploading whole files to a cloud service
