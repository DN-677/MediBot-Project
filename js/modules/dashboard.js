function localDateKey(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function formatTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown time";
  return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" }).format(date);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function initials(name) {
  return String(name ?? "").split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
}

function statusClass(status) {
  if (status === "Completed") return "status-completed";
  if (status === "In progress") return "status-in-progress";
  return "status-scheduled";
}

function deliveryRows(data) {
  const patients = new Map(data.patients.map((patient) => [patient.id, patient]));
  const rows = [...data.deliveries]
    .sort((a, b) => new Date(b.scheduledAt) - new Date(a.scheduledAt))
    .slice(0, 4);

  if (!rows.length) return '<div class="empty-state">No deliveries to show yet.</div>';

  return `<div class="delivery-table-wrap">
    <table class="delivery-table">
      <thead><tr><th>Patient</th><th>Medication</th><th>Station</th><th>Time</th><th>Status</th></tr></thead>
      <tbody>${rows.map((delivery) => {
        const patient = patients.get(delivery.patientId);
        const patientName = delivery.patientName || patient?.name || "Patient not recorded";
        const medicationName = delivery.medicineName || "Medicine not recorded";
        return `<tr>
          <td><span class="patient-cell"><span class="patient-initials">${escapeHtml(initials(patientName))}</span>${escapeHtml(patientName)}</span></td>
          <td class="delivery-medication">${escapeHtml(medicationName)}</td>
          <td>${escapeHtml(delivery.station || "—")}</td>
          <td>${escapeHtml(formatTime(delivery.scheduledAt))}</td>
          <td><span class="status-badge ${statusClass(delivery.status)}">${escapeHtml(delivery.status)}</span></td>
        </tr>`;
      }).join("")}</tbody>
    </table>
  </div>`;
}

function activityChart(deliveries) {
  const today = new Date();
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(today);
    date.setDate(today.getDate() - (6 - index));
    const key = localDateKey(date);
    const count = deliveries.filter((delivery) => delivery.status === "Completed" && localDateKey(delivery.completedAt) === key).length;
    return {
      key,
      label: new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(date),
      count,
      isToday: index === 6
    };
  });
  const max = Math.max(4, ...days.map((day) => day.count));
  const axis = [max, Math.ceil(max / 2), 0];

  return `<div class="activity-chart" role="img" aria-label="Delivery records marked completed over the past seven days">
    <div class="chart-y-axis">${axis.map((value) => `<span>${value}</span>`).join("")}</div>
    <div class="chart-area">
      <div class="chart-guides" aria-hidden="true"><span></span><span></span><span></span></div>
      ${days.map((day) => `<div class="chart-day${day.isToday ? " is-today" : ""}" title="${day.label}: ${day.count} completed">
        <div class="chart-bar-track"><span class="chart-bar" style="height:${Math.max(day.count ? 12 : 2, day.count / max * 100)}%"></span></div>
        <span class="chart-day-label">${day.label}</span>
      </div>`).join("")}
    </div>
  </div>`;
}

function robotIllustration(progress) {
  return `<svg viewBox="0 0 190 104" role="img" aria-label="Illustration of the demo delivery simulation, not live robot status">
    <path d="M17 79h156" stroke="#d7e1f1" stroke-width="2" stroke-dasharray="4 5"/>
    <circle cx="26" cy="79" r="5" fill="#2870e8"/><circle cx="164" cy="79" r="5" fill="#8eb2ef"/>
    <path d="M31 79h${Math.round(133 * progress / 100)}" stroke="#2870e8" stroke-width="2" stroke-linecap="round"/>
    <g transform="translate(${Math.round(35 + 116 * progress / 100)}, 0)">
      <rect x="-18" y="35" width="36" height="35" rx="9" fill="#fff" stroke="#b8cdef" stroke-width="2"/>
      <rect x="-10" y="26" width="20" height="13" rx="5" fill="#eaf2ff" stroke="#b8cdef" stroke-width="2"/>
      <circle cx="-5" cy="32" r="1.7" fill="#2870e8"/><circle cx="5" cy="32" r="1.7" fill="#2870e8"/>
      <path d="M-9 49h18" stroke="#8ba8d5" stroke-width="2" stroke-linecap="round"/>
      <circle cx="-10" cy="70" r="4" fill="#526b91"/><circle cx="10" cy="70" r="4" fill="#526b91"/>
    </g>
    <text x="17" y="96" fill="#8290a7" font-size="8">START</text>
    <text x="145" y="96" fill="#8290a7" font-size="8">STATION</text>
  </svg>`;
}

