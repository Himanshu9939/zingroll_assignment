const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export async function fetchFeed({ seed = "", page = 1, pageSize = 5 } = {}) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (seed) {
    params.set("seed", seed);
  }

  const response = await fetch(`${API_BASE}/api/feed/?${params.toString()}`);
  if (!response.ok) {
    throw new Error(`Feed request failed (${response.status})`);
  }
  return response.json();
}

export async function recordVideoView(videoId) {
  try {
    const response = await fetch(`${API_BASE}/api/videos/${videoId}/view/`, {
      method: "POST",
    });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}

export async function toggleVideoLike(videoId, action = "like") {
  const response = await fetch(`${API_BASE}/api/videos/${videoId}/like/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  if (!response.ok) {
    throw new Error(`Like request failed (${response.status})`);
  }
  return response.json();
}
