import { API_BASE_URL } from "./api-config.js";

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class ApiError extends Error {
  constructor(message, status, payload = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

async function readResponse(response) {
  const responseText = await response.text();
  if (!responseText) return {};

  try {
    return JSON.parse(responseText);
  } catch {
    throw new Error("The MediBot server returned an unreadable response.");
  }
}

async function getCsrfToken() {
  const payload = await apiRequest("/api/auth/csrf", {
    redirectOnUnauthorized: false
  });
  if (typeof payload.csrf_token !== "string" || !payload.csrf_token) {
    throw new Error("The server did not provide a CSRF token.");
  }
  return payload.csrf_token;
}

export async function apiRequest(path, {
  method = "GET",
  body,
  headers: suppliedHeaders = {},
  redirectOnUnauthorized = true
} = {}) {
  const normalizedMethod = method.toUpperCase();
  const headers = { ...suppliedHeaders };

  if (MUTATING_METHODS.has(normalizedMethod)) {
    headers["X-CSRFToken"] = await getCsrfToken();
  }
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: normalizedMethod,
      credentials: "include",
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        "MediBot could not reach the API. Check the backend address, that Flask is running, and the CORS origin setting."
      );
    }
    throw error;
  }

  const payload = await readResponse(response);
  if (!response.ok) {
    if (response.status === 401 && redirectOnUnauthorized) {
      window.location.replace("./login.html");
    }
    throw new ApiError(
      payload.error || `The request failed with status ${response.status}.`,
      response.status,
      payload
    );
  }
  return payload;
}
