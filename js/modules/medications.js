const MEDICATION_STATUSES = ["Scheduled", "Pending", "Delivered", "Missed"];
const DOSE_PERIODS = ["Morning", "Afternoon", "Evening", "Night"];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function statusClass(status) {
  return `medication-status-${status.toLocaleLowerCase()}`;
}

function formatScheduledTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Invalid time";
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
  }).format(date);
}

function historySearchText(event) {
  return [
    event.patientName,
    event.medicineName,
    event.period,
    event.scheduledAt,
    formatScheduledTime(event.scheduledAt),
    event.status
  ].join(" ").toLocaleLowerCase();
}

function statusOptions(currentStatus) {
  return MEDICATION_STATUSES.map((status) =>
    `<option value="${status}"${status === currentStatus ? " selected" : ""}>${status}</option>`
  ).join("");
}

function searchValue(state, section) {
  return state.search[section] ?? "";
}

function medicineRows(data, state, role) {
  const query = searchValue(state, "catalog").trim().toLocaleLowerCase();
  const canManage = role === "administrator" || role === "healthcare_worker";
  const assignmentCounts = new Map();
  data.medications.forEach((item) => assignmentCounts.set(item.catalogId, (assignmentCounts.get(item.catalogId) ?? 0) + 1));
  const medicines = data.medicineCatalog.filter((medicine) => [
    medicine.medicineId, medicine.name, medicine.description, medicine.notes
  ].join(" ").toLocaleLowerCase().includes(query));

  if (!medicines.length) return '<tr><td class="medication-empty-cell" colspan="5">No medicines match your search.</td></tr>';
  return medicines.map((medicine) => `<tr>
    <td><span class="medicine-code">${escapeHtml(medicine.medicineId)}</span></td>
    <td><strong class="medicine-name">${escapeHtml(medicine.name)}</strong>${medicine.isActive ? "" : '<small class="medication-cell-note">Inactive</small>'}</td>
    <td class="medication-secondary-cell">${escapeHtml(medicine.description || "—")}</td>
    <td><span class="medicine-assignment-count">${assignmentCounts.get(medicine.id) ?? 0}</span></td>
    <td><div class="medication-row-actions">
      ${canManage && medicine.isActive ? `<button class="medication-action-button" type="button" data-med-action="edit-medicine" data-medicine-id="${escapeHtml(medicine.id)}" aria-label="Edit ${escapeHtml(medicine.name)}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 5 5 5M4 20l4.2-.8L19 8.4a2.1 2.1 0 0 0-3-3L5.2 16.2 4 20Z"/></svg>
      </button>
      <button class="medication-action-button medication-delete-action" type="button" data-med-action="deactivate-medicine" data-medicine-id="${escapeHtml(medicine.id)}" aria-label="Deactivate ${escapeHtml(medicine.name)}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16m-10 4v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></svg>
      </button>` : ""}
    </div></td>
  </tr>`).join("");
}

function medicationScheduleLabel(medication) {
  if (!medication.doseSchedules.length) return medication.scheduleNote || "No scheduled doses";
  return medication.doseSchedules.map((dose) => `${dose.period} · ${dose.time}`).join(", ");
}

function assignmentRows(data, state, role) {
  const query = searchValue(state, "assignments").trim().toLocaleLowerCase();
  const canManage = role === "administrator" || role === "healthcare_worker";
  const patients = new Map(data.patients.map((patient) => [patient.id, patient]));
  const medicines = new Map(data.medicineCatalog.map((medicine) => [medicine.id, medicine]));
  const rows = data.medications.filter((medication) => {
    const patient = patients.get(medication.patientId);
    const medicine = medicines.get(medication.catalogId);
    const matchesPatient = state.filters.patientId === "all" || medication.patientId === state.filters.patientId;
    const matchesMedicine = state.filters.catalogId === "all" || medication.catalogId === state.filters.catalogId;
    const searchable = [
      patient?.name, medicine?.medicineId, medicine?.name, medication.quantity,
      medication.dosageInstructions, medication.notes, medicationScheduleLabel(medication)
    ].join(" ").toLocaleLowerCase();
    return matchesPatient && matchesMedicine && searchable.includes(query);
  });

  if (!rows.length) return '<tr><td class="medication-empty-cell" colspan="6">No medication assignments match your filters.</td></tr>';
  return rows.map((medication) => {
    const patient = patients.get(medication.patientId);
    const medicine = medicines.get(medication.catalogId);
    return `<tr>
      <td><span class="medication-person-cell"><span class="medication-person-avatar" aria-hidden="true">${escapeHtml((patient?.name ?? "Archived patient").split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase())}</span>${escapeHtml(patient?.name ?? "Archived patient")}</span></td>
      <td><strong class="medicine-name">${escapeHtml(medicine?.name ?? "Archived medicine")}</strong><small class="medication-cell-note">${escapeHtml(medicine?.medicineId ?? "Medicine removed")}${medication.isActive ? "" : " · Inactive plan"}</small></td>
      <td>${escapeHtml(medication.quantity || "Not recorded")}</td>
      <td class="medication-instructions-cell">${escapeHtml(medication.dosageInstructions || medication.dosage || "—")}</td>
      <td class="medication-schedule-cell">${escapeHtml(medicationScheduleLabel(medication))}</td>
      <td><div class="medication-row-actions">
        ${canManage && medication.isActive && patient?.isActive && medicine?.isActive ? `<button class="medication-action-button" type="button" data-med-action="edit-assignment" data-assignment-id="${escapeHtml(medication.id)}" aria-label="Edit ${escapeHtml(medicine?.name ?? "archived medicine")} for ${escapeHtml(patient?.name ?? "archived patient")}">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 5 5 5M4 20l4.2-.8L19 8.4a2.1 2.1 0 0 0-3-3L5.2 16.2 4 20Z"/></svg>
        </button>
        <button class="medication-action-button medication-delete-action" type="button" data-med-action="deactivate-assignment" data-assignment-id="${escapeHtml(medication.id)}" aria-label="Deactivate ${escapeHtml(medicine?.name ?? "archived medicine")} plan for ${escapeHtml(patient?.name ?? "archived patient")}">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16m-10 4v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></svg>
        </button>` : ""}
      </div></td>
    </tr>`;
  }).join("");
}

