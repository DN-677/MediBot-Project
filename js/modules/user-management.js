const ROLE_LABELS = {
  administrator: "Administrator",
  healthcare_worker: "Healthcare Worker",
  viewer: "Viewer"
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function renderUserRow(user, currentUserId, busy) {
  const isCurrentUser = user.id === currentUserId;
  const status = user.is_active
    ? '<span class="user-status user-status-active">Active</span>'
    : '<span class="user-status user-status-inactive">Inactive</span>';
  const action = user.is_active
    ? `<button class="button button-danger user-deactivate" type="button" data-deactivate-user data-user-id="${escapeHtml(user.id)}"${isCurrentUser || busy ? " disabled" : ""}>Deactivate</button>`
    : '<span class="user-deactivated-label">Deactivated</span>';

  return `<tr>
    <td><strong>${escapeHtml(user.name)}</strong>${isCurrentUser ? '<span class="user-you-label">You</span>' : ""}</td>
    <td>${escapeHtml(user.email)}</td>
    <td><select class="user-role-select" aria-label="Role for ${escapeHtml(user.name)}" data-user-role data-user-id="${escapeHtml(user.id)}" data-current-role="${escapeHtml(user.role)}"${busy ? " disabled" : ""}>
      ${Object.entries(ROLE_LABELS).map(([role, label]) => `<option value="${role}"${role === user.role ? " selected" : ""}>${label}</option>`).join("")}
    </select></td>
    <td>${status}</td>
    <td>${action}</td>
  </tr>`;
}

export function renderUserManagement(state, currentUserId) {
  const feedback = state.error
    ? `<p class="users-feedback users-feedback-error" role="alert">${escapeHtml(state.error)}</p>`
    : state.notice
      ? `<p class="users-feedback users-feedback-success" role="status">${escapeHtml(state.notice)}</p>`
      : "";
  let accountContent;
  if (state.loading) {
    accountContent = '<p class="users-loading" role="status">Loading accounts…</p>';
  } else if (state.error && !state.loaded) {
    accountContent = '<p class="users-loading">The account list could not be loaded.</p>';
  } else if (!state.users.length) {
    accountContent = '<p class="users-loading">No accounts have been created yet.</p>';
  } else {
    accountContent = `<div class="users-table-wrap">
      <table class="users-table">
        <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>${state.users.map((user) => renderUserRow(user, currentUserId, state.busy)).join("")}</tbody>
      </table>
    </div>`;
  }

  return `<div class="users-page">
    <section class="users-panel" aria-labelledby="create-user-heading">
      <div class="users-section-heading">
        <div><h2 id="create-user-heading">Create an account</h2><p>Accounts are limited to this care home.</p></div>
      </div>
      ${feedback}
      <form class="users-create-form" id="user-create-form">
        <label class="users-field">Full name
          <input name="name" type="text" autocomplete="name" maxlength="120" required${state.busy ? " disabled" : ""}>
        </label>
        <label class="users-field">Email address
          <input name="email" type="email" autocomplete="email" maxlength="255" required${state.busy ? " disabled" : ""}>
        </label>
        <label class="users-field">Temporary password
          <input name="password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required${state.busy ? " disabled" : ""}>
          <small>Use at least 12 characters. The password is sent only to the API and is never saved in browser storage.</small>
        </label>
        <label class="users-field">Role
          <select name="role"${state.busy ? " disabled" : ""}>
            <option value="administrator">Administrator</option>
            <option value="healthcare_worker" selected>Healthcare Worker</option>
            <option value="viewer">Viewer</option>
          </select>
        </label>
        <div class="users-form-actions">
          <button class="button button-primary" type="submit"${state.busy || state.loading ? " disabled" : ""}>Create account</button>
        </div>
      </form>
    </section>

    <section class="users-panel" aria-labelledby="registered-users-heading">
      <div class="users-section-heading">
        <div><h2 id="registered-users-heading">Registered accounts</h2><p>Manage roles and account access for this care home.</p></div>
        <span class="users-count">${state.loaded ? state.users.length : "—"} accounts</span>
      </div>
      ${accountContent}
    </section>
  </div>`;
}