export function renderDashboard(data) {
  const activePatients = data.patients.filter((patient) => patient.isActive).length;
  const scheduled = data.deliveries.filter((delivery) => delivery.status === "Scheduled" || delivery.status === "In progress").length;
  const completed = data.deliveries.filter((delivery) => delivery.status === "Completed").length;
  const todayCount = data.deliveries.filter((delivery) => localDateKey(delivery.scheduledAt) === localDateKey(new Date())).length;

  return `<div class="dashboard-grid">
    <article class="stat-card">
      <div class="stat-card-top"><span class="stat-label">Registered patients</span><span class="stat-icon stat-icon-blue"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3.5"/><path d="M3 20v-1a6 6 0 0 1 12 0v1m2-11a3.5 3.5 0 0 1 0 6.8"/></svg></span></div>
      <div class="stat-value-row"><strong class="stat-value">${activePatients}</strong><span class="stat-note">active residents</span></div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top"><span class="stat-label">Open delivery records</span><span class="stat-icon stat-icon-violet"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span></div>
      <div class="stat-value-row"><strong class="stat-value">${scheduled}</strong><span class="stat-note">${todayCount} planned today</span></div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top"><span class="stat-label">Records marked completed</span><span class="stat-icon stat-icon-green"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg></span></div>
      <div class="stat-value-row"><strong class="stat-value">${completed}</strong><span class="stat-note">status does not verify physical delivery</span></div>
    </article>
    <article class="stat-card">
      <div class="stat-card-top"><span class="stat-label">Robot status</span><span class="stat-icon stat-icon-amber"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4m-3 5h.01M15 13h.01M8 19v2m8-2v2M3 12h2m14 0h2"/></svg></span></div>
      <div class="stat-value-row"><strong class="stat-value" style="font-size:21px">Demo only</strong><span class="stat-note">Illustrative values · no live telemetry</span></div>
    </article>
  </div>

  <div class="dashboard-panels">
    <section class="panel" aria-labelledby="activity-title">
      <div class="panel-header">
        <div><h2 class="panel-title" id="activity-title">Delivery activity</h2><p class="panel-description">Records marked Completed · last 7 days</p></div>
        <button class="panel-link" type="button" data-navigate="history">View history <span aria-hidden="true">→</span></button>
      </div>
      ${activityChart(data.deliveries)}
    </section>
    <section class="panel robot-card" aria-labelledby="robot-title">
      <div class="panel-header">
        <div><h2 class="panel-title" id="robot-title">Robot overview · demo</h2><p class="panel-description">Illustrative simulation · not connected to hardware</p></div>
        <span class="robot-status"><span class="status-dot" aria-hidden="true"></span>Not connected</span>
      </div>
      <div class="robot-illustration">${robotIllustration(data.robot.progress)}</div>
      <div class="robot-details">
        <div class="robot-detail-row"><span class="robot-detail-label">Current location</span><strong class="robot-detail-value">${data.robot.currentStation}</strong></div>
        <div class="robot-detail-row"><span class="robot-detail-label">Destination</span><strong class="robot-detail-value">${data.robot.destination}</strong></div>
        <div class="robot-detail-row"><span class="robot-detail-label">Battery level</span><strong class="robot-detail-value battery-value"><span class="battery" aria-hidden="true"></span>${data.robot.battery}%</strong></div>
      </div>
    </section>
  </div>

  <section class="panel deliveries-panel" aria-labelledby="deliveries-title">
    <div class="panel-header">
      <div><h2 class="panel-title" id="deliveries-title">Recent deliveries</h2><p class="panel-description">A quick look at the latest shared delivery records</p></div>
      <button class="panel-link" type="button" data-navigate="history">All deliveries <span aria-hidden="true">→</span></button>
    </div>
    ${deliveryRows(data)}
  </section>`;
}