function patientFilterValue(event, patientIds) {
  return event.patientId && patientIds.has(event.patientId) ? event.patientId : `archived:${event.patientName}`;
}

function medicineFilterValue(event, medicineIds) {
  return event.catalogId && medicineIds.has(event.catalogId) ? event.catalogId : `archived:${event.medicineName}`;
}

function historyRows(data, state, role) {
  const patientIds = new Set(data.patients.map((patient) => patient.id));
  const medicineIds = new Set(data.medicineCatalog.map((medicine) => medicine.id));
  const query = searchValue(state, "history").trim().toLocaleLowerCase();
  const rows = data.medicationEvents
    .filter((event) => {
      const matchesPatient = state.filters.patientId === "all" || patientFilterValue(event, patientIds) === state.filters.patientId;
      const matchesMedicine = state.filters.catalogId === "all" || medicineFilterValue(event, medicineIds) === state.filters.catalogId;
      const matchesStatus = state.filters.status === "all" || event.status === state.filters.status;
      return matchesPatient && matchesMedicine && matchesStatus && historySearchText(event).includes(query);
    })
    .sort((a, b) => new Date(b.scheduledAt) - new Date(a.scheduledAt));

  if (!rows.length) return '<tr><td class="medication-empty-cell" colspan="5">No medication history matches your filters.</td></tr>';
  const canUpdate = role === "administrator" || role === "healthcare_worker";
  return rows.map((event) => `<tr>
    <td><time class="medication-event-time" datetime="${escapeHtml(event.scheduledAt)}">${escapeHtml(formatScheduledTime(event.scheduledAt))}</time></td>
    <td>${escapeHtml(event.period)}</td>
    <td><span class="medication-person-cell">${escapeHtml(event.patientName)}</span></td>
    <td><strong class="medicine-name">${escapeHtml(event.medicineName)}</strong></td>
    <td>${canUpdate ? `<label class="medication-status-control">
      <span class="visually-hidden">Manually update ${escapeHtml(event.medicineName)} status for ${escapeHtml(event.patientName)} at ${escapeHtml(formatScheduledTime(event.scheduledAt))}</span>
      <select class="medication-status-select ${statusClass(event.status)}" data-event-status data-event-id="${escapeHtml(event.id)}" aria-label="Status: ${escapeHtml(event.status)}">
        ${statusOptions(event.status)}
      </select>
    </label>` : `<span class="medication-status-select ${statusClass(event.status)}">${escapeHtml(event.status)}</span>`}</td>
  </tr>`).join("");
}

function medicineOptions(data, selectedId = "") {
  return data.medicineCatalog.filter((medicine) => medicine.isActive).map((medicine) =>
    `<option value="${escapeHtml(medicine.id)}"${medicine.id === selectedId ? " selected" : ""}>${escapeHtml(medicine.medicineId)} · ${escapeHtml(medicine.name)}</option>`
  ).join("");
}

function patientOptions(data, selectedId = "") {
  return data.patients.filter((patient) => patient.isActive).map((patient) =>
    `<option value="${escapeHtml(patient.id)}"${patient.id === selectedId ? " selected" : ""}>${escapeHtml(patient.name)} · ${escapeHtml(patient.room)}</option>`
  ).join("");
}

