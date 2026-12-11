# MediBot

MediBot is a local-first medication management prototype for old-age homes. Its HTML/CSS/JavaScript frontend uses the local Flask backend and SQLite database for shared care records. No cloud hosting or external service is required for local use. It does not communicate with an ESP32 or other physical robot.

## Current stage

The application includes the responsive shell and dashboard, Patient Management, Medication Management, delivery history, and a searchable FAQ. Patient, medicine, medication-plan, dose-schedule, medication-event, and delivery data are loaded from the local Flask API; permitted changes use the shared SQLite database. Delivery and medication-event status updates are care-team records, not robot confirmations. Robot information remains clearly labeled demonstration data.

## Run locally

The project uses plain HTML, CSS, and JavaScript ES modules, with no build step or package installation.

1. Open a terminal in the project folder.
2. Start a local static web server. For example, with Python installed:

   ```sh
   python -m http.server 8000 --bind 127.0.0.1
   ```

3. Open `http://127.0.0.1:8000` in a modern browser.

Opening `index.html` directly may prevent JavaScript modules from loading in some browsers, so use a local server.

## Run the backend locally

The Flask backend is in `backend/`. It uses SQLite by default for local development. The frontend connects to the API for authentication, administrator user management, and care-home-scoped patient, medicine, medication-plan, medication-event, and delivery data.

From the repository root, activate the existing virtual environment, install backend dependencies, and configure local CORS:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Start the Flask development server on its local port:

```powershell
python -m flask --app wsgi run --host 127.0.0.1 --port 5000 --debug
```

The health endpoint is available at `http://127.0.0.1:5000/api/health`. It returns HTTP 200 when the API and configured database are reachable. The initial Flask-Migrate schema has been applied to the local SQLite database. After generating future migrations, apply them with `python -m flask --app wsgi db upgrade` from the backend directory.

To add fictional demonstration records to the already-existing Homely care home, run this command from the `backend` directory after the schema is initialized:

```powershell
python -m flask --app wsgi seed-demo-data
```

The command is add-only and idempotent. It never creates a care home or user, changes existing accounts, or overwrites existing records. It creates fictional Indian patient profiles, generic medicine catalogue entries, plans and dose schedules, medication events, deliveries, and a demo activity entry. Medication instructions explicitly say they are not prescriptions and must not be administered. Medication-event `Delivered` and delivery `Completed` values are illustrative records only; confirmation fields remain empty, and no robot action occurs. The command is never run automatically.

In a second terminal at the repository root, start the frontend using the exact origin allowed by local CORS:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/login.html`. The frontend API URL is configured in `js/services/api-config.js`; its local default is `http://127.0.0.1:5000`. Keep the hostname consistent between frontend and API. The development config allows `http://127.0.0.1:8000` by default; `backend/.env` can override it.

The authentication API provides `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, and `GET /api/auth/csrf`. Browser requests must include credentials. Before a state-changing request, fetch a CSRF token from `/api/auth/csrf` and send it in the `X-CSRFToken` header. Successful login rotates the session contents and invalidates the previous CSRF token, so fetch a new token after login. Production cookies use `SameSite=None; Secure`. The single-origin Render deployment avoids cross-site cookies; when hosting the frontend separately, browser third-party-cookie restrictions may prevent sessions.

Role checks are enforced by reusable backend permission decorators. Administrators can manage same-home user accounts; healthcare workers can manage care records but not accounts; viewers have read-only permissions. The administrator-only User Management view uses `GET/POST /api/users`, `PATCH /api/users/<id>/role`, and `POST /api/users/<id>/deactivate`. Login attempts are limited to five per minute per normalized email; production stores limits in shared Redis.

The authenticated care-domain API provides `GET/POST /api/patients`, `GET/PATCH /api/patients/<id>`, and `POST /api/patients/<id>/deactivate`; the same method pattern applies to `/api/medicines` and `/api/medication-plans`. Medication plans accept nested `dose_schedules`. Medication events support `GET/POST /api/medication-events`, `GET /api/medication-events/<id>`, and `PATCH /api/medication-events/<id>/status`. Deliveries support `GET/POST /api/deliveries`, `GET /api/deliveries/<id>`, and `PATCH /api/deliveries/<id>/status`. The interactive API creates a Scheduled delivery only for an existing Scheduled or Pending event; the demo seeder also adds labeled historical sample statuses. Schedules are not automatically expanded into events; care-team members record events explicitly. Administrators and healthcare workers can perform permitted writes; viewers can read patients, medicines, plans, and deliveries, while medication-event history is limited to roles granted that permission. All records are scoped to the signed-in user's care home. Updating a delivery never changes its linked medication-event status or sets a confirmation method.

Create the first administrator interactively, after the database schema has been provisioned:

```powershell
cd backend
python -m flask --app wsgi create-initial-admin
```

The command prompts for the care-home name and slug, administrator name and email, and a password (hidden input with confirmation). It creates the care home if necessary, hashes the password, and refuses to run once any user account exists. There is no public registration endpoint. Run the initial migration before using this setup command.

For production, set `APP_ENV=production` and provide `DATABASE_URL`, a random `SECRET_KEY` of at least 32 characters, `CORS_ALLOWED_ORIGINS` containing only HTTPS frontend origins, and `RATELIMIT_STORAGE_URI` pointing to a shared Redis service (`redis://` or `rediss://`). Production startup fails if these authentication security settings are missing. Never commit secrets, credentials, or real patient information.

