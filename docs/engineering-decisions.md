# Engineering Decisions

This file records important implementation choices and why they were made.

## Deterministic algorithms before AI

Duplicate detection, Taxonomy, and name cleanup follow fixed rules. These tasks do not need an LLM, and deterministic implementations are easier to test and explain.

## Tidier names are always proposed

Every scan offers cleaner file names, even with both settings off, so there is no extra option to manage. Nothing is renamed until the user approves.

## Independent optional analyses

Duplicate Detection and Taxonomy can each be turned on or off without affecting the other.

## Review before mutation

The planner produces a proposed change list. The user reviews and approves it before the file-operation layer is called.

## Set duplicates aside, never delete them

Extra copies are moved to a `Duplicates` folder, and one copy stays. Deletion is excluded because an identical file may still be important.

## Leave code alone

Moving or renaming source files breaks imports and builds. Code files stay where they are, and folders holding a project are left untouched.

## Never overwrite

A name clash is resolved with a numbered name that is visible in the preview before anything changes.

## Keep user state out of the repository

Preferences and the undo history are stored in the operating system's application data directory. Runtime state, user data, virtual environments, and local logs must not be committed to Git.
