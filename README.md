# VisitAgent | عامل ثبت بازدید و بازرسی

VisitAgent is an offline-first Windows desktop application intended to help prepare, organize, enter, and report visit/inspection program data in an internal intranet system.

> **Development status:** local desktop prototype. Program creation/listing, per-program workflow checkpoints, the organization section, and group personnel management are implemented against local SQLite. The intranet workflow has not yet been connected or tested because the target system's actual pages, controls, and validation rules have not been inspected. A successful Windows build has not yet been verified.

## Target environment

- Development: Windows + Python 3.13
- Deployment target: Windows 10, 64-bit
- Network: office intranet only; no dependency on public internet at runtime
- Browser: Google Chrome already used by the operator
- Account: standard user; the application must not require Administrator privileges
- CAPTCHA: always solved manually by the operator

## Planned capabilities

- Create and manage one program or a sequential batch of programs.
- Save each program and its source files locally so work can resume after the app closes or the intranet disconnects.
- Enter program code, visitor/visited units, dates, program type, visit/inspection type, and personnel codes.
- Extract text and tables from DOCX, XLSX, PPTX, and text-based PDF files into a reviewable preview before any portal submission. Scanned PDFs and images are detected and passed to the optional local Tesseract OCR adapter. OCR requires a local Tesseract executable plus the Persian `fas.traineddata` model; these runtime assets are not yet bundled in the Windows artifact.
- Handle inspection checklist rows in batches of five, verifying each save.
- For visit programs, the local report section accepts scanned image files; for inspection programs, it accepts common Word, Excel, PowerPoint, PDF, and image files. The original file is copied into that program's local folder and indexed by SHA-256. Portal upload is not implemented yet.
- Generate searchable reports with combined filters and Excel export. PDF export and printing are planned for a later reporting increment.
- Stop safely on an uncertain or failed portal step; never assume a submission succeeded without checking the portal state.

## Important data rules

- For an inspection checklist, the source table is expected to contain: row number, checklist text, score, execution quality, own-unit share, superior-unit share, and notes.
- For agreements, extract and submit only the agreement description. The source columns for executing unit and deadline are intentionally ignored in the portal entry workflow.
- For visit-type programs, there is no inspection checklist entry; that section is skipped.
- Ground travel is the default in the organization section; supervision duration defaults to one day and distance is optional.
- A visit-type program automatically marks the review step as skipped in the local workflow.
- Workflow step states and organization details are stored per program in SQLite. Group personnel codes can be added, edited, and removed locally.
- Agreement follow-up defaults to "does not need follow-up", but remains editable.

## Development

Create a Python 3.13 virtual environment, then install:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run the desktop shell:

```powershell
python -m visitagent.app
```

Run tests:

```powershell
python -m pytest
```

A GitHub Actions workflow runs tests and creates a Windows x64 PyInstaller folder artifact. The artifact is a development build until the portal integration and offline deployment tests are complete.

## Security and privacy

- Never commit real personnel numbers, credentials, CAPTCHA values, screenshots, or internal office documents.
- Local program records and source documents must stay outside the Git repository.
- Do not store portal passwords in source code or logs.
- The application must not bypass CAPTCHA or portal authorization controls.

## Current local prototype

