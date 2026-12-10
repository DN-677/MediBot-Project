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