function historyFilterOptions(data, key, selectedValue) {
  const items = new Map();
  if (key === "patientId") {
    data.patients.forEach((patient) => items.set(patient.id, patient.name));
    data.medicationEvents.forEach((event) => {
      if (!event.patientId || !data.patients.some((patient) => patient.id === event.patientId)) {
        items.set(`archived:${event.patientName}`, `${event.patientName} · archived`);
      }
    });
  } else {
    data.medicineCatalog.forEach((medicine) => items.set(medicine.id, `${medicine.medicineId} · ${medicine.name}`));
    data.medicationEvents.forEach((event) => {
      if (!event.catalogId || !data.medicineCatalog.some((medicine) => medicine.id === event.catalogId)) {
        items.set(`archived:${event.medicineName}`, `${event.medicineName} · archived`);
      }
    });
  }
  return [...items].map(([value, label]) =>
    `<option value="${escapeHtml(value)}"${value === selectedValue ? " selected" : ""}>${escapeHtml(label)}</option>`
  ).join("");
}

function catalogTab(data, state, role) {
  const count = data.medicineCatalog.filter((medicine) => {
    const query = searchValue(state, "catalog").trim().toLocaleLowerCase();
    return [medicine.medicineId, medicine.name, medicine.description, medicine.notes].join(" ").toLocaleLowerCase().includes(query);
  }).length;
  return `<section class="medication-tab-panel" aria-label="Medicine database">
    <div class="medication-panel-toolbar">
      <div><h3>Medicine database</h3><p>Maintain the shared medicine catalog.</p></div>
      <label class="medication-search">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4 4"/></svg>
        <span class="visually-hidden">Search medicines</span>
        <input id="medicine-search" type="search" value="${escapeHtml(searchValue(state, "catalog"))}" placeholder="Search medicines..." autocomplete="off">
      </label>
    </div>
    <div class="medication-list-meta" id="medicine-list-meta">Showing ${count} of ${data.medicineCatalog.length} medicines</div>
    <div class="medication-table-scroll"><table class="medication-table">
      <thead><tr><th>Medicine ID</th><th>Medicine name</th><th>Description</th><th>Assigned patients</th><th><span class="visually-hidden">Actions</span></th></tr></thead>
      <tbody id="medicine-table-body">${medicineRows(data, state, role)}</tbody>
    </table></div>
  </section>`;
}

function assignmentsTab(data, state, role) {
  const visibleCount = data.medications.filter((medication) => {
    const patient = data.patients.find((item) => item.id === medication.patientId);
    const medicine = data.medicineCatalog.find((item) => item.id === medication.catalogId);
    const query = searchValue(state, "assignments").trim().toLocaleLowerCase();
    const matchesPatient = state.filters.patientId === "all" || medication.patientId === state.filters.patientId;
    const matchesMedicine = state.filters.catalogId === "all" || medication.catalogId === state.filters.catalogId;
    const searchable = [patient?.name, medicine?.medicineId, medicine?.name, medication.quantity, medication.dosageInstructions, medication.notes, medicationScheduleLabel(medication)].join(" ").toLocaleLowerCase();
    return matchesPatient && matchesMedicine && searchable.includes(query);
  }).length;
  return `<section class="medication-tab-panel" aria-label="Patient medication assignments">
    <div class="medication-panel-toolbar">
      <div><h3>Patient medication plans</h3><p>Each record links a patient to a catalog medicine and caretaker-entered instructions.</p></div>
      <label class="medication-search">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4 4"/></svg>
        <span class="visually-hidden">Search assigned medications</span>
        <input id="assignment-search" type="search" value="${escapeHtml(searchValue(state, "assignments"))}" placeholder="Search plans..." autocomplete="off">
      </label>
    </div>
    <div class="medication-filter-row">
      <label class="medication-filter"><span>Patient</span><select id="assignment-patient-filter"><option value="all">All patients</option>${patientOptions(data, state.filters.patientId === "all" ? "" : state.filters.patientId)}</select></label>
      <label class="medication-filter"><span>Medicine</span><select id="assignment-medicine-filter"><option value="all">All medicines</option>${medicineOptions(data, state.filters.catalogId === "all" ? "" : state.filters.catalogId)}</select></label>
    </div>
    <div class="medication-list-meta" id="assignment-list-meta">Showing ${visibleCount} of ${data.medications.length} assignments</div>
    <div class="medication-table-scroll"><table class="medication-table">
      <thead><tr><th>Patient</th><th>Medicine</th><th>Prescribed quantity</th><th>Dosage instructions</th><th>Schedule</th><th><span class="visually-hidden">Actions</span></th></tr></thead>
      <tbody id="assignment-table-body">${assignmentRows(data, state, role)}</tbody>
    </table></div>
    <p class="medication-data-note">Dosage and quantity are caretaker-entered as prescribed. MediBot does not calculate or recommend doses.</p>
  </section>`;
}

