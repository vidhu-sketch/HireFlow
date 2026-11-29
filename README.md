# HireFlow — Smart Recruitment & Applicant Tracking System

> *"Find your opportunity. Build your future."*

**HireFlow** is a full-stack Recruitment & Applicant Tracking System (ATS) built with **Python, Django, MySQL, HTML5, CSS3, Vanilla JavaScript, and Bootstrap 5**. It connects job seekers (**Candidates**) and hiring teams (**Recruiters**) with clean role-based dashboards, job discovery, resume uploads, application status tracking, and interview scheduling.

---

## Features

### Candidate Features
- **Account & Profile:** Register as a Candidate, log in securely, edit personal details, add comma-separated skills, upload a profile photo, and upload a validated PDF resume (`.pdf`, max 5 MB).
- **Dashboard:** View profile completion progress, total applications, Under Review / Shortlisted / Interview counts, saved jobs, and skill-matched recommended jobs.
- **Job Search & Discovery:** Search active openings by job title, keywords, company name, or location, and filter by category, employment type, experience level, work mode (`On-site`, `Hybrid`, `Remote`), and source (`HireFlow Recruiters` or `Live External Feed`) with pagination.
- **Live Job Feed + Google Jobs SEO:** Import real live remote job openings from Remotive's public JSON API (`python manage.py sync_live_jobs`) and expose Google `JobPosting` JSON-LD structured data on every job detail page.
- **Apply & Save Jobs:** Apply once per job using an uploaded PDF or saved profile resume, add a cover letter, and bookmark/remove saved jobs via POST requests.
- **Application Tracking:** Track every submitted application with color-coded status badges (`Applied`, `Under Review`, `Shortlisted`, `Interview`, `Selected`, `Rejected`) and a visual step-by-step progress timeline.
- **Interviews:** View upcoming and past interviews with date, time, mode (`Online` / `In-person`), meeting links, office locations, and recruiter notes.

### Recruiter Features
- **Company Profile:** Register as a Recruiter and manage company name, website, description, location, contact info, and company image.
- **Dashboard:** Track real-time database metrics (Total Jobs Posted, Active Jobs, Total Applicants, Shortlisted, Interviews, Selected), recent jobs, recent applicants, and application status activity.
- **Job Management (CRUD):** Create, edit, activate/deactivate, and delete job postings with salary range and deadline validation.
- **Applicant Management:** View applicants across all jobs or per job, inspect candidate profiles and PDF resumes, and update hiring statuses.
- **Interview Scheduling:** Schedule `Online` (meeting link) or `In-person` (venue location) interviews, update details, or cancel interviews.
- **Backend Security:** Strict role-based decorators (`@candidate_required`, `@recruiter_required`) and ownership checks prevent unauthorized access.

---

## Technologies Used

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Bootstrap 5, Bootstrap Icons
- **Backend:** Python, Django (ORM, Templates, Built-in Authentication, Forms, Admin)
- **Database:** MySQL (via `PyMySQL` + `cryptography`)
- **Utilities:** `Pillow` (image handling), `python-dotenv` (environment variables)

---

## Project Structure

```text
HireFlow/
├── manage.py
├── requirements.txt
├── .env                    # Local environment secrets (ignored by Git)
├── .env.example            # Template for environment variables
├── .gitignore
├── README.md
├── config/
│   ├── __init__.py         # Configures PyMySQL as MySQL driver
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── core/
│   ├── admin.py            # Django Admin registrations
│   ├── decorators.py       # Role-based access decorators
│   ├── forms.py            # Registration, Profile, Job, Application, Interview forms
│   ├── migrations/
│   ├── models.py           # Profile, Job, Application, SavedJob, Interview
│   ├── tests.py            # Automated Django test suite
│   ├── urls.py
│   └── views.py
├── templates/
│   ├── base.html
│   ├── 404.html
│   ├── 500.html
│   ├── components/         # Navbar, footer, sidebars, job cards, badges, pagination
│   ├── registration/       # Login, Candidate sign up, Recruiter sign up
│   └── core/               # Homepage, jobs, dashboards, profiles, applications, interviews
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── images/
└── media/                  # Uploaded resumes and profile images (ignored by Git)
```

---

## Installation & Setup

### 1. Clone or Open the Project
```bash
git clone <your-github-repo-url>
cd HireFlow
```

### 2. Create & Activate a Virtual Environment (Recommended)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. MySQL Database Setup
Open MySQL and create the `hireflow_db` database:
```sql
CREATE DATABASE hireflow_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 5. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your values:
```env
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
DB_NAME=hireflow_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
DB_PORT=3306
```

### 6. Apply Migrations, Sync Live Jobs & Create Admin User
```powershell
python manage.py migrate
python manage.py sync_live_jobs --limit 20
python manage.py createsuperuser
```

---

## Running the Project

Start the Django development server:
```powershell
python manage.py runserver
```

Open in your browser:
- **App:** `http://127.0.0.1:8000/`
- **Django Admin:** `http://127.0.0.1:8000/admin/`

---

## Running Tests

Run the automated Django test suite (covers authentication, role permissions, job CRUD & search, applications, duplicate/deadline checks, status updates, ownership checks, interviews, and security validations):

```powershell
python manage.py test
```

---

## Screenshots

*(Add screenshots of your running application to `static/images/` and update the links below before pushing to GitHub.)*

- **Homepage:** `![HireFlow Homepage](static/images/homepage.png)`
- **Job Search & Filters:** `![Find Jobs](static/images/job_search.png)`
- **Candidate Dashboard & Application Timeline:** `![Candidate Dashboard](static/images/candidate_dashboard.png)`
- **Recruiter Dashboard & Applicant Review:** `![Recruiter Dashboard](static/images/recruiter_dashboard.png)`

---

## Future Enhancements

- Email notifications when application statuses change or interviews are scheduled
- Saved search alerts for candidates
- CSV export of applicants for recruiters
- Richer company landing pages with open roles per company
