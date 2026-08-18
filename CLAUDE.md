# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

OpenKM Desktop is a Python/CustomTkinter desktop client for OpenKM Community 6.3.x document management servers. It provides a GUI for browsing, uploading, downloading, and managing documents with version control.

## Running and Building

```bash
# Run in development
python main.py

# Install dependencies
pip install -r requirements.txt
pip install tkinterdnd2  # Optional: enables drag & drop uploads

# Build standalone EXE + NSIS installer (Windows)
build.bat

# Manual PyInstaller build
pyinstaller --onefile --windowed --name "OpenKM Desktop" main.py
```

## Architecture

Three core files:

- **`main.py`** — All GUI logic (~1,400 lines). Three windows: `LoginWindow` (auth), `MainWindow` (main interface), `VersionWindow` (version history viewer).
- **`api.py`** — `OpenKMClient` class wrapping the OpenKM REST API. Handles auth, folders, documents, versioning, and trash.
- **`config.py`** — Reads/writes user credentials to a local config file (base64-encoded).

**Data flow:** `LoginWindow` authenticates and creates an `OpenKMClient` instance, which is passed to `MainWindow`. All server interactions go through `OpenKMClient`.

**MainWindow layout:** Left panel = folder tree, right panel = document list with metadata. Uploads via drag & drop (requires tkinterdnd2) or file dialog.

## Key Patterns

- The app targets OpenKM 6.3.x REST API endpoints (`/openkm/services/rest/...`).
- Document versioning uses checkout/checkin flow — documents must be checked out before editing and checked in after.
- `tkinterdnd2` import is wrapped in a try/except; the app runs without it but drag & drop is disabled.
- The build output is a single `OpenKM Desktop.exe` suitable for distribution without installation.

## Integration Tests

Manual test scripts exist but have no runner:
- `test_create.py` — folder creation
- `test_password.py` — password change
- `test_rename.py` — rename operations

These require a live OpenKM server and must be configured with credentials before running.
