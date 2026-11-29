const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getHealth: () => request("/health"),
  updateApiKey: (geminiApiKey) =>
    request("/settings/api-key", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ gemini_api_key: geminiApiKey }),
    }),
  getSegments: (status = "ALL") => {
    const query = status && status !== "ALL" ? `?status=${encodeURIComponent(status)}` : "";
    return request(`/segments${query}`);
  },
  getSegmentDetail: (id) => request(`/segments/${id}`),
  evaluateSegment: (id, payload = {}) =>
    request(`/segments/${id}/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  resetSegment: (id) =>
    request(`/segments/${id}/reset`, {
      method: "POST",
    }),
  uploadSegment: (formData) =>
    request("/segments/upload", {
      method: "POST",
      body: formData,
    }),
  analyzeFile: (formData) =>
    request("/segments/analyze-file", {
      method: "POST",
      body: formData,
    }),
};
