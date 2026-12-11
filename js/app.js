import { renderDashboard } from "./modules/dashboard.js";
import {
  openPatientForm,
  readPatientForm,
  renderPatientManagement,
  updatePatientList
} from "./modules/patients.js";
import {
  addDoseScheduleRow,
  openAssignmentForm,
  openMedicineForm,
  openMedicationEventForm,
  readMedicineForm,
  readMedicationEventForm,
  readMedicationPlanForm,
  renderMedicationManagement,
  updateMedicationEventScheduleOptions,
  updateMedicationLists
} from "./modules/medications.js";
import {
  openDeliveryForm,
  readDeliveryForm,
  renderDeliveryManagement,
  updateDeliveryList,
  updateDeliveryTime
} from "./modules/deliveries.js";
import { renderUserManagement } from "./modules/user-management.js";
import { filterFaqPage, renderFaqPage } from "./modules/faq.js";
import {
  createMedicationPlan,
  createMedicationEvent,
  createDelivery,
  createMedicine,
  createPatient,
  deactivateMedicationPlan,
  deactivateMedicine,
  deactivatePatient,
  updateDeliveryStatus,
  updateMedicationEventStatus,
  updateMedicationPlan,
  updateMedicine,
  updatePatient
} from "./services/care-api.js";
import {
  loadCareData,
  mapDelivery,
  mapMedicationEvent,
  mapMedicationPlan,
  mapMedicine,
  mapPatient
} from "./services/care-data.js";
import {
  changeUserRole,
  createUser,
  deactivateUser,
  getCurrentUser,
  listUsers,
  logOut
} from "./services/auth.js";
import { confirmAction, showToast } from "./utils/ui.js";

const appShell = document.querySelector("#app-shell");
const sessionLoading = document.querySelector("#session-loading");
const viewRoot = document.querySelector("#view-root");
const pageTitle = document.querySelector("#page-title");
const pageContent = document.querySelector("#page-content");
const nav = document.querySelector("#primary-nav");
const sidebar = document.querySelector("#app-sidebar");
const menuButton = document.querySelector("#mobile-menu-button");
const logoutButton = document.querySelector("#logout-button");
const userManagementNav = document.querySelector("#user-management-nav");
const refreshButton = document.querySelector("#refresh-dashboard");
const pageLabels = {
  dashboard: "Dashboard",
  patients: "Patients",
  medications: "Medications",
  faq: "FAQ",
  users: "User management",
  navigation: "Robot navigation",
  monitoring: "Live monitoring",
  history: "Delivery history",
  settings: "Settings"
};
let currentView = "dashboard";
let currentUser;
let data;
const patientState = { search: "", medicationStatus: "all" };
const userManagementState = {
  users: [],
  loaded: false,
  loading: false,
  busy: false,
  error: "",
  notice: ""
};
const medicationState = {
  tab: "catalog",
  search: { catalog: "", assignments: "", history: "" },
  filters: { patientId: "all", catalogId: "all", status: "all" }
};
const deliveryState = { search: "", status: "all" };

function canManageRecords() {
  return currentUser?.role === "administrator" || currentUser?.role === "healthcare_worker";
}

function renderPlaceholder(view) {
  const descriptions = {
    patients: "Patient records are available in the Patient Management module.",
    medications: "Medication Management is available for catalog records, patient assignments, and caretaker-recorded schedules.",
    navigation: "The interactive care-home map, predefined routes, junctions, and patient stations will be added in the Robot Navigation stage.",
    monitoring: "Live-style robot location and delivery progress simulation will be added in the Robot Monitoring stage.",
    settings: "Application preferences and robot simulation settings will be added in the Settings stage."
  };
  return `<section class="placeholder-view"><h2>${pageLabels[view]} is coming next</h2><p>${descriptions[view]}</p></section>`;
}

