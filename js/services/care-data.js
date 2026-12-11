import { createDemoData } from "../data/demo-data.js";
import {
  listDeliveries,
  listMedicationEvents,
  listMedicationPlans,
  listMedicines,
  listPatients
} from "./care-api.js";

export function mapPatient(patient) {
  return {
    id: patient.id,
    legacyId: patient.legacy_id,
    name: patient.name,
    age: patient.age,
    room: patient.room ?? "",
    bedNumber: patient.bed_number ?? "",
    station: patient.station ?? "",
    medicationStatus: patient.medication_status ?? "",
    condition: patient.condition ?? "",
    isActive: patient.is_active,
    status: patient.is_active ? "Active" : "Inactive"
  };
}

export function mapMedicine(medicine) {
  return {
    id: medicine.id,
    legacyId: medicine.legacy_id,
    medicineId: medicine.medicine_code,
    name: medicine.name,
    description: medicine.description ?? "",
    notes: medicine.notes ?? "",
    isActive: medicine.is_active
  };
}

export function mapMedicationPlan(plan) {
  return {
    id: plan.id,
    legacyId: plan.legacy_id,
    patientId: plan.patient_id,
    catalogId: plan.medicine_id,
    quantity: plan.quantity ?? "",
    dosageInstructions: plan.dosage_instructions ?? "",
    dosage: plan.dosage_instructions ?? "",
    notes: plan.notes ?? "",
    scheduleNote: plan.schedule_note ?? "",
    startAt: plan.start_at,
    endAt: plan.end_at,
    isActive: plan.is_active,
    doseSchedules: plan.dose_schedules.map((schedule) => ({
      id: schedule.id,
      period: schedule.period,
      time: schedule.time.slice(0, 5)
    }))
  };
}

export function mapMedicationEvent(event) {
  return {
    id: event.id,
    medicationId: event.medication_plan_id,
    catalogId: event.medicine_id,
    patientId: event.patient_id,
    patientName: event.patient_name,
    medicineName: event.medicine_name,
    scheduledAt: event.scheduled_at,
    period: event.period ?? "",
    status: event.status,
    source: event.source,
    confirmationMethod: event.confirmation_method,
    confirmedAt: event.confirmed_at
  };
}

export function mapDelivery(delivery) {
  return {
    id: delivery.id,
    medicationEventId: delivery.medication_event_id,
    medicationId: delivery.medication_plan_id,
    patientId: delivery.patient_id,
    patientName: delivery.patient_name ?? "",
    medicineName: delivery.medicine_name ?? "",
    station: delivery.station ?? "",
    status: delivery.status,
    scheduledAt: delivery.scheduled_at,
    completedAt: delivery.completed_at,
    confirmationMethod: delivery.confirmation_method,
    confirmedAt: delivery.confirmed_at
  };
}

export async function loadCareData(role) {
  const canReadMedicationEvents = role === "administrator" || role === "healthcare_worker";
  const [patients, medicines, plans, medicationEvents, deliveries] = await Promise.all([
    listPatients(),
    listMedicines(),
    listMedicationPlans(),
    canReadMedicationEvents ? listMedicationEvents() : Promise.resolve([]),
    listDeliveries()
  ]);
  const { robot } = createDemoData();
  return {
    patients: patients.map(mapPatient),
    medicineCatalog: medicines.map(mapMedicine),
    medications: plans.map(mapMedicationPlan),
    medicationEvents: medicationEvents.map(mapMedicationEvent),
    deliveries: deliveries.map(mapDelivery),
    robot
  };
}
