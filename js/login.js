import { getCurrentUser, logIn } from "./services/auth.js";

const form = document.querySelector("#login-form");
const emailInput = document.querySelector("#login-email");
const passwordInput = document.querySelector("#login-password");
const passwordToggle = document.querySelector("#password-toggle");
const submitButton = document.querySelector("#login-submit");
const errorMessage = document.querySelector("#login-error");

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function setBusy(isBusy) {
  submitButton.disabled = isBusy;
  submitButton.textContent = isBusy ? "Signing in…" : "Sign in";
}

passwordToggle.addEventListener("click", () => {
  const showPassword = passwordInput.type === "password";
  passwordInput.type = showPassword ? "text" : "password";
  passwordToggle.textContent = showPassword ? "Hide" : "Show";
  passwordToggle.setAttribute("aria-label", showPassword ? "Hide password" : "Show password");
  passwordToggle.setAttribute("aria-pressed", String(showPassword));
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;

  errorMessage.hidden = true;
  setBusy(true);
  try {
    await logIn(emailInput.value.trim(), passwordInput.value);
    passwordInput.value = "";
    window.location.replace("./index.html");
  } catch (error) {
    passwordInput.value = "";
    showError(error.status === 401 ? "Email or password is incorrect." : error.message);
  } finally {
    setBusy(false);
  }
});

async function redirectIfAlreadySignedIn() {
  try {
    if (await getCurrentUser()) window.location.replace("./index.html");
  } catch (error) {
    showError(error.message);
  }
}

redirectIfAlreadySignedIn();
