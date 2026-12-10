import { createDemoData } from "../data/demo-data.js";

const STORAGE_KEY = "medibot-data-v1";
const LEGACY_PATIENT_MEDICATION_STATUSES = {
  "p-1002": "Needs review",
  "p-1005": "No active medication"
};

export function loadData() {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved === null) {
    const initialData = createDemoData();
    saveData(initialData);
    return initialData;
  }

  try {
    const data = JSON.parse(saved);
    if (!data || !Array.isArray(data.patients) || !Array.isArray(data.medications) || !Array.isArray(data.deliveries)) {
      throw new Error("Stored MediBot data is missing required collections.");
    }
    let patientsMigrated = false;
    data.patients = data.patients.map((patient, index) => {
      const defaults = {
        bedNumber: String(index + 1).padStart(2, "0"),
        station: `Station ${String(index + 1).padStart(2, "0")}`,
        medicationStatus: LEGACY_PATIENT_MEDICATION_STATUSES[patient.id] || "On schedule"
      };
      const migrated = { ...patient };
      Object.entries(defaults).forEach(([key, value]) => {
        if (typeof migrated[key] !== "string" || migrated[key].trim() === "") {
          migrated[key] = value;
          patientsMigrated = true;
        }
      });
      return migrated;
    });
    if (patientsMigrated) saveData(data);
    return data;
  } catch (error) {
    console.error("Unable to load saved MediBot data.", error);
    throw new Error("MediBot data could not be loaded. Clear this site's LocalStorage to restore the demo data.");
  }
}

export function saveData(data) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
}
