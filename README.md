# VisitAgent | عامل ثبت بازدید و بازرسی

VisitAgent is an offline-first Windows desktop application intended to help prepare, organize, enter, and report visit/inspection program data in an internal intranet system.

> **Development status:** local desktop prototype with a synthetic offline demo record. The local workflow and section editors are implemented against SQLite. The intranet workflow has not yet been connected or tested because the target system's actual pages, controls, and validation rules have not been inspected. The latest commit's Windows build is awaiting CI verification.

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
- Read Word (`.docx`) files only in the review/review-target and agreements sections. Extracted data is shown for operator confirmation before local registration. The report section does not read or extract file contents.
- Handle inspection checklist rows in batches of five, verifying each save.
- Report attachments are selected on the first program-entry screen and assigned to that program. Common image formats (JPG, PNG, BMP, TIFF, WebP, GIF), Word, Excel, PowerPoint, PDF, text, CSV, RTF, and OpenDocument files (ODT/ODS/ODP) are stored unchanged; no report content is parsed. The file is prepared for the later portal upload step, which is not implemented yet.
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
- Report files are selected on the first program-entry screen, copied unchanged into a per-program folder under the local Data directory, and indexed in SQLite with a SHA-256 digest. Common image formats, Word, Excel, PowerPoint, PDF, text, CSV, RTF, and OpenDocument files are accepted regardless of program type. The report file is never parsed; local storage does not mean it was uploaded to the intranet portal.
- Agreements can be added, edited, and deleted locally. Follow-up defaults to "no" and can be changed per agreement.
- The agreement UI accepts manual descriptions and can import DOCX tables after showing a confirmation preview. It reads only the explicitly labeled «شرح توافق» column; executing-unit and deadline columns are ignored. Imported items default to no follow-up.
- Inspection programs can store a review target and checklist rows locally. Score is validated from 0 to 100 and execution quality from 0 to 4; own/superior rank values are preserved as text because their exact portal rules have not yet been confirmed.
- Review date is constrained to the program end date. Visit programs cannot create review targets and their review section is hidden.
- These local controls do not submit data to the intranet portal. The report section currently stores the original file locally only; it does not upload it.

## Architecture (planned)

- PySide6 desktop UI
- SQLite local database
- Playwright browser automation, after the portal DOM and workflow are inspected
- Word (`.docx`) extraction limited to the review and agreements workflows
- PyInstaller Windows build

## Release readiness checklist

- [ ] Inspect and document real intranet portal pages and selectors
- [ ] Implement and test each portal section against a safe test record
- [ ] Add robust checkpoints and duplicate-submission protection
- [ ] Validate Word extraction for review and agreements with representative samples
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


## File handling rules

- Only two workflow areas read Word documents: review/checklist and agreements. The extracted fields must be presented for operator review before local saving or portal entry.
- Agreement import reads only the explicitly labeled «شرح توافق» column. Executing-unit and deadline columns are ignored.
- Review documents are restricted to Word (`.docx`). Until the actual template is available, the app offers a read-only preview of paragraphs and table cells; it does not guess score/description mappings or save extracted review values.
- Report files are selected on the first program-entry screen and assigned to that program. Supported attachments include JPG/PNG/BMP/TIFF/WebP/GIF, Word, Excel, PowerPoint, PDF, TXT, CSV, RTF, and ODT/ODS/ODP formats.
- Report files are copied unchanged into the program's local folder and indexed by SHA-256. Their contents are not read, extracted, OCR-processed, or modified.
- Local report storage only prepares the file for the report step. Actual intranet upload remains unimplemented until portal pages and selectors are inspected and tested.

## Offline demo mode

1. Open the **برنامه‌های ذخیره‌شده** tab.
2. Select **ساخت پرونده نمونه آزمایشی**.
3. Open the generated record with code `DEMO-1405-001`.
4. Explore all seven workflow sections using synthetic sample data.

The demo record contains no real personnel information and never connects to the office portal. It includes a sample report text file stored locally without reading or parsing its content. The report step intentionally remains in progress because no intranet upload has taken place. Repeated clicks reuse the existing demo record rather than creating duplicates.

## Windows test build

The GitHub Actions workflow runs tests and builds both the onedir package and a single-file portable EXE. Download the artifact named `VisitAgent-Windows-x64` from a successful workflow run. The single-file EXE is easier to copy; the onedir package is useful for troubleshooting. Treat both as test builds until portal integration and offline deployment tests are complete.