const PATIENT_STATIONS = Array.from({ length: 8 }, (_, index) => `Station ${String(index + 1).padStart(2, "0")}`);
const MEDICATION_STATUSES = ["On schedule", "Needs review", "No active medication"];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function getInitials(name) {
  return String(name).trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
}

function medicationStatusClass(status) {
  if (status === "On schedule") return "patient-status-on-track";
  if (status === "Needs review") return "patient-status-review";
  return "patient-status-none";
}

function matchingPatients(data, state) {
  const query = state.search.trim().toLocaleLowerCase();
  return data.patients.filter((patient) => {
    const matchesStatus = state.medicationStatus === "all" || patient.medicationStatus === state.medicationStatus;
    const searchable = [
      patient.id,
      patient.name,
      patient.age,
      patient.room,
      patient.bedNumber,
      patient.station,
      patient.medicationStatus
    ].join(" ").toLocaleLowerCase();
    return matchesStatus && (!query || searchable.includes(query));
  });
}

export function renderPatientList(data, state) {
  const patients = matchingPatients(data, state);
  if (!patients.length) {
    return `<div class="patient-empty-state">
      <span class="patient-empty-icon" aria-hidden="true">⌕</span>
      <strong>No matching patients</strong>
      <p>Try changing your search or medication status filter.</p>
    </div>`;
  }

  return `<div class="patient-table-scroll">
    <table class="patient-table">
      <thead><tr>
        <th scope="col">Patient ID</th>
        <th scope="col">Full name</th>
        <th scope="col">Age</th>
        <th scope="col">Room number</th>
        <th scope="col">Bed number</th>
        <th scope="col">Patient station</th>
        <th scope="col">Medication status</th>
        <th scope="col"><span class="visually-hidden">Actions</span></th>
      </tr></thead>
      <tbody>${patients.map((patient) => `<tr>
        <td><span class="patient-id">${escapeHtml(patient.id)}</span></td>
        <td><span class="patient-name-cell"><span class="patient-avatar" aria-hidden="true">${escapeHtml(getInitials(patient.name))}</span><span>${escapeHtml(patient.name)}</span></span></td>
        <td>${escapeHtml(patient.age)} <span class="patient-years">yrs</span></td>
        <td>${escapeHtml(patient.room)}</td>
        <td>${escapeHtml(patient.bedNumber)}</td>
        <td>${escapeHtml(patient.station)}</td>
        <td><span class="patient-status ${medicationStatusClass(patient.medicationStatus)}">${escapeHtml(patient.medicationStatus)}</span></td>
        <td><div class="patient-row-actions">
          <button class="patient-action-button" type="button" data-patient-action="edit" data-patient-id="${escapeHtml(patient.id)}" aria-label="Edit ${escapeHtml(patient.name)}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 5 5 5M4 20l4.2-.8L19 8.4a2.1 2.1 0 0 0-3-3L5.2 16.2 4 20Z"/></svg>
          </button>
          <button class="patient-action-button patient-delete-button" type="button" data-patient-action="delete" data-patient-id="${escapeHtml(patient.id)}" aria-label="Delete ${escapeHtml(patient.name)}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16m-10 4v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></svg>
          </button>
        </div></td>
      </tr>`).join("")}</tbody>
    </table>
  </div>`;
}

function patientFormDialog() {
  return `<dialog class="patient-dialog" id="patient-dialog" aria-labelledby="patient-dialog-title">
    <form class="patient-form" id="patient-form">
      <div class="patient-dialog-header">
        <div><p class="patient-dialog-eyebrow">PATIENT PROFILE</p><h2 id="patient-dialog-title">Register a patient</h2></div>
        <button class="patient-dialog-close" type="button" data-close-patient-dialog aria-label="Close form">×</button>
      </div>
      <p class="patient-dialog-description">Add the resident's details and assigned station.</p>
      <div class="patient-form-grid">
        <label class="patient-field patient-field-wide"><span>Full name <b aria-hidden="true">*</b></span><input name="name" type="text" required minlength="2" maxlength="60" autocomplete="name" placeholder="e.g. Margaret Wilson"></label>
        <label class="patient-field"><span>Age <b aria-hidden="true">*</b></span><input name="age" type="number" required min="0" max="120" step="1" inputmode="numeric" placeholder="0–120"></label>
        <label class="patient-field"><span>Room number <b aria-hidden="true">*</b></span><input name="room" type="text" required maxlength="20" placeholder="e.g. A-12"></label>
        <label class="patient-field"><span>Bed number <b aria-hidden="true">*</b></span><input name="bedNumber" type="text" required maxlength="12" placeholder="e.g. 01"></label>
        <label class="patient-field"><span>Assigned patient station <b aria-hidden="true">*</b></span>
          <select name="station" required>
            <option value="">Select a station</option>
            ${PATIENT_STATIONS.map((station) => `<option value="${station}">${station}</option>`).join("")}
          </select>
        </label>
        <label class="patient-field patient-field-wide"><span>Medication status <b aria-hidden="true">*</b></span>
          <select name="medicationStatus" required>
            <option value="On schedule">On schedule</option>
            <option value="Needs review">Needs review</option>
            <option value="No active medication">No active medication</option>
          </select>
        </label>
      </div>
      <p class="patient-form-note"><span aria-hidden="true">*</span> Required fields. Patient IDs are assigned automatically.</p>
      <div class="patient-form-actions">
        <button class="button button-secondary" type="button" data-close-patient-dialog>Cancel</button>
        <button class="button button-primary" type="submit" id="patient-submit-button">Add patient</button>
      </div>
    </form>
  </dialog>`;
}

