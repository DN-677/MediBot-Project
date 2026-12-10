const PERIODS = ["Morning", "Afternoon", "Evening"];
const STATUSES = ["Scheduled", "Pending", "Delivered", "Missed"];
const LEGACY_STATUS_MAP = {
  Completed: "Delivered",
  "In progress": "Pending",
  Scheduled: "Scheduled"
};
const LEGACY_MEDICATION_IDS = {
  "m-2001": "MED-2001",
  "m-2002": "MED-2002",
  "m-2003": "MED-2003",
  "m-2004": "MED-2004",
  "m-2005": "MED-2005"
};

function nextId(prefix, records) {
  const expression = new RegExp(`^${prefix}-(\\d+)$`);
  const highest = records.reduce((value, record) => {
    const match = expression.exec(record.id ?? "");
    return match ? Math.max(value, Number(match[1])) : value;
  }, 0);
  return `${prefix}-${String(highest + 1).padStart(4, "0")}`;
}

function nextMedicineCode(catalog, reserved = new Set()) {
  const existing = new Set([
    ...catalog.map((medicine) => String(medicine.medicineId ?? "").trim().toUpperCase()),
    ...reserved
  ]);
  let number = catalog.reduce((highest, medicine) => {
    const match = /^MED-(\d+)$/i.exec(medicine.medicineId ?? "");
    return match ? Math.max(highest, Number(match[1])) : highest;
  }, 0) + 1;
  let code = `MED-${String(number).padStart(4, "0")}`;
  while (existing.has(code)) {
    number += 1;
    code = `MED-${String(number).padStart(4, "0")}`;
  }
  return code;
}

function inferPeriod(time) {
  const hour = Number(time.slice(0, 2));
  if (hour < 12) return "Morning";
  if (hour < 17) return "Afternoon";
  return "Evening";
}

function parseLegacySchedule(value) {
  if (typeof value !== "string") return [];
  return [...value.matchAll(/(?:^|[,\s])(\d{1,2}:\d{2})(?=$|[,\s])/g)]
    .map((match) => match[1].padStart(5, "0"))
    .filter((time) => {
      const [hour, minute] = time.split(":").map(Number);
      return hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
    })
    .map((time) => ({ period: inferPeriod(time), time }));
}

function dateKey(date) {
  return `${date.getFullYear()}${String(date.getMonth() + 1).padStart(2, "0")}${String(date.getDate()).padStart(2, "0")}`;
}

function scheduledEventId(medicationId, patientId, catalogId, date, time) {
  return `dose-${medicationId}-${patientId}-${catalogId}-${dateKey(date)}-${time.replace(":", "")}`;
}

function normalizeCatalogAndAssignments(data) {
  let changed = false;
  const catalog = Array.isArray(data.medicineCatalog) ? data.medicineCatalog.map((item) => ({ ...item })) : [];
  const medications = data.medications.map((item) => ({ ...item }));
  const catalogIds = new Set(catalog.map((item) => item.id));
  const codes = new Set(catalog.map((item) => String(item.medicineId ?? "").trim().toUpperCase()).filter(Boolean));

  if (!Array.isArray(data.medicineCatalog)) changed = true;

  for (const medicine of catalog) {
    if (!medicine.id || catalogIds.size !== catalog.length) {
      if (!medicine.id) medicine.id = nextId("medicine", catalog);
      catalogIds.add(medicine.id);
      changed = true;
    }
    const code = String(medicine.medicineId ?? "").trim().toUpperCase();
    if (!code || codes.has(code) && catalog.filter((item) => String(item.medicineId ?? "").trim().toUpperCase() === code).length > 1) {
      medicine.medicineId = nextMedicineCode(catalog, codes);
      codes.add(medicine.medicineId);
      changed = true;
    } else {
      medicine.medicineId = code;
    }
    medicine.name = String(medicine.name ?? "Unnamed medicine");
    medicine.description = String(medicine.description ?? "");
    medicine.notes = String(medicine.notes ?? "");
  }

  for (const medication of medications) {
    let catalogMedicine = catalog.find((item) => item.id === medication.catalogId);
    if (!catalogMedicine) {
      const nameKey = String(medication.name ?? "").trim().toLocaleLowerCase();
      catalogMedicine = catalog.find((item) => item.name.trim().toLocaleLowerCase() === nameKey);
      if (!catalogMedicine) {
        const legacyCode = LEGACY_MEDICATION_IDS[medication.id];
        const medicineCode = legacyCode && !codes.has(legacyCode) ? legacyCode : nextMedicineCode(catalog, codes);
        catalogMedicine = {
          id: nextId("medicine", catalog),
          medicineId: medicineCode,
          name: String(medication.name ?? "Unnamed medicine").trim(),
          description: "Migrated demonstration medicine record.",
          notes: ""
        };
        catalog.push(catalogMedicine);
        catalogIds.add(catalogMedicine.id);
        codes.add(medicineCode);
      }
      medication.catalogId = catalogMedicine.id;
      changed = true;
    }

    if (medication.name !== catalogMedicine.name) {
      medication.name = catalogMedicine.name;
      changed = true;
    }
    if (typeof medication.dosageInstructions !== "string") {
      medication.dosageInstructions = String(medication.dosage ?? "");
      changed = true;
    }
    if (typeof medication.dosage !== "string") {
      medication.dosage = medication.dosageInstructions;
      changed = true;
    }
    if (typeof medication.quantity !== "string") {
      medication.quantity = "";
      changed = true;
    }
    if (typeof medication.notes !== "string") {
      medication.notes = "";
      changed = true;
    }
    if (!Array.isArray(medication.doseSchedules)) {
      medication.doseSchedules = parseLegacySchedule(medication.schedule);
      changed = true;
    }
    if (typeof medication.schedule !== "string") {
      medication.schedule = medication.doseSchedules.map((dose) => dose.time).join(", ");
      changed = true;
    }
  }

  return { catalog, medications, changed };
}

