# CampusConnect

CampusConnect is a Flask-based campus issue reporting and tracking system.
It helps students submit campus problems and allows staff to manage issue resolution by department.

## What This App Does

- Students can report campus issues with location and description.
- The app auto-classifies each issue into a category using keyword matching.
- The app auto-assigns each issue to a department (Facilities, Housekeeping, IT Support, etc.).
- The app auto-calculates priority (High, Medium, Low) based on issue text.
- A tracking ID is generated for each report (`CC-<issue_id>`).
- Students can track progress using the tracking ID.
- Staff can log in, view department issues, and update status.
- Dashboard metrics show counts of Pending, In Progress, and Resolved issues.

## Tech Stack

- Python 3.11+
- Flask
- Flask-SQLAlchemy
- Flask-Migrate (Alembic)
- SQLite (default database)
- Jinja2 templates
- Bootstrap 5

## Project Structure

- `app.py`: Main Flask app, models, routes, and business logic
- `templates/`: Frontend pages (landing, student form, staff dashboard, etc.)
- `migrations/`: Alembic migration environment and revision scripts
- `requirements.txt`: Python dependencies (UTF-16 encoded file)

## Core Features

### 1. Student Issue Submission
Students submit:
- Name
- Student ID
- Description
- Location

On submit, the app:
- Detects category from description keywords
- Maps category to department
- Computes priority
- Saves record to database
- Returns tracking page with progress bars

### 2. AI-like Auto Classification
Issue descriptions are matched against keyword groups:
- Infrastructure
- Cleanliness
- Safety
- IT
- Transport

Fallback:
- Category: `General`
- Department: `Administration`

### 3. Priority Detection
- `High`: if urgent/safety-related keywords are found
- `Medium`: if description is long (more than 100 chars)
- `Low`: otherwise

### 4. Tracking System
- Tracking format: `CC-<id>`
- Students can track issue progress from the home page or submission page
- Progress API returns department-level percentages for:
  - Pending
  - In Progress
  - Resolved

### 5. Staff Authentication and Dashboard
- Staff log in with username/password
- Dashboard is filtered to staff department
- Staff can:
  - Search issues
  - Filter by status/category
  - Update issue status via AJAX
- Stats cards show live count summary

### 6. Admin Data View
- A simple admin database page displays:
  - All issues
  - All staff
  - Category-specific issue tables

## Database Models

### Issue
- `id` (PK)
- `student_name`
- `student_id`
- `description`
- `location`
- `category`
- `department`
- `priority`
- `status` (default: `Pending`)
- `date_reported`
- `image_url` (currently optional and not used in forms)

### Staff
- `id` (PK)
- `username` (unique)
- `password_hash`
- `department`

## Default Staff Accounts (Auto Seeded)
When the app starts and no staff records exist, these users are created:

- Username: `infra_staff`, Password: `1234`, Department: `Facilities`
- Username: `clean_staff`, Password: `1234`, Department: `Housekeeping`
- Username: `it_staff`, Password: `1234`, Department: `IT Support`

## Route Map

### Page Routes
- `GET/POST /landing` - College selection page
- `GET /` - Home page (requires college session)
- `GET /student` - Student issue form
- `GET/POST /staff-login` - Staff login
- `GET /staff-logout` - Staff logout
- `GET /staff` - Staff dashboard
- `GET /admin-db` - Simple admin DB view

### Action/API Routes
- `POST /submit-issue` - Create a new issue
- `GET /track-progress/<tracking_id>` - Return tracking JSON
- `POST /update-status/<issue_id>` - Update status (JSON body)

## Setup Instructions

### 1. Clone Repository
```bash
git clone https://github.com/faiza55fz/campusConnect.git
cd campusConnect
```

### 2. Create and Activate Virtual Environment
Linux/macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
Because `requirements.txt` is UTF-16 encoded, use one of these options.

Option A (recommended): convert once, then install:
```bash
iconv -f UTF-16LE -t UTF-8 requirements.txt > requirements-utf8.txt
pip install -r requirements-utf8.txt
```

Option B: install packages directly one-by-one from the list in this README.

### 4. Configure Flask Environment
Linux/macOS:
```bash
export FLASK_APP=app.py
export FLASK_ENV=development
```

Windows PowerShell:
```powershell
$env:FLASK_APP = "app.py"
$env:FLASK_ENV = "development"
```

### 5. Initialize Database
Simple start (works because app auto-creates tables):
```bash
python app.py
```

Migration-based setup (recommended for team/project workflows):
```bash
flask db upgrade
python app.py
```

### 6. Open in Browser
- URL: `http://127.0.0.1:5000`

## How To Use

1. Open `/landing`, choose college, and continue.
2. Go to student portal and submit an issue.
3. Copy tracking ID from confirmation page.
4. Track progress using home page tracking box.
5. Log in as staff and update issue status.

## Example Tracking IDs
- `CC-1`
- `CC-15`

## API Examples

### Track Progress
Request:
```http
GET /track-progress/CC-1
```

Success response:
```json
{
  "success": true,
  "pending": 40,
  "in_progress": 30,
  "resolved": 30
}
```

Failure response:
```json
{
  "success": false,
  "message": "Tracking ID not found"
}
```

### Update Status
Request:
```http
POST /update-status/1
Content-Type: application/json

{ "status": "Resolved" }
```

Response:
```json
{ "success": true }
```

## Security and Production Notes

- Change `SECRET_KEY` in `app.py` before production use.
- Do not keep default staff passwords in production.
- Add CSRF protection to status-update endpoints if exposed publicly.
- Move to PostgreSQL/MySQL for production scale.
- Run with Gunicorn/uWSGI + reverse proxy for deployment.

## Known Limitations

- Classification is keyword-based, not ML/NLP model-driven.
- `/admin-db` has no authentication layer currently.
- `image_url` exists in model but image upload is not implemented.
- The app currently stores session and local data in default Flask/SQLite setup.

## Troubleshooting

### Dependencies fail to install from requirements
Cause: file encoding.
Fix:
```bash
iconv -f UTF-16LE -t UTF-8 requirements.txt > requirements-utf8.txt
pip install -r requirements-utf8.txt
```

### Flask command not found
Use module form:
```bash
python -m flask db upgrade
```

### Cannot login as staff
- Ensure database was initialized.
- Ensure seeded users exist.
- Use default credentials listed above.

### Tracking ID invalid
- Ensure format is exactly `CC-<number>`.
- Verify issue exists in database.

## Suggested Future Improvements

- Add role-based admin authentication
- Add image upload and attachment support
- Add email/SMS notifications for status changes
- Add department-wise SLA and escalation rules
- Add full audit logs for issue updates
- Add test suite (unit + integration)

## License

This project currently has no explicit license file in the repository.
If you plan to distribute or open-source it, add a `LICENSE` file.
