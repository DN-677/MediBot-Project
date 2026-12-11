# MediBot

MediBot is a desktop-first medication management and distribution dashboard concept for old age homes. This frontend currently uses demonstration data and browser LocalStorage; it does not communicate with an ESP32 or other hardware.

## Current stage

The application includes the responsive shell and dashboard, Patient Management CRUD with search and filtering, Medication Management for the shared medicine catalog, patient-specific plans, schedules, and caretaker-recorded medication history, and a searchable FAQ for all authenticated roles. Patient and medication records still use LocalStorage; login, session restoration, logout, and administrator-only user management use the Flask API. Delivery status updates are not confirmed by robot hardware.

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

The Flask backend is in `backend/`. It uses SQLite by default for local development. The static frontend connects to the API for login, logout, session restoration, and administrator user management; patient and medication records remain in LocalStorage demo data.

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

The health endpoint is available at `http://127.0.0.1:5000/api/health`. It returns HTTP 200 when the API and configured database are reachable. Flask-Migrate is configured for future schema changes. The model migrations have not been generated or applied yet.

In a second terminal at the repository root, start the frontend using the exact origin allowed by local CORS:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/login.html`. The frontend API URL is configured in `js/services/api-config.js`; its local default is `http://127.0.0.1:5000`. Keep the hostname consistent between frontend and API. The development config allows `http://127.0.0.1:8000` by default; `backend/.env` can override it.

The authentication API provides `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, and `GET /api/auth/csrf`. Browser requests must include credentials. Before a state-changing request, fetch a CSRF token from `/api/auth/csrf` and send it in the `X-CSRFToken` header. Successful login rotates the session contents and invalidates the previous CSRF token, so fetch a new token after login. Production cookies use `SameSite=None; Secure`; some browsers may block third-party cookies when GitHub Pages and the API use unrelated domains.

Role checks are enforced by reusable backend permission decorators. Administrators can manage same-home user accounts; healthcare workers can manage care records but not accounts; viewers have read-only permissions. The administrator-only User Management view uses `GET/POST /api/users`, `PATCH /api/users/<id>/role`, and `POST /api/users/<id>/deactivate`. Login attempts are limited to five per minute per normalized email; production stores limits in shared Redis.

Create the first administrator interactively, after the database schema has been provisioned:

```powershell
cd backend
python -m flask --app wsgi create-initial-admin
```

The command prompts for the care-home name and slug, administrator name and email, and a password (hidden input with confirmation). It creates the care home if necessary, hashes the password, and refuses to run once any user account exists. There is no public registration endpoint. Since migrations have not yet been created, this command will work only after a later migration/setup step has created the database tables.

For production, set `APP_ENV=production` and provide `DATABASE_URL`, a random `SECRET_KEY` of at least 32 characters, `CORS_ALLOWED_ORIGINS` containing only HTTPS frontend origins, and `RATELIMIT_STORAGE_URI` pointing to a shared Redis service (`redis://` or `rediss://`). Production startup fails if these authentication security settings are missing. Never commit secrets, credentials, or real patient information.

## Data and privacy

The first visit seeds the browser's LocalStorage with fictional demonstration records. Data stays in that browser and can be cleared through the browser's site-data settings. Do not enter real resident or medical information.

## Project structure

```text
MediBot/
├── index.html
├── README.md
├── assets/
├── css/
│   ├── styles.css
│   ├── components.css
│   ├── patients.css
│   └── medications.css
└── js/
    ├── app.js
    ├── data/
    │   └── demo-data.js
    ├── modules/
    │   ├── dashboard.js
    │   ├── patients.js
    │   └── medications.js
    ├── services/
    │   ├── storage.js
    │   └── medication-data.js
    └── utils/
        └── ui.js
```

## Planned modules

Interactive robot navigation and movement simulation, live monitoring, delivery history, and settings will be added in subsequent implementation stages.
