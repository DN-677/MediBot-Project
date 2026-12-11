import { apiRequest } from "./api.js";

function collection(payload, key) {
  if (!Array.isArray(payload[key])) {
    throw new Error(`The server returned an invalid ${key.replaceAll("_", " ")} list.`);
  }
  return payload[key];
}

function record(payload, key) {
  if (!payload[key] || typeof payload[key] !== "object") {
    throw new Error(`The server returned an invalid ${key.replaceAll("_", " ")} record.`);
  }
  return payload[key];
}

async function getCollection(path, key) {
  return collection(await apiRequest(path), key);
}

async function getRecord(path, key) {
  return record(await apiRequest(path), key);
}

async function writeRecord(path, method, body, key) {
  return record(await apiRequest(path, { method, body }), key);
}

export const listPatients = () => getCollection("/api/patients", "patients");
export const getPatient = (id) => getRecord(`/api/patients/${encodeURIComponent(id)}`, "patient");
export const createPatient = (body) => writeRecord("/api/patients", "POST", body, "patient");
export const updatePatient = (id, body) => writeRecord(`/api/patients/${encodeURIComponent(id)}`, "PATCH", body, "patient");
export const deactivatePatient = (id) => writeRecord(`/api/patients/${encodeURIComponent(id)}/deactivate`, "POST", undefined, "patient");

export const listMedicines = () => getCollection("/api/medicines", "medicines");
export const getMedicine = (id) => getRecord(`/api/medicines/${encodeURIComponent(id)}`, "medicine");
export const createMedicine = (body) => writeRecord("/api/medicines", "POST", body, "medicine");
export const updateMedicine = (id, body) => writeRecord(`/api/medicines/${encodeURIComponent(id)}`, "PATCH", body, "medicine");
export const deactivateMedicine = (id) => writeRecord(`/api/medicines/${encodeURIComponent(id)}/deactivate`, "POST", undefined, "medicine");

export const listMedicationPlans = () => getCollection("/api/medication-plans", "medication_plans");
export const getMedicationPlan = (id) => getRecord(`/api/medication-plans/${encodeURIComponent(id)}`, "medication_plan");
export const createMedicationPlan = (body) => writeRecord("/api/medication-plans", "POST", body, "medication_plan");
export const updateMedicationPlan = (id, body) => writeRecord(`/api/medication-plans/${encodeURIComponent(id)}`, "PATCH", body, "medication_plan");
export const deactivateMedicationPlan = (id) => writeRecord(`/api/medication-plans/${encodeURIComponent(id)}/deactivate`, "POST", undefined, "medication_plan");

export const listMedicationEvents = () => getCollection("/api/medication-events", "medication_events");
export const getMedicationEvent = (id) => getRecord(`/api/medication-events/${encodeURIComponent(id)}`, "medication_event");
export const createMedicationEvent = (body) =>
  writeRecord("/api/medication-events", "POST", body, "medication_event");
export const updateMedicationEventStatus = (id, status) =>
  writeRecord(`/api/medication-events/${encodeURIComponent(id)}/status`, "PATCH", { status }, "medication_event");

export const listDeliveries = () => getCollection("/api/deliveries", "deliveries");
export const getDelivery = (id) => getRecord(`/api/deliveries/${encodeURIComponent(id)}`, "delivery");
export const createDelivery = (body) =>
  writeRecord("/api/deliveries", "POST", body, "delivery");
export const updateDeliveryStatus = (id, status) =>
  writeRecord(`/api/deliveries/${encodeURIComponent(id)}/status`, "PATCH", { status }, "delivery");
