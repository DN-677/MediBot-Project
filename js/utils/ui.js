const toastRegion = document.querySelector("#toast-region");
const confirmDialog = document.querySelector("#confirm-dialog");
let toastSequence = 0;

const toastDetails = {
  success: { title: "Success", symbol: "✓" },
  warning: { title: "Please note", symbol: "!" },
  error: { title: "Something went wrong", symbol: "×" }
};

export function showToast(message, type = "success", duration = 4200) {
  const details = toastDetails[type];
  if (!details) throw new Error(`Unknown toast type: ${type}`);

  const toast = document.createElement("div");
  const copy = document.createElement("div");
  const title = document.createElement("strong");
  const description = document.createElement("p");
  const icon = document.createElement("span");
  const dismiss = document.createElement("button");
  const id = ++toastSequence;

  toast.className = `toast toast-${type}`;
  toast.dataset.toastId = String(id);
  icon.className = "toast-icon";
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = details.symbol;
  copy.className = "toast-copy";
  title.textContent = details.title;
  description.textContent = message;
  dismiss.className = "toast-dismiss";
  dismiss.type = "button";
  dismiss.setAttribute("aria-label", "Dismiss notification");
  dismiss.textContent = "×";
  dismiss.addEventListener("click", () => toast.remove());

  copy.append(title, description);
  toast.append(icon, copy, dismiss);
  toastRegion.append(toast);
  window.setTimeout(() => toast.remove(), duration);
}

export function confirmAction({ title, message, confirmLabel = "Confirm" }) {
  if (confirmDialog.open) throw new Error("A confirmation dialog is already open.");
  confirmDialog.querySelector("#confirm-title").textContent = title;
  confirmDialog.querySelector("#confirm-message").textContent = message;
  const confirmButton = confirmDialog.querySelector("#confirm-action");
  confirmButton.textContent = confirmLabel;
  confirmButton.value = "confirm";
  confirmDialog.showModal();

  return new Promise((resolve) => {
    confirmDialog.addEventListener("close", () => resolve(confirmDialog.returnValue === "confirm"), { once: true });
  });
}