function historyTab(data, state, role) {
  const patientIds = new Set(data.patients.map((patient) => patient.id));
  const medicineIds = new Set(data.medicineCatalog.map((medicine) => medicine.id));
  const visibleCount = data.medicationEvents.filter((event) => {
    const matchesPatient = state.filters.patientId === "all" || patientFilterValue(event, patientIds) === state.filters.patientId;
    const matchesMedicine = state.filters.catalogId === "all" || medicineFilterValue(event, medicineIds) === state.filters.catalogId;
    const matchesStatus = state.filters.status === "all" || event.status === state.filters.status;
    const query = searchValue(state, "history").trim().toLocaleLowerCase();
    return matchesPatient && matchesMedicine && matchesStatus &&
      historySearchText(event).includes(query);
  }).length;

  return `<section class="medication-tab-panel" aria-label="Medication history and upcoming schedules">
    <div class="medication-panel-toolbar">
      <div><h3>Medication history</h3><p>Manually recorded medication events from the shared backend.</p></div>
      <label class="medication-search">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4 4"/></svg>
        <span class="visually-hidden">Search medication history</span>
        <input id="history-search" type="search" value="${escapeHtml(searchValue(state, "history"))}" placeholder="Search history..." autocomplete="off">
      </label>
    </div>
    <div class="medication-filter-row medication-history-filters">
      <label class="medication-filter"><span>Patient</span><select id="history-patient-filter"><option value="all"${state.filters.patientId === "all" ? " selected" : ""}>All patients</option>${historyFilterOptions(data, "patientId", state.filters.patientId)}</select></label>
      <label class="medication-filter"><span>Medicine</span><select id="history-medicine-filter"><option value="all"${state.filters.catalogId === "all" ? " selected" : ""}>All medicines</option>${historyFilterOptions(data, "catalogId", state.filters.catalogId)}</select></label>
      <label class="medication-filter"><span>Status</span><select id="history-status-filter"><option value="all"${state.filters.status === "all" ? " selected" : ""}>All statuses</option>${MEDICATION_STATUSES.map((status) => `<option value="${status}"${state.filters.status === status ? " selected" : ""}>${status}</option>`).join("")}</select></label>
    </div>
    <div class="medication-data-note medication-manual-status-note"><strong>Manual records only:</strong> scheduled plans do not automatically create events, and event statuses do not confirm a physical delivery.</div>
    <div class="medication-list-meta" id="history-list-meta">Showing ${visibleCount} of ${data.medicationEvents.length} records</div>
    <div class="medication-table-scroll"><table class="medication-table medication-history-table">
      <thead><tr><th>Scheduled time</th><th>Period</th><th>Patient</th><th>Medicine</th><th>Status · manual</th></tr></thead>
      <tbody id="history-table-body">${historyRows(data, state, role)}</tbody>
    </table></div>
  </section>`;
}

function activeTabContent(data, state, role) {
  if (state.tab === "assignments") return assignmentsTab(data, state, role);
  if (state.tab === "history") return historyTab(data, state, role);
  return catalogTab(data, state, role);
}

function activeEventPlans(data) {
  const patients = new Map(data.patients.map((patient) => [patient.id, patient]));
  const medicines = new Map(data.medicineCatalog.map((medicine) => [medicine.id, medicine]));
  return data.medications.filter((plan) =>
    plan.isActive &&
    patients.get(plan.patientId)?.isActive &&
    medicines.get(plan.catalogId)?.isActive
  );
}

function eventPlanOptions(data) {
  const patients = new Map(data.patients.map((patient) => [patient.id, patient]));
  const medicines = new Map(data.medicineCatalog.map((medicine) => [medicine.id, medicine]));
  return activeEventPlans(data).map((plan) => {
    const patient = patients.get(plan.patientId);
    const medicine = medicines.get(plan.catalogId);
    return `<option value="${escapeHtml(plan.id)}">${escapeHtml(patient.name)} · ${escapeHtml(medicine.name)}</option>`;
  }).join("");
}

function eventScheduleOptions(data, planId) {
  const plan = data.medications.find((item) => item.id === planId);
  const schedules = plan?.doseSchedules ?? [];
  return `<option value="">No specific dose schedule</option>${schedules.map((schedule) =>
    `<option value="${escapeHtml(schedule.id)}">${escapeHtml(schedule.period)} · ${escapeHtml(schedule.time)}</option>`
  ).join("")}`;
}

