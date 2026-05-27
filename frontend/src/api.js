const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export async function analyzeResume(file, includeJobs, location) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("include_jobs", includeJobs ? "true" : "false");
  formData.append("location", location || "");

  const response = await fetch(`${API_BASE_URL}/analyze-resume`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message = data?.detail || "Resume analysis failed. Please try again.";
    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }

  return data;
}
