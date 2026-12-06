/* The only module that talks to the server. */

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return {};
  }
}

export async function getConfig() {
  const response = await fetch("/api/config", { cache: "no-store" });

  if (!response.ok) throw new Error("HTTP " + response.status);

  return response.json();
}

export async function saveKey(key) {
  const response = await fetch("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gemini_api_key: key }),
  });

  return { ok: response.ok, data: await readJson(response) };
}

export async function resetKey() {
  const response = await fetch("/api/config", { method: "DELETE" });

  return readJson(response);
}

/*
  Ask for a plan. Throws an Error with `status` set for an HTTP failure, or
  `network = true` when the server could not be reached at all.
*/
export async function planTrip(message, threadId) {
  let response;

  try {
    response = await fetch("/api/travel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, thread_id: threadId }),
    });
  } catch (cause) {
    const error = new Error("The request never reached the server.");
    error.network = true;
    throw error;
  }

  const data = await readJson(response);

  if (!response.ok || data.success === false) {
    const error = new Error(data.error || "Request failed (HTTP " + response.status + ").");
    error.status = response.status;
    throw error;
  }

  return data;
}