export function renderPatientManagement(data, state) {
  const count = data.patients.length;
  return `<section class="patient-module" aria-labelledby="patient-module-title">
    <div class="patient-module-heading">
      <div><h2 id="patient-module-title">Patient directory</h2><p>Manage resident profiles and assigned delivery stations.</p></div>
      <button class="button button-primary" type="button" data-patient-action="add">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
        Add patient
      </button>
    </div>
    <section class="patient-directory panel" aria-label="Registered patients">
      <div class="patient-directory-toolbar">
        <div class="patient-directory-summary"><strong>${count}</strong> registered ${count === 1 ? "patient" : "patients"}</div>
        <div class="patient-filters">
          <label class="patient-search">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4 4"/></svg>
            <span class="visually-hidden">Search patients</span>
            <input id="patient-search" type="search" value="${escapeHtml(state.search)}" placeholder="Search patients..." autocomplete="off">
          </label>
          <label class="patient-status-filter"><span class="visually-hidden">Filter by medication status</span>
            <select id="patient-status-filter">
              <option value="all"${state.medicationStatus === "all" ? " selected" : ""}>All medication statuses</option>
              <option value="On schedule"${state.medicationStatus === "On schedule" ? " selected" : ""}>On schedule</option>
              <option value="Needs review"${state.medicationStatus === "Needs review" ? " selected" : ""}>Needs review</option>
              <option value="No active medication"${state.medicationStatus === "No active medication" ? " selected" : ""}>No active medication</option>
            </select>
          </label>
        </div>
      </div>
      <div class="patient-list-meta" id="patient-list-meta" aria-live="polite"></div>
      <div id="patient-list-region">${renderPatientList(data, state)}</div>
    </section>
    ${patientFormDialog()}
  </section>`;
}

export function updatePatientList(root, data, state) {
  const listRegion = root.querySelector("#patient-list-region");
  const meta = root.querySelector("#patient-list-meta");
  if (!listRegion || !meta) return;
  const filteredCount = matchingPatients(data, state).length;
  meta.textContent = `Showing ${filteredCount} of ${data.patients.length} patients`;
  listRegion.innerHTML = renderPatientList(data, state);
}

export function openPatientForm(root, patient = null) {
  const dialog = root.querySelector("#patient-dialog");
  const form = root.querySelector("#patient-form");
  const title = root.querySelector("#patient-dialog-title");
  const submitButton = root.querySelector("#patient-submit-button");
  form.reset();

  if (patient) {
    title.textContent = "Edit patient";
    submitButton.textContent = "Save changes";
    dialog.dataset.patientId = patient.id;
    form.elements.name.value = patient.name;
    form.elements.age.value = patient.age;
    form.elements.room.value = patient.room;
    form.elements.bedNumber.value = patient.bedNumber;
    form.elements.station.value = patient.station;
    form.elements.medicationStatus.value = patient.medicationStatus;
  } else {
    title.textContent = "Register a patient";
    submitButton.textContent = "Add patient";
    delete dialog.dataset.patientId;
  }
  dialog.showModal();
}

export function createPatientRecord(form, data, patientId = null) {
  const values = new FormData(form);
  const name = String(values.get("name") ?? "").trim();
  const age = Number(values.get("age"));
  const room = String(values.get("room") ?? "").trim();
  const bedNumber = String(values.get("bedNumber") ?? "").trim();
  const station = String(values.get("station") ?? "");
  const medicationStatus = String(values.get("medicationStatus") ?? "");

  if (name.length < 2 || name.length > 60 || !Number.isInteger(age) || age < 0 || age > 120 ||
      !room || room.length > 20 || !bedNumber || bedNumber.length > 12 ||
      !PATIENT_STATIONS.includes(station) || !MEDICATION_STATUSES.includes(medicationStatus)) {
    throw new Error("Please complete all fields with valid patient details.");
  }

  const existingPatient = patientId ? data.patients.find((patient) => patient.id === patientId) : null;
  if (patientId && !existingPatient) throw new Error("This patient record could not be found.");

  let id = patientId;
  if (!id) {
    const existingIds = new Set(data.patients.map((patient) => patient.id));
    const highestId = data.patients.reduce((highest, patient) => {
      const match = /^p-(\d+)$/i.exec(patient.id);
      return match ? Math.max(highest, Number(match[1])) : highest;
    }, 1000);
    let nextId = highestId + 1;
    id = `p-${String(nextId).padStart(4, "0")}`;
    while (existingIds.has(id)) {
      nextId += 1;
      id = `p-${String(nextId).padStart(4, "0")}`;
    }
  }

  const patient = {
    ...existingPatient,
    id,
    name,
    age,
    room,
    bedNumber,
    station,
    medicationStatus,
    initials: getInitials(name),
    status: existingPatient?.status ?? "Active"
  };
  const patients = existingPatient
    ? data.patients.map((item) => item.id === patientId ? patient : item)
    : [patient, ...data.patients];
  return { ...data, patients };
}

export function removePatient(data, patientId) {
  const medicationsToRemove = new Set(data.medications
    .filter((medication) => medication.patientId === patientId)
    .map((medication) => medication.id));
  return {
    ...data,
    patients: data.patients.filter((patient) => patient.id !== patientId),
    medications: data.medications.filter((medication) => medication.patientId !== patientId),
    deliveries: data.deliveries.filter((delivery) => delivery.patientId !== patientId && !medicationsToRemove.has(delivery.medicationId))
  };
}
