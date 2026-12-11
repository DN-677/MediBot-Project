import { apiRequest } from "./api.js";

export async function getCurrentUser() {
  try {
    const payload = await apiRequest("/api/auth/me", {
      redirectOnUnauthorized: false
    });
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
  const payload = await apiRequest("/api/auth/login", {
    method: "POST",
    body: { email, password },
    redirectOnUnauthorized: false
  });
  if (!payload.user || typeof payload.user.id !== "string") {
    throw new Error("The server returned an invalid user profile.");
  }
  return payload.user;
}

export async function logOut() {
  return apiRequest("/api/auth/logout", { method: "POST" });
}

export async function listUsers() {
  const payload = await apiRequest("/api/users");
  if (!Array.isArray(payload.users)) {
    throw new Error("The server returned an invalid user list.");
  }
  return payload.users;
}

export async function createUser(user) {
  return apiRequest("/api/users", {
    method: "POST",
    body: user
  });
}

export async function changeUserRole(userId, role) {
  return apiRequest(`/api/users/${encodeURIComponent(userId)}/role`, {
    method: "PATCH",
    body: { role }
  });
}

export async function deactivateUser(userId) {
  return apiRequest(`/api/users/${encodeURIComponent(userId)}/deactivate`, {
    method: "POST"
  });
}
