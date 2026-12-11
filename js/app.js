import { renderDashboard } from "./modules/dashboard.js";
import {
  createPatientRecord,
  openPatientForm,
  removePatient,
  renderPatientManagement,
  updatePatientList
} from "./modules/patients.js";
import {
  addDoseScheduleRow,
  createMedicineRecord,
  createMedicationAssignment,
  deleteMedicineRecord,
  deleteMedicationAssignment,
  openAssignmentForm,
  openMedicineForm,
  renderMedicationManagement,
  updateMedicationEventStatus,
  updateMedicationLists
} from "./modules/medications.js";
import { renderUserManagement } from "./modules/user-management.js";
import { filterFaqPage, renderFaqPage } from "./modules/faq.js";
import { archiveOrphanedMedicationEvents, prepareMedicationData } from "./services/medication-data.js";
import {
  changeUserRole,
  createUser,
  deactivateUser,
  getCurrentUser,
  listUsers,
  logOut
} from "./services/auth.js";
import { loadData, saveData } from "./services/storage.js";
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

function renderPlaceholder(view) {
  const descriptions = {
    patients: "Patient records are available in the Patient Management module.",
    medications: "Medication Management is available for catalog records, patient assignments, and caretaker-recorded schedules.",
    navigation: "The interactive care-home map, predefined routes, junctions, and patient stations will be added in the Robot Navigation stage.",
    monitoring: "Live-style robot location and delivery progress simulation will be added in the Robot Monitoring stage.",
    history: "Searchable delivery records and delivery status tracking will be added in the Delivery History stage.",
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
    viewRoot.innerHTML = renderPatientManagement(data, patientState);
    updatePatientList(viewRoot, data, patientState);
  } else if (view === "medications") {
    viewRoot.innerHTML = renderMedicationManagement(data, medicationState);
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
  section.append(heading, message);
  pageContent.replaceChildren(section);
  sessionLoading.hidden = true;
  appShell.hidden = false;
}

async function initializeApp() {
  let user;
  try {
    user = await getCurrentUser();
  } catch {
    window.location.replace("./login.html");
    return;
  }
  if (!user) {
    window.location.replace("./login.html");
    return;
  }

  currentUser = user;
  displayUserProfile(user);
  try {
    const loadedData = loadData();
    const preparedMedicationData = prepareMedicationData(loadedData);
    data = preparedMedicationData.data;
    if (preparedMedicationData.changed) saveData(data);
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

nav.addEventListener("click", (event) => {
  const item = event.target.closest("[data-view]");
  if (item) renderView(item.dataset.view);
});

viewRoot.addEventListener("click", (event) => {
  const button = event.target.closest("[data-navigate]");
  if (button) renderView(button.dataset.navigate);
});

viewRoot.addEventListener("submit", async (event) => {
  if (currentView !== "users" || event.target.id !== "user-create-form") return;
  event.preventDefault();
  if (!event.target.reportValidity()) return;

  const form = event.target;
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
    userManagementState.busy = false;
    renderUserManagementView();
  }
});

viewRoot.addEventListener("change", async (event) => {
  if (currentView !== "users") return;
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
      displayUserProfile(currentUser);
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
    openPatientForm(viewRoot);
    return;
  }

  const patient = data.patients.find((item) => item.id === button.dataset.patientId);
  if (!patient) {
    showToast("That patient record could not be found.", "error");
    return;
  }
  if (button.dataset.patientAction === "edit") {
    openPatientForm(viewRoot, patient);
    return;
  }
  if (button.dataset.patientAction !== "delete") return;

  try {
    const confirmed = await confirmAction({
      title: "Delete patient record?",
      message: `Delete ${patient.name}? Their linked demonstration medications and delivery records will also be removed.`,
      confirmLabel: "Delete patient"
    });
    if (!confirmed) return;

    const nextData = archiveOrphanedMedicationEvents(removePatient(data, patient.id));
    saveData(nextData);
    data = nextData;
    if (medicationState.filters.patientId === patient.id) medicationState.filters.patientId = "all";
    renderView("patients");
    showToast(`${patient.name}'s patient record was deleted.`, "success");
  } catch (error) {
    console.error("Unable to delete patient.", error);
    showToast(error.message || "Patient could not be deleted. Please try again.", "error");
  }
});

viewRoot.addEventListener("input", (event) => {
  if (currentView === "faq" && event.target.id === "faq-search") {
    filterFaqPage(viewRoot, event.target.value);
    return;
  }
  if (currentView !== "patients" || event.target.id !== "patient-search") return;
  patientState.search = event.target.value;
  updatePatientList(viewRoot, data, patientState);
});

viewRoot.addEventListener("change", (event) => {
  if (currentView !== "patients" || event.target.id !== "patient-status-filter") return;
  patientState.medicationStatus = event.target.value;
  updatePatientList(viewRoot, data, patientState);
});

viewRoot.addEventListener("submit", (event) => {
  if (currentView !== "patients" || event.target.id !== "patient-form") return;
  event.preventDefault();
  if (!event.target.reportValidity()) return;

  try {
    const patientId = viewRoot.querySelector("#patient-dialog").dataset.patientId || null;
    const nextData = createPatientRecord(event.target, data, patientId);
    const patient = nextData.patients.find((item) => item.id === (patientId || nextData.patients[0].id));
    saveData(nextData);
    data = nextData;
    renderView("patients");
    showToast(patientId ? `${patient.name}'s details were updated.` : `${patient.name} was added to the patient directory.`, "success");
  } catch (error) {
    console.error("Unable to save patient record.", error);
    showToast(error.message || "Patient details could not be saved. Please try again.", "error");
  }
});

viewRoot.addEventListener("click", async (event) => {
  if (currentView !== "medications") return;
  const button = event.target.closest("[data-med-tab], [data-med-action], [data-close-medication-dialog], [data-add-dose], [data-remove-dose]");
  if (!button) return;

  if (button.dataset.medTab) {
    medicationState.tab = button.dataset.medTab;
    renderView("medications");
    return;
  }
  if (button.hasAttribute("data-close-medication-dialog")) {
    button.closest("dialog").close();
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

  if (button.dataset.medAction === "add-medicine") {
    openMedicineForm(viewRoot);
    return;
  }
  if (button.dataset.medAction === "add-assignment") {
    if (!data.patients.length || !data.medicineCatalog.length) {
      showToast("Add at least one patient and one medicine before creating a medication plan.", "warning");
      return;
    }
    openAssignmentForm(viewRoot, data);
    return;
  }
  if (button.dataset.medAction === "edit-medicine") {
    const medicine = data.medicineCatalog.find((item) => item.id === button.dataset.medicineId);
    if (!medicine) {
      showToast("That medicine record could not be found.", "error");
      return;
    }
    openMedicineForm(viewRoot, medicine);
    return;
  }
  if (button.dataset.medAction === "edit-assignment") {
    const assignment = data.medications.find((item) => item.id === button.dataset.assignmentId);
    if (!assignment) {
      showToast("That medication plan could not be found.", "error");
      return;
    }
    openAssignmentForm(viewRoot, data, assignment);
    return;
  }

  try {
    if (button.dataset.medAction === "delete-medicine") {
      const medicine = data.medicineCatalog.find((item) => item.id === button.dataset.medicineId);
      if (!medicine) {
        showToast("That medicine record could not be found.", "error");
        return;
      }
      const assignmentCount = data.medications.filter((item) => item.catalogId === medicine.id).length;
      const confirmed = await confirmAction({
        title: "Delete medicine from database?",
        message: `Delete ${medicine.name}? ${assignmentCount ? `${assignmentCount} patient medication plan(s) and their linked dashboard delivery records will also be removed.` : "Any linked dashboard delivery records will also be removed."} Historical medication records will remain archived by name.`,
        confirmLabel: "Delete medicine"
      });
      if (!confirmed) return;

      const nextData = deleteMedicineRecord(data, medicine.id);
      saveData(nextData);
      data = nextData;
      if (medicationState.filters.catalogId === medicine.id) medicationState.filters.catalogId = "all";
      renderView("medications");
      showToast(`${medicine.name} was removed from the medicine database.`, "success");
      return;
    }
    if (button.dataset.medAction === "delete-assignment") {
      const assignment = data.medications.find((item) => item.id === button.dataset.assignmentId);
      if (!assignment) {
        showToast("That medication plan could not be found.", "error");
        return;
      }
      const medicine = data.medicineCatalog.find((item) => item.id === assignment.catalogId);
      const patient = data.patients.find((item) => item.id === assignment.patientId);
      const confirmed = await confirmAction({
        title: "Delete medication plan?",
        message: `Remove ${medicine?.name ?? assignment.name} from ${patient?.name ?? "this patient"}? Linked dashboard delivery records will also be removed; previous medication history is retained.`,
        confirmLabel: "Delete plan"
      });
      if (!confirmed) return;

      const nextData = deleteMedicationAssignment(data, assignment.id);
      saveData(nextData);
      data = nextData;
      renderView("medications");
      showToast("Medication plan was removed.", "success");
    }
  } catch (error) {
    console.error("Unable to delete medication data.", error);
    showToast(error.message || "Medication data could not be deleted. Please try again.", "error");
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
  updateMedicationLists(viewRoot, data, medicationState);
});

viewRoot.addEventListener("change", (event) => {
  if (currentView !== "medications") return;
  if (event.target.matches("[data-event-status]")) {
    try {
      const eventId = event.target.dataset.eventId;
      const status = event.target.value;
      const nextData = updateMedicationEventStatus(data, eventId, status);
      saveData(nextData);
      data = nextData;
      updateMedicationLists(viewRoot, data, medicationState);
      showToast(`Medication status saved as ${status} (manual record).`, "success");
    } catch (error) {
      console.error("Unable to update medication history status.", error);
      showToast(error.message || "Medication status could not be updated.", "error");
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
  if (!filter) return;
  medicationState.filters[filter[0]] = event.target.value;
  updateMedicationLists(viewRoot, data, medicationState);
});

viewRoot.addEventListener("submit", (event) => {
  if (currentView !== "medications") return;
  if (event.target.id === "medicine-form") {
    event.preventDefault();
    if (!event.target.reportValidity()) return;
    try {
      const medicineId = viewRoot.querySelector("#medicine-dialog").dataset.medicineId || null;
      const nextData = createMedicineRecord(event.target, data, medicineId);
      const medicine = nextData.medicineCatalog.find((item) => item.id === (medicineId || nextData.medicineCatalog[nextData.medicineCatalog.length - 1].id));
      saveData(nextData);
      data = nextData;
      medicationState.tab = "catalog";
      renderView("medications");
      showToast(medicineId ? `${medicine.name} was updated.` : `${medicine.name} was added to the medicine database.`, "success");
    } catch (error) {
      console.error("Unable to save medicine record.", error);
      showToast(error.message || "Medicine record could not be saved.", "error");
    }
    return;
  }

  if (event.target.id === "assignment-form") {
    event.preventDefault();
    if (!event.target.reportValidity()) return;
    try {
      const assignmentId = viewRoot.querySelector("#assignment-dialog").dataset.assignmentId || null;
      const nextData = createMedicationAssignment(event.target, data, assignmentId);
      const assignment = nextData.medications.find((item) => item.id === (assignmentId || nextData.medications[nextData.medications.length - 1].id));
      saveData(nextData);
      data = nextData;
      medicationState.tab = "assignments";
      renderView("medications");
      showToast(assignmentId ? `${assignment.name} medication plan was updated.` : `${assignment.name} was assigned to a patient.`, "success");
    } catch (error) {
      console.error("Unable to save medication plan.", error);
      showToast(error.message || "Medication plan could not be saved.", "error");
    }
  }
});

document.querySelector("#refresh-dashboard").addEventListener("click", () => {
  if (currentView !== "dashboard") renderView("dashboard");
  else {
    viewRoot.innerHTML = renderDashboard(data);
    showToast("Dashboard overview is up to date.", "success");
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