function medicationEventDialog(data) {
  const plans = activeEventPlans(data);
  return `<dialog class="medication-dialog" id="medication-event-dialog" aria-labelledby="medication-event-dialog-title">
    <form class="medication-form" id="medication-event-form">
      <div class="medication-dialog-header"><div><p class="medication-dialog-eyebrow">MEDICATION HISTORY</p><h2 id="medication-event-dialog-title">Record a medication event</h2></div>
        <button class="medication-dialog-close" type="button" data-close-medication-dialog aria-label="Close form">×</button></div>
      <p class="medication-dialog-description">Creates a Scheduled record from an active plan. This does not administer medicine or confirm physical delivery.</p>
      <div class="medication-form-grid">
        <label class="medication-field medication-field-wide"><span>Active medication plan <b aria-hidden="true">*</b></span><select name="medicationPlanId" data-event-plan-select required${plans.length ? "" : " disabled"}><option value="">Select a plan</option>${eventPlanOptions(data)}</select></label>
        <label class="medication-field medication-field-wide"><span>Dose schedule <small>(optional)</small></span><select name="doseScheduleId" data-event-schedule-select${plans.length ? "" : " disabled"}>${eventScheduleOptions(data, plans[0]?.id)}</select></label>
        <label class="medication-field medication-field-wide"><span>Scheduled time <b aria-hidden="true">*</b></span><input name="scheduledAt" type="datetime-local" required></label>
      </div>
      ${plans.length ? "" : '<p class="medication-data-note">Create an active patient, medicine, and medication plan before recording an event.</p>'}
      <p class="medication-data-note">Fictional demo entries are not prescriptions. Event statuses are manual records, not robot confirmations.</p>
      <div class="medication-form-actions">
        <button class="button button-secondary" type="button" data-close-medication-dialog>Cancel</button>
        <button class="button button-primary" type="submit" id="medication-event-submit-button"${plans.length ? "" : " disabled"}>Record event</button>
      </div>
    </form>
  </dialog>`;
}

function medicineDialog() {
  return `<dialog class="medication-dialog" id="medicine-dialog" aria-labelledby="medicine-dialog-title">
    <form class="medication-form" id="medicine-form">
      <div class="medication-dialog-header"><div><p class="medication-dialog-eyebrow">MEDICINE DATABASE</p><h2 id="medicine-dialog-title">Add a medicine</h2></div>
        <button class="medication-dialog-close" type="button" data-close-medication-dialog aria-label="Close form">×</button></div>
      <p class="medication-dialog-description">Medicine IDs must be unique. This is a catalog record, not a patient prescription.</p>
      <div class="medication-form-grid">
        <label class="medication-field"><span>Medicine ID <b aria-hidden="true">*</b></span><input name="medicineId" type="text" required minlength="3" maxlength="24" pattern="[A-Za-z0-9][A-Za-z0-9_\\-]*" placeholder="e.g. MED-0006"></label>
        <label class="medication-field"><span>Medicine name <b aria-hidden="true">*</b></span><input name="name" type="text" required minlength="2" maxlength="100" placeholder="Enter medicine name"></label>
        <label class="medication-field medication-field-wide"><span>Description</span><textarea name="description" rows="3" maxlength="400" placeholder="General catalog description"></textarea></label>
        <label class="medication-field medication-field-wide"><span>Notes</span><textarea name="notes" rows="2" maxlength="500" placeholder="Additional catalog notes"></textarea></label>
      </div>
      <div class="medication-form-actions">
        <button class="button button-secondary" type="button" data-close-medication-dialog>Cancel</button>
        <button class="button button-primary" type="submit" id="medicine-submit-button">Add medicine</button>
      </div>
    </form>
  </dialog>`;
}

function assignmentDialog(data) {
  return `<dialog class="medication-dialog" id="assignment-dialog" aria-labelledby="assignment-dialog-title">
    <form class="medication-form" id="assignment-form">
      <div class="medication-dialog-header"><div><p class="medication-dialog-eyebrow">PATIENT MEDICATION PLAN</p><h2 id="assignment-dialog-title">Assign a medicine</h2></div>
        <button class="medication-dialog-close" type="button" data-close-medication-dialog aria-label="Close form">×</button></div>
      <p class="medication-dialog-description">Select a registered patient and catalog medicine. Enter the prescribed amount and instructions as provided by the caretaker.</p>
      <div class="medication-form-grid">
        <label class="medication-field medication-field-wide"><span>Patient <b aria-hidden="true">*</b></span><select name="patientId" required><option value="">Select a patient</option>${patientOptions(data)}</select></label>
        <label class="medication-field medication-field-wide"><span>Medicine <b aria-hidden="true">*</b></span><select name="catalogId" required><option value="">Select a medicine</option>${medicineOptions(data)}</select></label>
        <label class="medication-field medication-field-wide"><span>Prescribed quantity <b aria-hidden="true">*</b></span><input name="quantity" type="text" required maxlength="80" placeholder="e.g. 1 tablet"></label>
        <label class="medication-field medication-field-wide"><span>Dosage instructions <b aria-hidden="true">*</b></span><textarea name="dosageInstructions" rows="2" required maxlength="300" placeholder="Enter instructions exactly as provided by the caretaker"></textarea></label>
        <div class="medication-field medication-field-wide">
          <span>Schedule <small>(optional; add one row per scheduled dose)</small></span>
          <div class="dose-schedule-list" id="dose-schedule-list"></div>
          <button class="medication-add-dose" type="button" data-add-dose><span aria-hidden="true">+</span> Add scheduled dose</button>
        </div>
        <label class="medication-field medication-field-wide"><span>Schedule note <small>(for schedules without a specific time)</small></span><textarea name="scheduleNote" rows="2" maxlength="10000" placeholder="e.g. As needed"></textarea></label>
        <label class="medication-field medication-field-wide"><span>Additional notes</span><textarea name="notes" rows="2" maxlength="500" placeholder="Optional caretaker notes"></textarea></label>
      </div>
      <p class="medication-data-note">MediBot does not calculate, recommend, or automatically change dosage information.</p>
      <div class="medication-form-actions">
        <button class="button button-secondary" type="button" data-close-medication-dialog>Cancel</button>
        <button class="button button-primary" type="submit" id="assignment-submit-button">Save medication plan</button>
      </div>
    </form>
  </dialog>`;
}

