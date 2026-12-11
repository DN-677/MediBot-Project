function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function formatTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown time";
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function statusClass(status) {
  return `medication-status-${String(status).toLocaleLowerCase().replace(/\s+/g, "-")}`;
}

function matchingDeliveries(data, state) {
  const query = state.search.trim().toLocaleLowerCase();
  return [...data.deliveries]
    .filter((delivery) => {
      const matchesStatus = state.status === "all" || delivery.status === state.status;
      const searchable = [
        delivery.patientName,
        delivery.medicineName,
        delivery.station,
        delivery.status,
        delivery.scheduledAt,
        formatTime(delivery.scheduledAt)
      ].join(" ").toLocaleLowerCase();
      return matchesStatus && (!query || searchable.includes(query));
    })
    .sort((first, second) => new Date(second.scheduledAt) - new Date(first.scheduledAt));
}

function eligibleEvents(data) {
  const deliveryEventIds = new Set(
    data.deliveries.map((delivery) => delivery.medicationEventId).filter(Boolean)
  );
  return data.medicationEvents.filter((event) =>
    (event.status === "Scheduled" || event.status === "Pending") &&
    !deliveryEventIds.has(event.id)
  );
}

function localDateTimeValue(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

function deliveryDialog(data) {
  const events = eligibleEvents(data);
  return `<dialog class="medication-dialog" id="delivery-dialog" aria-labelledby="delivery-dialog-title">
    <form class="medication-form" id="delivery-form">
      <div class="medication-dialog-header"><div><p class="medication-dialog-eyebrow">DELIVERY HISTORY</p><h2 id="delivery-dialog-title">Schedule a delivery record</h2></div>
        <button class="medication-dialog-close" type="button" data-close-delivery-dialog aria-label="Close form">×</button></div>
      <p class="medication-dialog-description">Creates a Scheduled record linked to a medication event. No robot is dispatched and no physical delivery is confirmed.</p>
      <div class="medication-form-grid">
        <label class="medication-field medication-field-wide"><span>Medication event <b aria-hidden="true">*</b></span><select name="medicationEventId" data-delivery-event-select required${events.length ? "" : " disabled"}><option value="">Select an event</option>${events.map((event) =>
          `<option value="${escapeHtml(event.id)}">${escapeHtml(event.patientName)} · ${escapeHtml(event.medicineName)} · ${escapeHtml(event.period || "Unscheduled")} · ${escapeHtml(formatTime(event.scheduledAt))}</option>`
        ).join("")}</select></label>
        <label class="medication-field medication-field-wide"><span>Scheduled time <b aria-hidden="true">*</b></span><input name="scheduledAt" type="datetime-local" required${events.length ? "" : " disabled"}></label>
        <label class="medication-field medication-field-wide"><span>Station <small>(optional; defaults to the patient's station)</small></span><input name="station" type="text" maxlength="80" placeholder="e.g. Station 04"${events.length ? "" : " disabled"}></label>
      </div>
      ${events.length ? "" : '<p class="medication-data-note">No eligible medication events are available. Record a Scheduled or Pending medication event first.</p>'}
      <p class="medication-data-note">Delivery statuses are local records only. Completion does not verify physical delivery.</p>
      <div class="medication-form-actions">
        <button class="button button-secondary" type="button" data-close-delivery-dialog>Cancel</button>
        <button class="button button-primary" type="submit" id="delivery-submit-button"${events.length ? "" : " disabled"}>Create delivery record</button>
      </div>
    </form>
  </dialog>`;
}

function deliveryRows(data, state, role) {
  const deliveries = matchingDeliveries(data, state);
  if (!deliveries.length) {
    return '<tr><td class="medication-empty-cell" colspan="5">No shared delivery records match your filters.</td></tr>';
  }
  const canUpdate = role === "administrator" || role === "healthcare_worker";
  return deliveries.map((delivery) => `<tr>
    <td><time class="medication-event-time" datetime="${escapeHtml(delivery.scheduledAt)}">${escapeHtml(formatTime(delivery.scheduledAt))}</time></td>
    <td>${escapeHtml(delivery.patientName || "Patient not recorded")}</td>
    <td><strong class="medicine-name">${escapeHtml(delivery.medicineName || "Medicine not recorded")}</strong></td>
    <td>${escapeHtml(delivery.station || "—")}</td>
    <td>${canUpdate ? `<label class="medication-status-control">
      <span class="visually-hidden">Update delivery record status for ${escapeHtml(delivery.patientName || "patient not recorded")} at ${escapeHtml(formatTime(delivery.scheduledAt))}</span>
      <select class="medication-status-select ${statusClass(delivery.status)}" data-delivery-status data-delivery-id="${escapeHtml(delivery.id)}" aria-label="Delivery status: ${escapeHtml(delivery.status)}">
        ${["Scheduled", "In progress", "Completed"].map((status) =>
          `<option value="${status}"${status === delivery.status ? " selected" : ""}>${status}</option>`
        ).join("")}
      </select>
    </label>` : `<span class="medication-status-select ${statusClass(delivery.status)}">${escapeHtml(delivery.status)}</span>`}</td>
  </tr>`).join("");
}

export function renderDeliveryManagement(data, state, role) {
  const canUpdate = role === "administrator" || role === "healthcare_worker";
  const hasEligibleEvents = eligibleEvents(data).length > 0;
  return `<section class="medication-module delivery-module" aria-labelledby="delivery-module-title">
    <div class="medication-module-heading">
      <div><p class="medication-eyebrow">SHARED DELIVERY RECORDS</p><h2 id="delivery-module-title">Delivery history</h2><p>Status updates are records only and do not confirm physical delivery or robot activity.</p></div>
      ${canUpdate ? `<button class="button button-primary" type="button" data-delivery-action="add"${hasEligibleEvents ? "" : " disabled"}>Schedule delivery record</button>` : ""}
    </div>
    <section class="medication-tab-panel panel" aria-label="Delivery records">
      <div class="medication-panel-toolbar">
        <div><h3>Delivery records</h3><p>Only records already stored in the shared backend are shown.</p></div>
        <label class="medication-search">
          <span class="visually-hidden">Search deliveries</span>
          <input id="delivery-search" type="search" value="${escapeHtml(state.search)}" placeholder="Search deliveries..." autocomplete="off">
        </label>
      </div>
      <div class="medication-filter-row">
        <label class="medication-filter"><span>Status</span><select id="delivery-status-filter">
          ${["all", "Scheduled", "In progress", "Completed"].map((status) =>
            `<option value="${status}"${state.status === status ? " selected" : ""}>${status === "all" ? "All statuses" : status}</option>`
          ).join("")}
        </select></label>
      </div>
      <p class="medication-list-meta" id="delivery-list-meta" role="status" aria-live="polite">Showing ${matchingDeliveries(data, state).length} of ${data.deliveries.length} records</p>
      <div class="medication-table-scroll"><table class="medication-table delivery-history-table">
        <thead><tr><th>Scheduled time</th><th>Patient</th><th>Medicine</th><th>Station</th><th>${canUpdate ? "Status · manual" : "Status"}</th></tr></thead>
        <tbody id="delivery-table-body">${deliveryRows(data, state, role)}</tbody>
      </table></div>
    </section>
    ${canUpdate ? deliveryDialog(data) : ""}
  </section>`;
}

export function openDeliveryForm(root, data) {
  const dialog = root.querySelector("#delivery-dialog");
  const form = root.querySelector("#delivery-form");
  const events = eligibleEvents(data);
  if (!dialog || !form || !events.length) return false;
  form.reset();
  form.elements.medicationEventId.value = events[0].id;
  form.elements.scheduledAt.value = localDateTimeValue(events[0].scheduledAt);
  dialog.showModal();
  return true;
}

export function updateDeliveryTime(form, data, eventId) {
  const event = data.medicationEvents.find((item) => item.id === eventId);
  if (event) form.elements.scheduledAt.value = localDateTimeValue(event.scheduledAt);
}

export function readDeliveryForm(form, data) {
  const values = new FormData(form);
  const eventId = String(values.get("medicationEventId") ?? "");
  const scheduledAtValue = String(values.get("scheduledAt") ?? "");
  const station = String(values.get("station") ?? "").trim();
  const event = eligibleEvents(data).find((item) => item.id === eventId);
  const scheduledAt = new Date(scheduledAtValue);
  if (!event) throw new Error("Select an eligible medication event.");
  if (!scheduledAtValue || Number.isNaN(scheduledAt.getTime())) {
    throw new Error("Enter a valid delivery date and time.");
  }
  if (station.length > 80) throw new Error("Station must be at most 80 characters.");
  return {
    medication_event_id: event.id,
    scheduled_at: scheduledAt.toISOString(),
    station: station || null
  };
}

export function updateDeliveryList(root, data, state, role) {
  const body = root.querySelector("#delivery-table-body");
  const meta = root.querySelector("#delivery-list-meta");
  if (!body || !meta) return;
  meta.textContent = `Showing ${matchingDeliveries(data, state).length} of ${data.deliveries.length} records`;
  body.innerHTML = deliveryRows(data, state, role);
}
