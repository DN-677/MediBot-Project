# MediBot

MediBot is a desktop-first medication management and distribution dashboard concept for old age homes. This frontend currently uses demonstration data and browser LocalStorage; it does not communicate with an ESP32 or other hardware.

## Current stage

The application includes the responsive shell and dashboard, Patient Management CRUD with search and filtering, and Medication Management for the shared medicine catalog, patient-specific plans, schedules, and caretaker-recorded medication history. Data is stored in LocalStorage; delivery status updates are manual demo records and are not confirmed by robot hardware.

## Run locally

The project uses plain HTML, CSS, and JavaScript ES modules, with no build step or package installation.

1. Open a terminal in the project folder.
2. Start a local static web server. For example, with Python installed:

   ```sh
   python -m http.server 8000
   ```

3. Open `http://localhost:8000` in a modern browser.

Opening `index.html` directly may prevent JavaScript modules from loading in some browsers, so use a local server.

## Run the backend locally

The Flask backend is in `backend/`. It uses SQLite by default for local development. The frontend remains a separate static application and is not connected to the backend in this stage.

From the repository root, activate the existing virtual environment and install the backend dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
```

Start the Flask development server:

```powershell
python -m flask --app wsgi run --debug
```

The health endpoint is available at `http://127.0.0.1:5000/api/health`. It returns HTTP 200 when the API and configured database are reachable. Flask-Migrate is configured for future schema changes; create the migration repository with `python -m flask --app wsgi db init` when beginning the first database-model stage.

For production configuration, set `APP_ENV=production` and provide `DATABASE_URL` through the hosting environment. The backend requires `DATABASE_URL` in production and supports PostgreSQL URLs. Do not commit credentials or real patient information.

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