export function renderMedicationManagement(data, state, role) {
  const canManage = role === "administrator" || role === "healthcare_worker";
  const canReadHistory = role === "administrator" || role === "healthcare_worker";
  if (!canReadHistory && state.tab === "history") state.tab = "catalog";
  const action = !canManage
    ? ""
    : state.tab === "catalog"
    ? '<button class="button button-primary" type="button" data-med-action="add-medicine"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Add medicine</button>'
    : state.tab === "assignments"
      ? '<button class="button button-primary" type="button" data-med-action="add-assignment"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Assign medication</button>'
      : `<button class="button button-primary" type="button" data-med-action="add-medication-event"${activeEventPlans(data).length ? "" : " disabled"}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Record event</button>`;

  return `<section class="medication-module" aria-labelledby="medication-module-title">
    <div class="medication-module-heading">
      <div><p class="medication-eyebrow">MEDICATION MANAGEMENT</p><h2 id="medication-module-title">Medicine &amp; care plans</h2><p>Maintain the medicine catalog, patient assignments, and caretaker-recorded dose history.</p></div>
      ${action}
    </div>
    <div class="medication-demo-notice" role="note"><strong>Demonstration data:</strong> seeded medication schedules and statuses are fictional, are not medical prescriptions, and must not be used to administer medicine.</div>
    <nav class="medication-tabs" role="tablist" aria-label="Medication management sections">
      <button class="medication-tab${state.tab === "catalog" ? " is-active" : ""}" type="button" role="tab" aria-selected="${state.tab === "catalog"}" data-med-tab="catalog">Medicine database <span>${data.medicineCatalog.length}</span></button>
      <button class="medication-tab${state.tab === "assignments" ? " is-active" : ""}" type="button" role="tab" aria-selected="${state.tab === "assignments"}" data-med-tab="assignments">Patient medication <span>${data.medications.length}</span></button>
      ${canReadHistory ? `<button class="medication-tab${state.tab === "history" ? " is-active" : ""}" type="button" role="tab" aria-selected="${state.tab === "history"}" data-med-tab="history">Medication history <span>${data.medicationEvents.length}</span></button>` : ""}
    </nav>
    <div id="medication-tab-content">${activeTabContent(data, state, role)}</div>
    ${canManage ? medicineDialog() : ""}
    ${canManage ? assignmentDialog(data) : ""}
    ${canManage ? medicationEventDialog(data) : ""}
  </section>`;
}

