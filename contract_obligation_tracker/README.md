# AI-Based Intelligent Contract Obligation Tracker

**Live Website:** https://ai-based-intelligent-contract-obligation-ixzj.onrender.com

A Flask application for private contract libraries, document text extraction, AI-assisted obligation discovery, task tracking, reminders, and reporting.

## Features

- User registration, login, logout and per-user data isolation
- PDF and DOCX upload and text extraction
- Transparent baseline NLP/pattern-based clause and obligation discovery
- Optional spaCy named-entity enrichment
- Contract metadata editing and original-file download
- Obligation CRUD/status updates
- In-app deadline reminders
- Dashboard, activity history, profile and CSV export
- SQLite by default; MySQL can be configured through `DATABASE_URL`

## Requirements

- Python 3.10+
- VS Code (optional)
- Internet connection for Bootstrap and Google Fonts CDN assets

## Windows Setup (PowerShell)

```powershell
cd contract_obligation_tracker
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

Open http://127.0.0.1:5000

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## Windows Setup (Command Prompt)

```cmd
cd contract_obligation_tracker
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python app.py
```

## Optional spaCy English Model

The app works without this model. To enable additional entity extraction:

```bash
python -m spacy download en_core_web_sm
```

## MySQL Configuration

Create a database and set the following in `.env`:

```text
DATABASE_URL=mysql+pymysql://USERNAME:PASSWORD@HOST:3306/contract_tracker
```

Install the MySQL driver:

```bash
pip install pymysql
```

Never commit `.env` or real credentials.

## Reminder Job

In-app reminders are generated when the Notifications page is opened. For a daily scheduled reminder sweep, run:

```bash
flask --app app check-reminders
```

Schedule this command daily using Windows Task Scheduler or your production scheduler.

## Important Limitations

- Baseline extraction uses text patterns and keyword-based NLP plus optional spaCy entities. It is not a legal-grade language model.
- Scanned/image-only PDFs need OCR, which is not enabled by default.
- Always verify extracted findings against the signed source contract. This software does not provide legal advice.
- For production, configure a strong SECRET_KEY, persistent private object storage, HTTPS, backups, rate limiting, CSRF protection, and a managed database.

## Deployment

This application can be deployed using Render.

**Gunicorn Start Command:**

```bash
gunicorn app:app
```

SQLite local files are not suitable for ephemeral production hosting. Configure a managed database and persistent private file storage for production.
