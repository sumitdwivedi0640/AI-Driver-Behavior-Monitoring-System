export const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

export async function fetchIncidents(limit = 50) {
  const res = await fetch(`${API_BASE}/api/incidents?limit=${limit}`);
  const data = await res.json();
  return data?.items || [];
}

