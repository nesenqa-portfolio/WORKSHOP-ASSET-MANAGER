# Workshop Asset Manager

English · [Versión en español](README.md)

A local asset and activity management system for technical training workshops. This repository is a generic portfolio edition: it preserves the project's functionality without identifying the institution or sharing actual inventory, staff, internal documentation or operational records.

## Context and problem

The idea behind this project came from analysing the operation of a practical training workshop where several instructors share a central store of tools, machines and equipment. When equipment becomes damaged, is returned in poor condition, or is used during an activity outside its intended scope, it can be difficult to reconstruct what happened if there are only handwritten notes or inconsistent records.

I wanted to design a system that makes it possible to identify which resources are available, which are in use, who checked them out, for what activity and in what condition they were returned. I also wanted to differentiate the activities an instructor is authorised to perform depending on the programme or major they teach, without unnecessarily restricting access to shared tools.

The aim is to reduce errors and improve traceability, not to assign blame automatically or replace physical inspection. Observations, history and the surrounding circumstances must be considered when reviewing an incident.

## Features

| Module | Implementation |
|---|---|
| Access | Administrator and instructor accounts; mandatory change of temporary passwords, logout and inactivity expiry. |
| Inventory | Resource types and individually identified units with unique internal codes, location, condition and status. Partial-code or name/model search. |
| Academic planning | Terms with validity dates, programmes/majors, modules, tasks and instructor-to-workstation assignments. |
| Permissions | Authorised activities by programme; general access to units by default, with optional instructor-specific restrictions. |
| Activities | Drafts, resource selection, immediate expiring reservations, checkout, additional checkout, partial returns and activity closure or pending status. |
| Incidents | Record discrepancies, damage or loss; block units for review; request clarification and register resolutions or maintenance. |
| History | Checkout and return events, status changes, appended corrections and preservation of previous asset codes. |
| Reports | Six-sheet Excel export, CSV files and optional Streamlit analysis viewer. Custody duration is calculated per unit. |
| Persistence | SQLite transactions, revision control, retry receipts and consistent backups, with recovery into a separate folder. |

## Workflow

1. The administrator sets up workshop identity, periods, workstations, programmes, tasks, instructors and inventory.
2. An instructor signs in and selects an authorised activity within their programme.
3. The instructor selects resources and identifies individual units by their physical internal codes, then reserves or checks them out.
4. The instructor records each returned unit and its condition. Units reported as defective are blocked for review.
5. The instructor closes the activity or records pending work. The administrator can inspect incidents, history and reports.

The codes may correspond to existing physical labels; the user enters and selects them on screen. This edition does not implement barcode-reader or RFID integration. It does not schedule future reservations or calculate curriculum progress; it records manually authorised tasks.

## Architecture

```text
Local browser (HTML + CSS + JavaScript)
          |
      Flask / Waitress (API and sessions)
          |
      operaciones.py (business rules and access control)
          |
      SQLite (schema.sql, db.py)
           ├── Event history and asset states
           ├── Backup/recovery
           └── Excel / CSV -> optional Streamlit viewer
```

- `iniciar.py`: local service launcher and demo/operation mode selection.
- `servidor.py`: API, sessions and request validation.
- `operaciones.py`: availability, permissions and transactional business logic.
- `db.py`, `schema.sql`: persistence, schema, configuration and backup.
- `demo.py`: fictional records, generated exclusively in demo mode.
- `static/`: administrator and instructor interfaces and generic visual assets.
- `reportes.py`, `analisis.py`, `recuperar.py`: reporting, report viewer and recovery.
- `tests/`: unit/integration tests and an optional browser functional test.

## Run locally

Requirements: Python 3.12, space for a virtual environment, and an internet connection for the initial dependency installation. On Windows, open a terminal from the repository folder:

```powershell
py -3.12 preparar.py --demo
```

The installer creates `.venv`, installs dependencies and opens the browser. On Linux or macOS, use Python 3.12:

```bash
python3.12 preparar.py --demo
```

The demo service runs at <http://127.0.0.1:8621>. Select **Instructor A** or **Admin** and then **Ingresar** (Sign in). The prefilled accounts and credentials are fictional, generated at service startup and demo-only. To run again, use the interpreter in `.venv`:

```bash
python iniciar.py --demo
```

For a fresh installation without demo records, use `python iniciar.py` and create the administrator on first launch (port 8620). Use `--puerto N` for a custom port or `--sin-navegador` to avoid opening a browser automatically. The timezone defaults to UTC and can be configured with the `WORKSHOP_TIMEZONE` environment variable and an IANA timezone.

For the optional report viewer, install `requirements-analisis.txt` in the virtual environment and run `python -m streamlit run analisis.py` (port 8622). Select the Excel workbook previously exported by an administrator.

### Tests

From the repository root with dependencies installed:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

The optional browser test, `python tests/navegador.py`, requires Playwright and Chromium. It runs against a temporary copy, never against operational records.

Validation for this edition: 22 unit/integration tests passed, and actual server startup was verified in both demo and fresh-installation modes through HTTP requests. JavaScript source passed syntax checking. The automated visual browser test remains to be verified in an environment with an available Chromium executable.

## Scope and privacy

- The application was designed for a shared local terminal. It has no institutional integration, remote access or centrally managed authentication. It uses one active session per service.
- The demo and a fresh operational database are generated locally and stored separately. No actual database, report, operational password, institutional logo, inventory or user history is included.
- Operational passwords are stored as hashes, and the API checks authorisation, record revisions and account changes. Databases and reports are not independently encrypted; deployment requires suitable operating-system access controls, backup management and protected storage.
- The app preserves events and custody records. It cannot detect unregistered physical use or prove responsibility for incidents by itself. It is not a predictive maintenance system.
- Lucide icons and the Manrope font are distributed with their licence notices in `static/`.

This portfolio edition demonstrates the design and implementation of a traceable workshop workflow in an applied engineering context. It is not represented as a certified or institutionally deployed product.