function ensureEventSnapshots(event, data) {
  const medication = data.medications.find((item) => item.id === event.medicationId);
  const patient = data.patients.find((item) => item.id === event.patientId);
  const medicine = data.medicineCatalog.find((item) => item.id === (event.catalogId ?? medication?.catalogId));
  const status = STATUSES.includes(event.status) ? event.status : LEGACY_STATUS_MAP[event.status] ?? "Scheduled";
  return {
    ...event,
    catalogId: event.catalogId ?? medication?.catalogId ?? null,
    patientName: event.patientName || patient?.name || "Archived patient",
    medicineName: event.medicineName || medicine?.name || medication?.name || "Archived medicine",
    period: PERIODS.includes(event.period) ? event.period : inferPeriod(new Date(event.scheduledAt).toTimeString().slice(0, 5)),
    status
  };
}

function eventFromDelivery(delivery, data) {
  const medication = data.medications.find((item) => item.id === delivery.medicationId);
  const patient = data.patients.find((item) => item.id === delivery.patientId);
  const medicine = data.medicineCatalog.find((item) => item.id === medication?.catalogId);
  if (!medication || !delivery.scheduledAt) return null;
  return {
    id: `legacy-${delivery.id}`,
    medicationId: medication.id,
    catalogId: medicine?.id ?? null,
    patientId: patient?.id ?? null,
    patientName: patient?.name ?? "Archived patient",
    medicineName: medicine?.name ?? medication.name,
    scheduledAt: delivery.scheduledAt,
    period: inferPeriod(new Date(delivery.scheduledAt).toTimeString().slice(0, 5)),
    status: LEGACY_STATUS_MAP[delivery.status] ?? "Scheduled",
    source: "demo-history"
  };
}

function upcomingEventsForMedication(data, medication, daysAhead = 6) {
  const patient = data.patients.find((item) => item.id === medication.patientId);
  const medicine = data.medicineCatalog.find((item) => item.id === medication.catalogId);
  if (!patient || !medicine || !Array.isArray(medication.doseSchedules)) return [];

  const events = [];
  const now = new Date();
  for (let offset = 0; offset <= daysAhead; offset += 1) {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
    for (const dose of medication.doseSchedules) {
      const [hour, minute] = dose.time.split(":").map(Number);
      const scheduledAt = new Date(date.getFullYear(), date.getMonth(), date.getDate(), hour, minute);
      if (scheduledAt < now) continue;
      events.push({
        id: scheduledEventId(medication.id, patient.id, medicine.id, date, dose.time),
        medicationId: medication.id,
        catalogId: medicine.id,
        patientId: patient.id,
        patientName: patient.name,
        medicineName: medicine.name,
        scheduledAt: scheduledAt.toISOString(),
        period: dose.period,
        status: "Scheduled",
        source: "schedule"
      });
    }
  }
  return events;
}

function addMissingUpcomingEvents(data) {
  const existingIds = new Set(data.medicationEvents.map((event) => event.id));
  const newEvents = data.medications.flatMap((medication) => upcomingEventsForMedication(data, medication))
    .filter((event) => !existingIds.has(event.id));
  if (!newEvents.length) return { data, changed: false };
  return {
    data: { ...data, medicationEvents: [...data.medicationEvents, ...newEvents] },
    changed: true
  };
}