export function updateMedicationLists(root, data, state, role) {
  if (state.tab === "catalog") {
    const body = root.querySelector("#medicine-table-body");
    const meta = root.querySelector("#medicine-list-meta");
    if (!body || !meta) return;
    const query = searchValue(state, "catalog").trim().toLocaleLowerCase();
    const count = data.medicineCatalog.filter((medicine) =>
      [medicine.medicineId, medicine.name, medicine.description, medicine.notes].join(" ").toLocaleLowerCase().includes(query)
    ).length;
    meta.textContent = `Showing ${count} of ${data.medicineCatalog.length} medicines`;
    body.innerHTML = medicineRows(data, state, role);
  } else if (state.tab === "assignments") {
    const body = root.querySelector("#assignment-table-body");
    const meta = root.querySelector("#assignment-list-meta");
    if (!body || !meta) return;
    const count = data.medications.filter((medication) => {
      const patient = data.patients.find((item) => item.id === medication.patientId);
      const medicine = data.medicineCatalog.find((item) => item.id === medication.catalogId);
      const query = searchValue(state, "assignments").trim().toLocaleLowerCase();
      const matchesPatient = state.filters.patientId === "all" || medication.patientId === state.filters.patientId;
      const matchesMedicine = state.filters.catalogId === "all" || medication.catalogId === state.filters.catalogId;
      return matchesPatient && matchesMedicine &&
        [patient?.name, medicine?.medicineId, medicine?.name, medication.quantity, medication.dosageInstructions, medication.notes, medicationScheduleLabel(medication)].join(" ").toLocaleLowerCase().includes(query);
    }).length;
    meta.textContent = `Showing ${count} of ${data.medications.length} assignments`;
    body.innerHTML = assignmentRows(data, state, role);
  } else {
    const body = root.querySelector("#history-table-body");
    const meta = root.querySelector("#history-list-meta");
    if (!body || !meta) return;
    const patientIds = new Set(data.patients.map((patient) => patient.id));
    const medicineIds = new Set(data.medicineCatalog.map((medicine) => medicine.id));
    const query = searchValue(state, "history").trim().toLocaleLowerCase();
    const count = data.medicationEvents.filter((event) =>
      (state.filters.patientId === "all" || patientFilterValue(event, patientIds) === state.filters.patientId) &&
      (state.filters.catalogId === "all" || medicineFilterValue(event, medicineIds) === state.filters.catalogId) &&
      (state.filters.status === "all" || event.status === state.filters.status) &&
      historySearchText(event).includes(query)
    ).length;
    meta.textContent = `Showing ${count} of ${data.medicationEvents.length} records`;
    body.innerHTML = historyRows(data, state, role);
  }
}

function makeDoseScheduleRow(root, dose = {}) {
  const row = document.createElement("div");
  row.className = "dose-schedule-row";
  const period = document.createElement("select");
  period.name = "dosePeriod";
  period.setAttribute("aria-label", "Dose period");
  period.required = true;
  period.innerHTML = `<option value="">Select period</option>${DOSE_PERIODS.map((item) => `<option value="${item}">${item}</option>`).join("")}`;
  if (dose.period) period.value = dose.period;

  const time = document.createElement("input");
  time.name = "doseTime";
  time.type = "time";
  time.required = true;
  time.value = dose.time ?? "";
  time.setAttribute("aria-label", "Scheduled delivery time");

  const remove = document.createElement("button");
  remove.className = "dose-remove-button";
  remove.type = "button";
  remove.dataset.removeDose = "";
  remove.setAttribute("aria-label", "Remove scheduled dose");
  remove.textContent = "×";

  row.append(period, time, remove);
  root.append(row);
}

export function addDoseScheduleRow(root, dose) {
  const list = root.querySelector("#dose-schedule-list");
  if (!list) return;
  makeDoseScheduleRow(list, dose);
}