- The application stores its database under `D:\VisitAgent\Data\visitagent.sqlite3` when that location is writable.
- If the D: location is unavailable, it falls back to `%USERPROFILE%\AppData\Local\VisitAgent\Data`.
- Each program receives seven local workflow checkpoints: organization, group, review, agreements, commendations, discipline, and report.
- The organization section stores travel mode, supervision duration, and optional distance.
- Commendation and discipline records are stored independently from the group roster, with their article number, personnel code, issuer/approver, and reason.
- Group personnel codes are stored per program and role, with duplicate prevention and edit/delete operations.
- Commendation and discipline records can be added, edited, and deleted locally. Commendations use article 113 and discipline uses article 116; issuer/approver defaults to «فرمانده» and the reason is required.
- Report files are copied into a per-program folder under the local Data directory and indexed in SQLite with a SHA-256 digest. Duplicate report content is detected within the same program. Visit programs accept scanned images; inspection programs accept common Word, Excel, PowerPoint, PDF, and image files. Local storage does not mean the file was uploaded to the intranet portal.
- Agreements can be added, edited, and deleted locally. Follow-up defaults to "no" and can be changed per agreement.
- The agreement UI accepts manual descriptions and can import DOCX tables after showing a confirmation preview. It reads only the explicitly labeled «شرح توافق» column; executing-unit and deadline columns are ignored. Imported items default to no follow-up.
- Inspection programs can store a review target and checklist rows locally. Score is validated from 0 to 100 and execution quality from 0 to 4; own/superior rank values are preserved as text because their exact portal rules have not yet been confirmed.
- Review date is constrained to the program end date. Visit programs cannot create review targets and their review section is hidden.
- These local controls do not submit data to the intranet portal. The report section currently stores the original file locally only; it does not upload it.

## Architecture (planned)

- PySide6 desktop UI
- SQLite local database
- Playwright browser automation, after the portal DOM and workflow are inspected
- Document extraction for DOCX, XLSX, PPTX, and PDF; offline Persian OCR integration is the next implementation increment
- PyInstaller Windows build

## Release readiness checklist

- [ ] Inspect and document real intranet portal pages and selectors
- [ ] Implement and test each portal section against a safe test record
- [ ] Add robust checkpoints and duplicate-submission protection
- [ ] Validate DOCX/XLSX/PDF/scanned-image extraction with representative samples
- [ ] Complete combined report filters and Excel/PDF exports
- [ ] Build and test on Windows 10 x64 without Administrator access
- [ ] Verify runtime operation with public internet disconnected


## Advanced local reporting

- Combined filters include program code, visitor and visited units, date-range overlap, program type, visit/inspection type, group personnel, commendation personnel, discipline personnel, and derived completion state (complete, incomplete, or error).
- Filtered results can be exported to right-to-left Excel and PDF files or sent to the printer. PDF layout uses Qt's text engine; final font/layout validation remains part of Windows deployment testing.


## Per-program agent section selection

- The first program-entry screen provides checkboxes for organization, group, review, agreements, commendations, discipline, and report.
- Defaults are enabled for every section except commendations and discipline.
- The selection is saved per program in SQLite. Disabled sections are marked skipped and their section editors are hidden in the local workflow.
- Re-enabling a section that was skipped by this selection returns it to pending. A visit program's review step remains skipped by program type.
- This is local workflow selection behavior; actual portal submission automation is not yet connected or verified.


## Visual interface

- Persian-first right-to-left layout with a coordinated blue, teal, green, purple, and orange palette.
- Rounded cards, high-contrast interactive buttons, visible hover/pressed/focus states, and clear table selection.
- Input controls use consistent spacing, borders, and focus treatment.
- The application selects an installed Vazirmatn/Vazir font when available, with Segoe UI/Tahoma fallbacks for offline Windows systems.
- Workflow and reporting dialogs share the same application theme and semantic action icons.


## Document extraction engine

- The local extraction API reads DOCX paragraphs/tables, XLSX worksheet values, PPTX slide text/tables, and text-based PDF pages.
- Extraction output is normalized into ordered sections and includes source path, file type, warnings, and an OCR-needed flag.
- Scanned PDF pages and image files are detected but not yet OCR-processed. The OCR adapter runs locally with no network calls. The next increment must bundle and verify the Windows Tesseract runtime and Persian language data for turnkey offline use.
- Legacy binary Office formats (.doc, .xls, .ppt) are not supported by this first extraction engine; convert them to DOCX, XLSX, or PPTX before importing.
- The OCR adapter searches the app's `resources/ocr` folders first, then a local Tesseract installation; it requires `fas.traineddata` and reports a clear warning when either asset is missing.
- The extractor is read-only and does not submit or modify portal records.