## Temporary Render deployment

One Render Web Service can serve both the frontend and Flask API from the same origin. Flask serves only `/`, `/index.html`, `/login.html`, files under `/css/` ending in `.css`, and files under `/js/` ending in `.js`. Backend source, instance data, migrations, and other root files are not included in those static routes.

Configure the Render Web Service with the repository root as its root directory and these commands:

**Build command**

```sh
pip install -r backend/requirements.txt
```

**Start command**

```sh
cd backend && flask --app wsgi db upgrade && exec gunicorn --bind 0.0.0.0:$PORT wsgi:app
```

The start command applies migrations before Gunicorn starts. It does not create an administrator, care home, or demo data.

Set these Render environment variables:

- `APP_ENV=production`
- `DATABASE_URL` to the Render PostgreSQL connection URL. Use a persistent PostgreSQL database; the web service filesystem is not a durable database.
- `SECRET_KEY` to a randomly generated secret of at least 32 characters.
- `CORS_ALLOWED_ORIGINS` to the exact HTTPS service origin, such as `https://your-service-name.onrender.com`; use comma-separated exact HTTPS origins only if additional domains are intentionally enabled. Never use `*`.
- `RATELIMIT_STORAGE_URI` to a shared Redis-compatible `redis://` or `rediss://` URL. Production startup rejects memory-backed rate limiting.

Render supplies `PORT`; do not hardcode it. The frontend automatically uses a relative same-origin API URL when served from a non-local hostname. Localhost and `127.0.0.1` continue to use port 5000. Same-origin mutating requests still require CSRF tokens, and the exact hosted origin must remain in `CORS_ALLOWED_ORIGINS`.

The hosted PostgreSQL database is separate from local SQLite; local accounts and data are not copied automatically. After the first successful deployment has applied migrations, use the Render Shell to provision an administrator only if the hosted database is genuinely empty:

```sh
cd backend
flask --app wsgi create-initial-admin
```

The interactive command refuses to proceed if any user already exists, hashes the password, and reuses a care home with the entered slug. It creates a care home only when that slug is absent. Do not run it against a hosted database that already has an administrator. The command is not part of the build or start command. Demo seeding is also separate and is never performed during deployment.

## Data and privacy

The application no longer reads or writes patient, medicine, plan, event, or delivery records in LocalStorage. Any pre-existing `medibot-data-v1` browser value is left untouched and is not imported automatically, to avoid data loss or duplicate records. The original LocalStorage demo data is still available only in the browser where it was created; no migration/import tool is provided. Robot dashboard values remain fictional demonstration data. Do not enter real resident or medical information.

## Project structure

```text
MediBot/
├── index.html
├── login.html
├── README.md
├── css/
│   ├── styles.css
│   ├── components.css
│   ├── patients.css
│   ├── medications.css
│   ├── users.css
│   ├── faq.css
│   └── login.css
└── js/
    ├── app.js
    ├── login.js
    ├── data/
    │   └── demo-data.js
    ├── modules/
    │   ├── dashboard.js
    │   ├── patients.js
    │   ├── medications.js
    │   ├── deliveries.js
    │   ├── user-management.js
    │   └── faq.js
    ├── services/
    │   ├── api.js
    │   ├── api-config.js
    │   ├── auth.js
    │   ├── care-api.js
    │   ├── care-data.js
    │   ├── storage.js (legacy data preserved, not used by the app)
    │   └── medication-data.js (legacy data helpers, not used by the app)
    └── utils/
        └── ui.js
```

## Planned modules

Interactive robot navigation, live hardware monitoring, and settings remain planned features. The application does not control physical robot hardware or generate medication events automatically from schedules. Care-team members can explicitly record medication events and create delivery records from eligible events; resulting statuses remain records, not proof of physical delivery.