function localDateTimeValue(value = new Date()) {
  const local = new Date(value.getTime() - value.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

export function updateMedicationEventScheduleOptions(root, data, planId) {
  const scheduleSelect = root.querySelector("[data-event-schedule-select]");
  if (!scheduleSelect) return;
  scheduleSelect.innerHTML = eventScheduleOptions(data, planId);
  scheduleSelect.value = "";
  scheduleSelect.disabled = !planId;
}

export function openMedicationEventForm(root, data) {
  const dialog = root.querySelector("#medication-event-dialog");
  const form = root.querySelector("#medication-event-form");
  const plans = activeEventPlans(data);
  if (!dialog || !form || !plans.length) return false;
  form.reset();
  form.elements.medicationPlanId.value = plans[0].id;
  form.elements.scheduledAt.value = localDateTimeValue();
  updateMedicationEventScheduleOptions(root, data, plans[0].id);
  dialog.showModal();
  return true;
}

export function readMedicationEventForm(form, data) {
  const values = new FormData(form);
  const planId = String(values.get("medicationPlanId") ?? "");
  const scheduleId = String(values.get("doseScheduleId") ?? "");
  const scheduledAtValue = String(values.get("scheduledAt") ?? "");
  const plan = activeEventPlans(data).find((item) => item.id === planId);
  if (!plan) throw new Error("Select an active medication plan.");
  if (scheduleId && !plan.doseSchedules.some((item) => item.id === scheduleId)) {
    throw new Error("Select a dose schedule that belongs to this plan.");
  }
  const scheduledAt = new Date(scheduledAtValue);
  if (!scheduledAtValue || Number.isNaN(scheduledAt.getTime())) {
    throw new Error("Enter a valid scheduled date and time.");
  }
  return {
    medication_plan_id: plan.id,
    dose_schedule_id: scheduleId || null,
    scheduled_at: scheduledAt.toISOString()
  };
}

export function openMedicineForm(root, medicine = null) {
  const dialog = root.querySelector("#medicine-dialog");
  const form = root.querySelector("#medicine-form");
  form.reset();
  if (medicine) {
    dialog.dataset.medicineId = medicine.id;
    root.querySelector("#medicine-dialog-title").textContent = "Edit medicine";
    root.querySelector("#medicine-submit-button").textContent = "Save changes";
    form.elements.medicineId.value = medicine.medicineId;
    form.elements.name.value = medicine.name;
    form.elements.description.value = medicine.description;
    form.elements.notes.value = medicine.notes;
  } else {
    delete dialog.dataset.medicineId;
    root.querySelector("#medicine-dialog-title").textContent = "Add a medicine";
    root.querySelector("#medicine-submit-button").textContent = "Add medicine";
  }
  dialog.showModal();
}

export function openAssignmentForm(root, data, assignment = null) {
  const dialog = root.querySelector("#assignment-dialog");
  const form = root.querySelector("#assignment-form");
  const doseList = root.querySelector("#dose-schedule-list");
  form.reset();
  doseList.replaceChildren();

  if (assignment) {
    dialog.dataset.assignmentId = assignment.id;
    root.querySelector("#assignment-dialog-title").textContent = "Edit medication plan";
    root.querySelector("#assignment-submit-button").textContent = "Save changes";
    form.elements.patientId.value = assignment.patientId;
    form.elements.catalogId.value = assignment.catalogId;
    form.elements.quantity.value = assignment.quantity;
    form.elements.dosageInstructions.value = assignment.dosageInstructions;
    form.elements.notes.value = assignment.notes;
    form.elements.scheduleNote.value = assignment.scheduleNote;
    assignment.doseSchedules.forEach((dose) => addDoseScheduleRow(dialog, dose));
  } else {
    delete dialog.dataset.assignmentId;
    root.querySelector("#assignment-dialog-title").textContent = "Assign a medicine";
    root.querySelector("#assignment-submit-button").textContent = "Save medication plan";
  }
  dialog.showModal();
}

export function readMedicineForm(form, data, medicineId = null) {
  const values = new FormData(form);
  const medicineCode = String(values.get("medicineId") ?? "").trim().toUpperCase();
  const name = String(values.get("name") ?? "").trim();
  const description = String(values.get("description") ?? "").trim();
  const notes = String(values.get("notes") ?? "").trim();
  if (medicineCode.length < 3 || medicineCode.length > 24 || !/^[A-Z0-9][A-Z0-9_-]*$/.test(medicineCode) ||
      name.length < 2 || name.length > 100 || description.length > 400 || notes.length > 500) {
    throw new Error("Please enter a valid medicine ID and name.");
  }
  const duplicate = data.medicineCatalog.some((medicine) =>
    medicine.id !== medicineId && medicine.medicineId.toLocaleLowerCase() === medicineCode.toLocaleLowerCase()
  );
  if (duplicate) throw new Error("That medicine ID is already in use.");
  return {
    medicine_code: medicineCode,
    name,
    description: description || null,
    notes: notes || null
  };
}

function readDoseSchedules(form) {
  const periods = new FormData(form).getAll("dosePeriod");
  const times = new FormData(form).getAll("doseTime");
  if (periods.length !== times.length) throw new Error("Please check the dose schedule rows.");
  const schedules = periods.map((period, index) => {
    const time = String(times[index] ?? "");
    if (!DOSE_PERIODS.includes(period) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) {
      throw new Error("Each scheduled dose needs a period and a valid time.");
    }
    return { period, time };
  });
  const unique = new Set(schedules.map((dose) => `${dose.period}|${dose.time}`));
  if (unique.size !== schedules.length) throw new Error("Remove duplicate period and time entries.");
  return schedules;
}

export function readMedicationPlanForm(form, data) {
  const values = new FormData(form);
  const patientId = String(values.get("patientId") ?? "");
  const catalogId = String(values.get("catalogId") ?? "");
  const quantity = String(values.get("quantity") ?? "").trim();
  const dosageInstructions = String(values.get("dosageInstructions") ?? "").trim();
  const scheduleNote = String(values.get("scheduleNote") ?? "").trim();
  const notes = String(values.get("notes") ?? "").trim();
  const patient = data.patients.find((item) => item.id === patientId);
  const medicine = data.medicineCatalog.find((item) => item.id === catalogId);
  if (!patient?.isActive || !medicine?.isActive) throw new Error("Select an active patient and medicine.");
  if (!quantity || quantity.length > 80 || !dosageInstructions || dosageInstructions.length > 300 || notes.length > 500) {
    throw new Error("Enter the prescribed quantity and dosage instructions.");
  }
  if (scheduleNote.length > 10000) throw new Error("Schedule note must be at most 10,000 characters.");
  const doseSchedules = readDoseSchedules(form);
  return {
    patient_id: patientId,
    medicine_id: catalogId,
    quantity,
    dosage_instructions: dosageInstructions,
    schedule_note: scheduleNote || null,
    notes: notes || null,
    dose_schedules: doseSchedules
  };
}
