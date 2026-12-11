const LOCAL_HOSTNAMES = new Set(["127.0.0.1", "localhost"]);

export function getApiBaseUrl(hostname) {
  return LOCAL_HOSTNAMES.has(hostname) ? `http://${hostname}:5000` : "";
}

export const API_BASE_URL = getApiBaseUrl(window.location.hostname);
