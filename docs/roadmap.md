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
- [x] Latest-batch undo with conservative empty-folder cleanup
- [x] Core unit tests for scan, duplicates, taxonomy, apply, and undo safeguards

## Milestone 2 — Reliability and usability

- [ ] Add scan cancellation and more detailed progress reporting
- [ ] Improve handling of permissions, locked files, junctions, and symbolic links
- [ ] Add stronger race-condition and rollback tests
- [ ] Add a durable multi-operation history with recovery after interrupted operations
- [ ] Improve accessibility, keyboard navigation, and responsive layout
- [ ] Add safe sample data and polished screenshots

## Milestone 3 — Advanced organization assistance

- [ ] Define use cases where semantic AI adds value beyond deterministic rules
- [ ] Add an optional local AI service adapter (for example, Ollama)
- [ ] Validate all AI responses against a strict schema and selected-folder boundaries
- [ ] Keep AI recommendations advisory; require review and approval for filesystem changes

## Milestone 4 — Release engineering

- [ ] Add a Windows packaging pipeline
- [ ] Produce and test an installer on a clean Windows machine
- [ ] Add application versioning and release notes
- [ ] Add signing and update strategy decisions
- [ ] Complete privacy, security, and user documentation

## Explicitly out of scope for the current product definition

- Version Management
- Smart Renaming
- Automatic duplicate deletion
- Cloud upload of users' files
