# AI-Based Intelligent Contract Obligation Tracker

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

## Windows setup (PowerShell)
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

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## Windows setup (Command Prompt)
```bat
cd contract_obligation_tracker
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python app.py
```

## Optional spaCy English model
The app still works without the model. To enable extra entity extraction:
```bash
python -m spacy download en_core_web_sm
```

## MySQL configuration
Create a database and set in `.env`:
```env
DATABASE_URL=mysql+pymysql://USERNAME:PASSWORD@HOST:3306/contract_tracker
```
Install the MySQL driver:
```bash
pip install pymysql
```
Never commit `.env` or real credentials.

## Reminder job
In-app reminders are generated when the Notifications page is opened. For a daily scheduled reminder sweep, run:
```bash
flask --app app check-reminders
```
Schedule this command daily using Windows Task Scheduler or your production scheduler. Email SMTP settings are included in `.env.example` for a future email delivery extension; this starter currently creates in-app reminders.

## Important limitations
- Baseline extraction uses text patterns and keyword-based NLP plus optional spaCy entities. It is not a legal-grade language model and does not guarantee all obligations, dates, amounts, or parties are found.
- Scanned/image-only PDFs need OCR; this starter reports little/no text when the PDF has no embedded text. OCR is not enabled by default.
- Always verify extracted findings against the signed source contract. This software does not provide legal advice.
- For production, set a strong SECRET_KEY, disable debug mode, use persistent private object storage for uploads, configure HTTPS, backups, rate limiting, CSRF protection, and a managed database.

## Deployment
A basic Gunicorn start command is:
```bash
gunicorn app:app
```
Set environment variables in Render. SQLite local files are not suitable for ephemeral production hosting; configure managed MySQL and persistent private file storage.
