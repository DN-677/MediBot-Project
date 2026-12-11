import { API_BASE_URL } from "./api-config.js";

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      credentials: "include",
      headers: options.headers || {}
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        "MediBot could not reach the API. Check the backend address, that Flask is running, and the CORS origin setting."
      );
    }
    throw error;
  }

  const responseText = await response.text();
  let payload = {};
  if (responseText) {
    try {
      payload = JSON.parse(responseText);
    } catch {
      throw new Error("The MediBot server returned an unreadable response.");
    }
  }

  if (!response.ok) {
    const message = payload.error || `The request failed with status ${response.status}.`;
    throw new ApiError(message, response.status);
  }
  return payload;
}

async function csrfHeaders() {
  const payload = await request("/api/auth/csrf");
  if (typeof payload.csrf_token !== "string" || !payload.csrf_token) {
    throw new Error("The server did not provide a CSRF token.");
  }
  return {
    "Content-Type": "application/json",
    "X-CSRFToken": payload.csrf_token
  };
}

export async function getCurrentUser() {
  try {
    const payload = await request("/api/auth/me");
    if (!payload.user || typeof payload.user.id !== "string") {
      throw new Error("The server returned an invalid user profile.");
    }
    return payload.user;
  } catch (error) {
    if (error.status === 401) return null;
    throw error;
  }
}

export async function logIn(email, password) {
  const headers = await csrfHeaders();
  const payload = await request("/api/auth/login", {
    method: "POST",
    headers,
    body: JSON.stringify({ email, password })
  });
  if (!payload.user || typeof payload.user.id !== "string") {
    throw new Error("The server returned an invalid user profile.");
  }
  return payload.user;
}

export async function logOut() {
  return request("/api/auth/logout", {
    method: "POST",
    headers: await csrfHeaders()
  });
}

export async function listUsers() {
  const payload = await request("/api/users");
  if (!Array.isArray(payload.users)) {
    throw new Error("The server returned an invalid user list.");
  }
  return payload.users;
}

export async function createUser(user) {
  return request("/api/users", {
    method: "POST",
    headers: await csrfHeaders(),
    body: JSON.stringify(user)
  });
}

export async function changeUserRole(userId, role) {
  return request(`/api/users/${encodeURIComponent(userId)}/role`, {
    method: "PATCH",
    headers: await csrfHeaders(),
    body: JSON.stringify({ role })
  });
}

export async function deactivateUser(userId) {
  return request(`/api/users/${encodeURIComponent(userId)}/deactivate`, {
    method: "POST",
    headers: await csrfHeaders()
  });
}