function renderView(view) {
  if (view === "users" && currentUser?.role !== "administrator") {
    showToast("User management is available to administrators only.", "error");
    return;
  }
  currentView = view;
  pageTitle.textContent = pageLabels[view];
  if (view === "dashboard") viewRoot.innerHTML = renderDashboard(data);
  else if (view === "patients") {
    viewRoot.innerHTML = renderPatientManagement(data, patientState, currentUser.role);
    updatePatientList(viewRoot, data, patientState, currentUser.role);
  } else if (view === "medications") {
    viewRoot.innerHTML = renderMedicationManagement(data, medicationState, currentUser.role);
  } else if (view === "history") {
    viewRoot.innerHTML = renderDeliveryManagement(data, deliveryState, currentUser.role);
  } else if (view === "users") {
    viewRoot.innerHTML = renderUserManagement(userManagementState, currentUser.id);
    if (!userManagementState.loaded && !userManagementState.loading) {
      void loadUserAccounts();
    }
  } else if (view === "faq") {
    viewRoot.innerHTML = renderFaqPage();
    filterFaqPage(viewRoot, "");
  } else viewRoot.innerHTML = renderPlaceholder(view);
  nav.querySelectorAll("[data-view]").forEach((item) => {
    const active = item.dataset.view === view;
    item.classList.toggle("is-active", active);
    if (active) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  pageContent.focus({ preventScroll: true });
  sidebar.classList.remove("is-open");
  menuButton.setAttribute("aria-expanded", "false");
}

function renderUserManagementView() {
  if (currentView === "users") {
    viewRoot.innerHTML = renderUserManagement(userManagementState, currentUser.id);
  }
}

async function loadUserAccounts() {
  if (userManagementState.loading) return;
  userManagementState.loading = true;
  userManagementState.error = "";
  renderUserManagementView();
  try {
    userManagementState.users = await listUsers();
    userManagementState.loaded = true;
  } catch (error) {
    if (error.status === 401) {
      window.location.replace("./login.html");
      return;
    }
    userManagementState.error = error.message || "Accounts could not be loaded.";
  } finally {
    userManagementState.loading = false;
    renderUserManagementView();
  }
}

function showUserManagementError(error) {
  if (error.status === 401) {
    window.location.replace("./login.html");
    return;
  }
  userManagementState.error = error.message || "The account could not be updated.";
  userManagementState.notice = "";
}

function showToday() {
  document.querySelector("#today-label").textContent = new Intl.DateTimeFormat(undefined, {
    weekday: "short", month: "short", day: "numeric"
  }).format(new Date());
}

function displayUserProfile(user) {
  const roleLabels = {
    administrator: "Administrator",
    healthcare_worker: "Healthcare worker",
    viewer: "Viewer"
  };
  const name = typeof user.name === "string" && user.name.trim()
    ? user.name.trim()
    : "MediBot user";
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase() || "MB";
  const careHome = user.care_home?.name || "Care home";

  document.querySelector("#user-name").textContent = name;
  document.querySelector("#user-role").textContent = roleLabels[user.role] || "Care team";
  document.querySelector("#user-avatar").textContent = initials;
  document.querySelector("#user-avatar-header").textContent = initials;
  document.querySelector("#greeting-name").textContent = name;
  document.querySelector("#care-home-sidebar").textContent = careHome;
  document.querySelector("#care-home-heading").textContent = `${careHome} CARE HOME`;
  userManagementNav.hidden = user.role !== "administrator";
}

function showStartupError(error) {
  const section = document.createElement("section");
  section.className = "placeholder-view";
  const heading = document.createElement("h2");
  heading.textContent = "Unable to start MediBot";
  const message = document.createElement("p");
  message.textContent = error.message || "MediBot data could not be loaded.";
  const retry = document.createElement("button");
  retry.className = "button button-primary";
  retry.type = "button";
  retry.id = "retry-data-load";
  retry.textContent = "Retry";
  section.append(heading, message, retry);
  viewRoot.replaceChildren(section);
  sessionLoading.hidden = true;
  appShell.hidden = false;
}

async function initializeApp() {
  let user;
  try {
    user = await getCurrentUser();
  } catch (error) {
    showStartupError(error);
    return;
  }
  if (!user) {
    window.location.replace("./login.html");
    return;
  }

  currentUser = user;
  displayUserProfile(user);
  try {
    data = await loadCareData(user.role);
  } catch (error) {
    showStartupError(error);
    return;
  }

  sessionLoading.hidden = true;
  appShell.hidden = false;
  showToday();
  renderView("dashboard");
}

initializeApp();

function replaceRecord(records, record) {
  const existing = records.some((item) => item.id === record.id);
  return existing
    ? records.map((item) => item.id === record.id ? record : item)
    : [record, ...records];
}

function setFormBusy(form, busy, busyLabel) {
  form.dataset.busy = String(busy);
  const controls = form.querySelectorAll("input, select, textarea, button");
  controls.forEach((control) => {
    control.disabled = busy;
  });
  const submitButton = form.querySelector('[type="submit"]');
  if (!submitButton) return;
  if (busy) {
    submitButton.dataset.idleLabel = submitButton.textContent;
    submitButton.textContent = busyLabel;
  } else if (submitButton.dataset.idleLabel) {
    submitButton.textContent = submitButton.dataset.idleLabel;
    delete submitButton.dataset.idleLabel;
  }
}

viewRoot.addEventListener("click", async (event) => {
  if (event.target.closest("#retry-data-load")) {
    const retryButton = event.target.closest("#retry-data-load");
    if (!currentUser) {
      window.location.reload();
      return;
    }
    retryButton.disabled = true;
    try {
      data = await loadCareData(currentUser.role);
      renderView(currentView);
    } catch (error) {
      showStartupError(error);
      showToast(error.message || "Shared records could not be loaded.", "error");
    }
    return;
  }
});

nav.addEventListener("click", (event) => {
  const item = event.target.closest("[data-view]");
  if (item) renderView(item.dataset.view);
});

viewRoot.addEventListener("click", (event) => {
  const button = event.target.closest("[data-navigate]");
  if (button) renderView(button.dataset.navigate);
});

viewRoot.addEventListener("click", (event) => {
  if (currentView !== "history") return;
  const closeButton = event.target.closest("[data-close-delivery-dialog]");
  if (closeButton) {
    viewRoot.querySelector("#delivery-dialog")?.close();
    return;
  }
  const button = event.target.closest("[data-delivery-action='add']");
  if (!button || !canManageRecords()) return;
  if (!openDeliveryForm(viewRoot, data)) {
    showToast("Create an eligible Scheduled or Pending medication event first.", "warning");
  }
});

viewRoot.addEventListener("submit", async (event) => {
  if (currentView !== "users" || event.target.id !== "user-create-form") return;
  event.preventDefault();
  if (event.target.dataset.busy === "true") return;
  if (!event.target.reportValidity()) return;

  const form = event.target;
  form.dataset.busy = "true";
  const passwordInput = form.querySelector('[name="password"]');
  const newUser = {
    name: form.elements.name.value.trim(),
    email: form.elements.email.value.trim(),
    password: passwordInput.value,
    role: form.elements.role.value
  };
  passwordInput.value = "";
  form.querySelectorAll("input, select, button").forEach((control) => {
    control.disabled = true;
  });
  userManagementState.busy = true;
  userManagementState.error = "";
  userManagementState.notice = "";

  try {
    const response = await createUser(newUser);
    if (!response.user) throw new Error("The server did not return the created account.");
    userManagementState.users = [...userManagementState.users, response.user]
      .sort((first, second) => first.name.localeCompare(second.name));
    userManagementState.notice = `Account created for ${response.user.name}.`;
    form.reset();
  } catch (error) {
    showUserManagementError(error);
  } finally {
    passwordInput.value = "";
    delete form.dataset.busy;
    userManagementState.busy = false;
    renderUserManagementView();
  }
});

viewRoot.addEventListener("change", async (event) => {
  if (currentView !== "users" || userManagementState.busy) return;
  const select = event.target.closest("[data-user-role]");
  if (!select) return;

  userManagementState.busy = true;
  userManagementState.error = "";
  userManagementState.notice = "";
  renderUserManagementView();
  try {
    const response = await changeUserRole(select.dataset.userId, select.value);
    if (!response.user) throw new Error("The server did not return the updated account.");
    userManagementState.users = userManagementState.users.map((user) =>
      user.id === response.user.id ? response.user : user
    );
    userManagementState.notice = `${response.user.name}'s role was updated.`;

    if (response.user.id === currentUser.id && response.user.role !== "administrator") {
      currentUser = response.user;
      data.medicationEvents = [];
      displayUserProfile(currentUser);
      try {
        data = await loadCareData(currentUser.role);
      } catch (error) {
        showToast(error.message || "Some shared records could not be refreshed after the role change.", "error");
      }
      renderView("dashboard");
      showToast("Your role was updated. User management is no longer available.", "success");
      return;
    }
  } catch (error) {
    showUserManagementError(error);
  } finally {
    userManagementState.busy = false;
    renderUserManagementView();
  }
});

viewRoot.addEventListener("click", async (event) => {
  if (currentView !== "users") return;
  const button = event.target.closest("[data-deactivate-user]");
  if (!button) return;
  const user = userManagementState.users.find((item) => item.id === button.dataset.userId);
  if (!user || user.id === currentUser.id || !user.is_active) return;

  const confirmed = await confirmAction({
    title: "Deactivate account?",
    message: `${user.name} will no longer be able to sign in. Existing records will be retained.`,
    confirmLabel: "Deactivate account"
  });
  if (!confirmed) return;

  userManagementState.busy = true;
  userManagementState.error = "";
  userManagementState.notice = "";
  renderUserManagementView();
  try {
    const response = await deactivateUser(user.id);
    if (!response.user) throw new Error("The server did not return the updated account.");
    userManagementState.users = userManagementState.users.map((item) =>
      item.id === response.user.id ? response.user : item
    );
    userManagementState.notice = `${response.user.name}'s account was deactivated.`;
  } catch (error) {
    showUserManagementError(error);
  } finally {
    userManagementState.busy = false;
    renderUserManagementView();
  }
});

viewRoot.addEventListener("click", async (event) => {
  if (currentView !== "patients") return;
  const button = event.target.closest("[data-patient-action], [data-close-patient-dialog]");
  if (!button) return;

  if (button.hasAttribute("data-close-patient-dialog")) {
    viewRoot.querySelector("#patient-dialog").close();
    return;
  }
  if (button.dataset.patientAction === "add") {
    if (!canManageRecords()) return;
    openPatientForm(viewRoot);
    return;
  }

  const patient = data.patients.find((item) => item.id === button.dataset.patientId);
  if (!patient) {
    showToast("That patient record could not be found.", "error");
    return;
  }
  if (button.dataset.patientAction === "edit") {
    if (!canManageRecords() || !patient.isActive) return;
    openPatientForm(viewRoot, patient);
    return;
  }
  if (button.dataset.patientAction !== "deactivate" || !canManageRecords() || !patient.isActive) return;

  try {
    const confirmed = await confirmAction({
      title: "Deactivate patient record?",
      message: `${patient.name}'s profile will be marked inactive. Medication plans, history, and delivery records will be retained.`,
      confirmLabel: "Deactivate patient"
    });
    if (!confirmed) return;

    button.disabled = true;
    const updatedPatient = mapPatient(await deactivatePatient(patient.id));
    data.patients = replaceRecord(data.patients, updatedPatient);
    if (medicationState.filters.patientId === patient.id) medicationState.filters.patientId = "all";
    renderView("patients");
    showToast(`${patient.name}'s patient record was deactivated.`, "success");
  } catch (error) {
    button.disabled = false;
    showToast(error.message || "Patient could not be deactivated. Please try again.", "error");
  }
});

viewRoot.addEventListener("input", (event) => {
  if (currentView === "faq" && event.target.id === "faq-search") {
    filterFaqPage(viewRoot, event.target.value);
    return;
  }
  if (currentView !== "patients" || event.target.id !== "patient-search") return;
  patientState.search = event.target.value;
  updatePatientList(viewRoot, data, patientState, currentUser.role);
});

viewRoot.addEventListener("change", (event) => {
  if (currentView !== "patients" || event.target.id !== "patient-status-filter") return;
  patientState.medicationStatus = event.target.value;
  updatePatientList(viewRoot, data, patientState, currentUser.role);
});

viewRoot.addEventListener("submit", async (event) => {
  if (currentView !== "patients" || event.target.id !== "patient-form") return;
  event.preventDefault();
  if (!canManageRecords() || event.target.dataset.busy === "true" ||
      !event.target.reportValidity()) return;
  const form = event.target;
  const patientId = viewRoot.querySelector("#patient-dialog").dataset.patientId || null;
  let payload;
  try {
    payload = readPatientForm(form);
    setFormBusy(form, true, "Saving…");
    const response = patientId
      ? await updatePatient(patientId, payload)
      : await createPatient(payload);
    const patient = mapPatient(response);
    data.patients = replaceRecord(data.patients, patient);
    renderView("patients");
    showToast(patientId ? `${patient.name}'s details were updated.` : `${patient.name} was added to the patient directory.`, "success");
  } catch (error) {
    showToast(error.message || "Patient details could not be saved. Please try again.", "error");
  } finally {
    setFormBusy(form, false);
  }
});

viewRoot.addEventListener("click", async (event) => {
  if (currentView !== "medications") return;
  const button = event.target.closest("[data-med-tab], [data-med-action], [data-close-medication-dialog], [data-add-dose], [data-remove-dose]");
  if (!button) return;

  if (button.dataset.medTab) {
    if (button.dataset.medTab === "history" && currentUser.role === "viewer") return;
    medicationState.tab = button.dataset.medTab;
    renderView("medications");
    return;
  }
  if (button.hasAttribute("data-close-medication-dialog")) {
    button.closest("dialog").close();
    return;
  }
  if (button.dataset.medAction === "add-medication-event") {
    if (!canManageRecords()) return;
    if (!openMedicationEventForm(viewRoot, data)) {
      showToast("Create an active medication plan before recording an event.", "warning");
    }
    return;
  }
  if (button.hasAttribute("data-add-dose")) {
    addDoseScheduleRow(viewRoot.querySelector("#assignment-dialog"));
    return;
  }
  if (button.hasAttribute("data-remove-dose")) {
    button.closest(".dose-schedule-row").remove();
    return;
  }

  if (!canManageRecords()) return;
  if (button.dataset.medAction === "add-medicine") {
    openMedicineForm(viewRoot);
    return;
  }
  if (button.dataset.medAction === "add-assignment") {
    if (!data.patients.some((patient) => patient.isActive) ||
        !data.medicineCatalog.some((medicine) => medicine.isActive)) {
      showToast("Add at least one patient and one medicine before creating a medication plan.", "warning");
      return;
    }
    openAssignmentForm(viewRoot, data);
    return;
  }
  if (button.dataset.medAction === "edit-medicine") {
    const medicine = data.medicineCatalog.find((item) => item.id === button.dataset.medicineId);
    if (!medicine || !medicine.isActive) {
      showToast("That medicine record could not be found.", "error");
      return;
    }
    openMedicineForm(viewRoot, medicine);
    return;
  }
  if (button.dataset.medAction === "edit-assignment") {
    const assignment = data.medications.find((item) => item.id === button.dataset.assignmentId);
    if (!assignment || !assignment.isActive) {
      showToast("That medication plan could not be found.", "error");
      return;
    }
    openAssignmentForm(viewRoot, data, assignment);
    return;
  }

  if (button.dataset.medAction === "deactivate-medicine") {
    const medicine = data.medicineCatalog.find((item) => item.id === button.dataset.medicineId);
    if (!medicine || !medicine.isActive) return;
    const confirmed = await confirmAction({
      title: "Deactivate medicine?",
      message: `${medicine.name} will be marked inactive. Existing plans, history, and delivery records will be retained.`,
      confirmLabel: "Deactivate medicine"
    });
    if (!confirmed) return;
    button.disabled = true;
    try {
      const updatedMedicine = mapMedicine(await deactivateMedicine(medicine.id));
      data.medicineCatalog = replaceRecord(data.medicineCatalog, updatedMedicine);
      renderView("medications");
      showToast(`${medicine.name} was deactivated.`, "success");
    } catch (error) {
      button.disabled = false;
      showToast(error.message || "Medicine could not be deactivated.", "error");
    }
    return;
  }
  if (button.dataset.medAction === "deactivate-assignment") {
    const assignment = data.medications.find((item) => item.id === button.dataset.assignmentId);
    if (!assignment || !assignment.isActive) return;
    const medicine = data.medicineCatalog.find((item) => item.id === assignment.catalogId);
    const patient = data.patients.find((item) => item.id === assignment.patientId);
    const confirmed = await confirmAction({
      title: "Deactivate medication plan?",
      message: `The plan for ${medicine?.name ?? "this medicine"} and ${patient?.name ?? "this patient"} will be marked inactive. Existing history and delivery records will be retained.`,
      confirmLabel: "Deactivate plan"
    });
    if (!confirmed) return;
    button.disabled = true;
    try {
      const updatedPlan = mapMedicationPlan(await deactivateMedicationPlan(assignment.id));
      data.medications = replaceRecord(data.medications, updatedPlan);
      renderView("medications");
      showToast("Medication plan was deactivated.", "success");
    } catch (error) {
      button.disabled = false;
      showToast(error.message || "Medication plan could not be deactivated.", "error");
    }
  }
});

viewRoot.addEventListener("input", (event) => {
  if (currentView !== "medications") return;
  const searchFields = {
    "medicine-search": "catalog",
    "assignment-search": "assignments",
    "history-search": "history"
  };
  const section = searchFields[event.target.id];
  if (!section) return;
  medicationState.search[section] = event.target.value;
  updateMedicationLists(viewRoot, data, medicationState, currentUser.role);
});

viewRoot.addEventListener("input", (event) => {
  if (currentView !== "history" || event.target.id !== "delivery-search") return;
  deliveryState.search = event.target.value;
  updateDeliveryList(viewRoot, data, deliveryState, currentUser.role);
});

viewRoot.addEventListener("change", async (event) => {
  if (currentView === "medications" && event.target.matches("[data-event-plan-select]")) {
    updateMedicationEventScheduleOptions(viewRoot, data, event.target.value);
    return;
  }
  if (currentView === "history" && event.target.matches("[data-delivery-status]")) {
    if (!canManageRecords()) return;
    const select = event.target;
    const delivery = data.deliveries.find((item) => item.id === select.dataset.deliveryId);
    if (!delivery) return;
    const previousStatus = delivery.status;
    select.disabled = true;
    try {
      const updatedDelivery = mapDelivery(await updateDeliveryStatus(delivery.id, select.value));
      data.deliveries = replaceRecord(data.deliveries, updatedDelivery);
      updateDeliveryList(viewRoot, data, deliveryState, currentUser.role);
      showToast(`Delivery record status was updated to ${updatedDelivery.status}. This is not a physical delivery confirmation.`, "success");
    } catch (error) {
      select.value = previousStatus;
      select.disabled = false;
      showToast(error.message || "Delivery status could not be updated.", "error");
    }
    return;
  }
  if (currentView === "history" && event.target.id === "delivery-status-filter") {
    deliveryState.status = event.target.value;
    updateDeliveryList(viewRoot, data, deliveryState, currentUser.role);
    return;
  }

  if (currentView !== "medications") return;
  if (event.target.matches("[data-event-status]")) {
    if (!canManageRecords()) return;
    const select = event.target;
    const medicationEvent = data.medicationEvents.find((item) => item.id === select.dataset.eventId);
    if (!medicationEvent) return;
    const previousStatus = medicationEvent.status;
    select.disabled = true;
    try {
      const updatedEvent = mapMedicationEvent(await updateMedicationEventStatus(medicationEvent.id, select.value));
      data.medicationEvents = replaceRecord(data.medicationEvents, updatedEvent);
      updateMedicationLists(viewRoot, data, medicationState, currentUser.role);
      showToast(`Medication event status was updated to ${updatedEvent.status}. No robot confirmation was recorded.`, "success");
    } catch (error) {
      select.value = previousStatus;
      select.disabled = false;
      showToast(error.message || "Medication history status could not be updated.", "error");
    }
    return;
  }

  const filters = {
    "assignment-patient-filter": ["patientId", "assignments"],
    "assignment-medicine-filter": ["catalogId", "assignments"],
    "history-patient-filter": ["patientId", "history"],
    "history-medicine-filter": ["catalogId", "history"],
    "history-status-filter": ["status", "history"]
  };
  const filter = filters[event.target.id];
  if (filter) {
    medicationState.filters[filter[0]] = event.target.value;
    updateMedicationLists(viewRoot, data, medicationState, currentUser.role);
    return;
  }
});

viewRoot.addEventListener("submit", async (event) => {
  if (currentView !== "medications" || !canManageRecords() ||
      event.target.dataset.busy === "true") return;
  if (event.target.id === "medication-event-form") {
    event.preventDefault();
    if (!event.target.reportValidity()) return;
    const form = event.target;
    try {
      const payload = readMedicationEventForm(form, data);
      setFormBusy(form, true, "Recording…");
      const response = await createMedicationEvent(payload);
      const medicationEvent = mapMedicationEvent(response);
      data.medicationEvents = replaceRecord(data.medicationEvents, medicationEvent);
      medicationState.tab = "history";
      renderView("medications");
      showToast("Medication event was recorded as Scheduled. No administration or robot delivery was confirmed.", "success");
    } catch (error) {
      showToast(error.message || "Medication event could not be recorded.", "error");
    } finally {
      setFormBusy(form, false);
    }
    return;
  }
  if (event.target.id === "medicine-form") {
    event.preventDefault();
    if (!event.target.reportValidity()) return;
    const form = event.target;
    const medicineId = viewRoot.querySelector("#medicine-dialog").dataset.medicineId || null;
    try {
      const payload = readMedicineForm(form, data, medicineId);
      setFormBusy(form, true, "Saving…");
      const response = medicineId
        ? await updateMedicine(medicineId, payload)
        : await createMedicine(payload);
      const medicine = mapMedicine(response);
      data.medicineCatalog = replaceRecord(data.medicineCatalog, medicine);
      medicationState.tab = "catalog";
      renderView("medications");
      showToast(medicineId ? `${medicine.name} was updated.` : `${medicine.name} was added to the medicine database.`, "success");
    } catch (error) {
      showToast(error.message || "Medicine record could not be saved.", "error");
    } finally {
      setFormBusy(form, false);
    }
    return;
  }

  if (event.target.id === "assignment-form") {
    event.preventDefault();
    if (!event.target.reportValidity()) return;
    const form = event.target;
    const planId = viewRoot.querySelector("#assignment-dialog").dataset.assignmentId || null;
    try {
      const payload = readMedicationPlanForm(form, data);
      setFormBusy(form, true, "Saving…");
      const response = planId
        ? await updateMedicationPlan(planId, payload)
        : await createMedicationPlan(payload);
      data.medications = replaceRecord(data.medications, mapMedicationPlan(response));
      medicationState.tab = "assignments";
      renderView("medications");
      showToast(planId ? "Medication plan was updated." : "Medication plan was saved.", "success");
    } catch (error) {
      showToast(error.message || "Medication plan could not be saved.", "error");
    } finally {
      setFormBusy(form, false);
    }
  }
});

viewRoot.addEventListener("submit", async (event) => {
  if (currentView !== "history" || event.target.id !== "delivery-form") return;
  event.preventDefault();
  if (!canManageRecords() || event.target.dataset.busy === "true" ||
      !event.target.reportValidity()) return;
  const form = event.target;
  try {
    const payload = readDeliveryForm(form, data);
    setFormBusy(form, true, "Saving…");
    const response = await createDelivery(payload);
    const delivery = mapDelivery(response);
    data.deliveries = replaceRecord(data.deliveries, delivery);
    renderView("history");
    showToast("Scheduled delivery record was created. No robot was dispatched.", "success");
  } catch (error) {
    showToast(error.message || "Delivery record could not be created.", "error");
  } finally {
    setFormBusy(form, false);
  }
});

viewRoot.addEventListener("change", (event) => {
  if (currentView !== "history" || !event.target.matches("[data-delivery-event-select]")) return;
  updateDeliveryTime(
    viewRoot.querySelector("#delivery-form"),
    data,
    event.target.value
  );
});

refreshButton.addEventListener("click", async () => {
  if (refreshButton.disabled) return;
  const idleNodes = [...refreshButton.childNodes].map((node) => node.cloneNode(true));
  refreshButton.disabled = true;
  refreshButton.setAttribute("aria-busy", "true");
  refreshButton.textContent = "Refreshing…";
  try {
    data = await loadCareData(currentUser.role);
    renderView(currentView);
    showToast("Shared records were refreshed.", "success");
  } catch (error) {
    showToast(error.message || "Shared records could not be refreshed.", "error");
  } finally {
    refreshButton.replaceChildren(...idleNodes);
    refreshButton.disabled = false;
    refreshButton.removeAttribute("aria-busy");
  }
});

logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  try {
    await logOut();
    window.location.replace("./login.html");
  } catch (error) {
    showToast(error.message || "Unable to log out. Please try again.", "error");
  } finally {
    logoutButton.disabled = false;
  }
});

menuButton.addEventListener("click", () => {
  const isOpen = sidebar.classList.toggle("is-open");
  menuButton.setAttribute("aria-expanded", String(isOpen));
});

document.addEventListener("click", (event) => {
  if (window.innerWidth <= 760 && sidebar.classList.contains("is-open") &&
      !sidebar.contains(event.target) && !menuButton.contains(event.target)) {
    sidebar.classList.remove("is-open");
    menuButton.setAttribute("aria-expanded", "false");
  }
});

window.addEventListener("resize", () => {
  if (window.innerWidth > 760) {
    sidebar.classList.remove("is-open");
    menuButton.setAttribute("aria-expanded", "false");
  }
});
