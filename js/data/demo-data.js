function daysAgo(days, hour, minute = 0) {
  const date = new Date();
  date.setDate(date.getDate() - days);
  date.setHours(hour, minute, 0, 0);
  return date.toISOString();
}

export function createDemoData() {
  const patients = [
    { id: "p-1001", name: "Margaret Wilson", age: 82, room: "A-12", bedNumber: "01", station: "Station 01", medicationStatus: "On schedule", condition: "Hypertension", initials: "MW", status: "Active" },
    { id: "p-1002", name: "Arthur Bennett", age: 76, room: "B-04", bedNumber: "02", station: "Station 02", medicationStatus: "Needs review", condition: "Type 2 diabetes", initials: "AB", status: "Active" },
    { id: "p-1003", name: "Eleanor Davis", age: 89, room: "A-08", bedNumber: "01", station: "Station 03", medicationStatus: "On schedule", condition: "Osteoporosis", initials: "ED", status: "Active" },
    { id: "p-1004", name: "Robert Thompson", age: 81, room: "C-15", bedNumber: "01", station: "Station 04", medicationStatus: "On schedule", condition: "Heart health", initials: "RT", status: "Active" },
    { id: "p-1005", name: "Dorothy Harris", age: 77, room: "B-11", bedNumber: "02", station: "Station 05", medicationStatus: "No active medication", condition: "Arthritis", initials: "DH", status: "Active" }
  ];

  const medications = [
    { id: "m-2001", name: "Amlodipine", dosage: "5 mg", patientId: "p-1001", schedule: "08:00, 20:00" },
    { id: "m-2002", name: "Metformin", dosage: "500 mg", patientId: "p-1002", schedule: "08:00, 18:00" },
    { id: "m-2003", name: "Calcium + D3", dosage: "600 mg", patientId: "p-1003", schedule: "09:00" },
    { id: "m-2004", name: "Atorvastatin", dosage: "10 mg", patientId: "p-1004", schedule: "20:00" },
    { id: "m-2005", name: "Paracetamol", dosage: "500 mg", patientId: "p-1005", schedule: "As needed" }
  ];

  const deliveries = [
    { id: "d-3001", patientId: "p-1001", medicationId: "m-2001", station: "Station 01", status: "Completed", scheduledAt: daysAgo(0, 8, 0), completedAt: daysAgo(0, 8, 12) },
    { id: "d-3002", patientId: "p-1002", medicationId: "m-2002", station: "Station 02", status: "In progress", scheduledAt: daysAgo(0, 9, 0), completedAt: null },
    { id: "d-3003", patientId: "p-1003", medicationId: "m-2003", station: "Station 03", status: "Scheduled", scheduledAt: daysAgo(0, 10, 0), completedAt: null },
    { id: "d-3004", patientId: "p-1004", medicationId: "m-2004", station: "Station 04", status: "Completed", scheduledAt: daysAgo(1, 20, 0), completedAt: daysAgo(1, 20, 9) },
    { id: "d-3005", patientId: "p-1005", medicationId: "m-2005", station: "Station 05", status: "Completed", scheduledAt: daysAgo(2, 8, 30), completedAt: daysAgo(2, 8, 44) },
    { id: "d-3006", patientId: "p-1001", medicationId: "m-2001", station: "Station 01", status: "Completed", scheduledAt: daysAgo(3, 8, 0), completedAt: daysAgo(3, 8, 10) },
    { id: "d-3007", patientId: "p-1002", medicationId: "m-2002", station: "Station 02", status: "Completed", scheduledAt: daysAgo(4, 8, 0), completedAt: daysAgo(4, 8, 15) },
    { id: "d-3008", patientId: "p-1003", medicationId: "m-2003", station: "Station 03", status: "Completed", scheduledAt: daysAgo(6, 9, 0), completedAt: daysAgo(6, 9, 11) }
  ];

  return {
    patients,
    medications,
    deliveries,
    robot: {
      status: "Online",
      currentStation: "Junction B",
      destination: "Station 02",
      battery: 76,
      progress: 64
    }
  };
}