export function prepareMedicationData(source) {
  const sourceSnapshot = JSON.stringify(source);
  const data = JSON.parse(sourceSnapshot);
  const normalized = normalizeCatalogAndAssignments(data);
  data.medicineCatalog = normalized.catalog;
  data.medications = normalized.medications;
  let events = Array.isArray(data.medicationEvents) ? data.medicationEvents.map((event) => ({ ...event })) : [];
  let changed = normalized.changed || !Array.isArray(data.medicationEvents);

  events = events.map((event) => ensureEventSnapshots(event, data));
  const existingEventIds = new Set(events.map((event) => event.id));
  for (const delivery of data.deliveries) {
    const event = eventFromDelivery(delivery, data);
    if (event && !existingEventIds.has(event.id)) {
      events.push(event);
      existingEventIds.add(event.id);
      changed = true;
    }
  }
  data.medicationEvents = events;
  const archived = archiveOrphanedMedicationEvents(data);
  const updated = addMissingUpcomingEvents(archived);
  changed = changed || updated.changed;
  return {
    data: updated.data,
    changed: changed || JSON.stringify(source) !== JSON.stringify(updated.data)
  };
}

export function addUpcomingEventsForMedication(data, medicationId) {
  const medication = data.medications.find((item) => item.id === medicationId);
  if (!medication) return data;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const retainedEvents = data.medicationEvents.filter((event) => {
    if (event.medicationId !== medicationId || event.status !== "Scheduled") return true;
    return new Date(event.scheduledAt) < today;
  });
  const retainedIds = new Set(retainedEvents.map((event) => event.id));
  const newEvents = upcomingEventsForMedication(data, medication).filter((event) => !retainedIds.has(event.id));
  return { ...data, medicationEvents: [...retainedEvents, ...newEvents] };
}

export function archiveOrphanedMedicationEvents(data) {
  const patientIds = new Set(data.patients.map((patient) => patient.id));
  const medicationIds = new Set(data.medications.map((medication) => medication.id));
  const medicineIds = new Set(data.medicineCatalog.map((medicine) => medicine.id));
  const now = Date.now();
  const medicationEvents = data.medicationEvents.flatMap((event) => {
    const hasMissingPatient = event.patientId && !patientIds.has(event.patientId);
    const hasMissingMedication = event.medicationId && !medicationIds.has(event.medicationId);
    const hasMissingMedicine = event.catalogId && !medicineIds.has(event.catalogId);
    const medication = data.medications.find((item) => item.id === event.medicationId);
    const hasMismatchedPatient = medication && event.patientId && medication.patientId !== event.patientId;
    const hasMismatchedMedicine = medication && event.catalogId && medication.catalogId !== event.catalogId;
    const hasMissingReference = hasMissingPatient || hasMissingMedication || hasMissingMedicine ||
      hasMismatchedPatient || hasMismatchedMedicine;
    const isUpcomingUnresolved = hasMissingReference &&
      new Date(event.scheduledAt).getTime() >= now &&
      (event.status === "Scheduled" || event.status === "Pending");

    if (isUpcomingUnresolved) return [];
    return [{
      ...event,
      patientId: hasMissingPatient || hasMismatchedPatient ? null : event.patientId,
      medicationId: hasMissingMedication ? null : event.medicationId,
      catalogId: hasMissingMedicine || hasMismatchedMedicine ? null : event.catalogId
    }];
  });
  return { ...data, medicationEvents };
}

export function removeMedicationAssignment(data, medicationId) {
  const nextData = {
    ...data,
    medications: data.medications.filter((item) => item.id !== medicationId),
    deliveries: data.deliveries.filter((item) => item.medicationId !== medicationId)
  };
  return archiveOrphanedMedicationEvents(nextData);
}

export function removeMedicineFromCatalog(data, catalogId) {
  const assignments = data.medications.filter((item) => item.catalogId === catalogId);
  const assignmentIds = new Set(assignments.map((item) => item.id));
  const nextData = {
    ...data,
    medicineCatalog: data.medicineCatalog.filter((item) => item.id !== catalogId),
    medications: data.medications.filter((item) => item.catalogId !== catalogId),
    deliveries: data.deliveries.filter((item) => !assignmentIds.has(item.medicationId))
  };
  return archiveOrphanedMedicationEvents(nextData);
}
