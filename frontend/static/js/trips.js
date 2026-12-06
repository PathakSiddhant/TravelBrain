/* Saved trips, kept in this browser only. */

const KEY = "travelbrain.trips";
const MAX_TRIPS = 8;

export function loadTrips() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) || "[]");

    return Array.isArray(list) ? list : [];
  } catch (error) {
    return [];
  }
}

function write(list) {
  // Plans are text, but if the browser's quota is full drop the oldest trip and retry.
  // An empty list is written as it is, so deleting the last trip sticks.
  for (let trim = 0; trim <= list.length; trim++) {
    try {
      localStorage.setItem(KEY, JSON.stringify(list.slice(0, list.length - trim)));
      return;
    } catch (error) {
      continue;
    }
  }
}

export function saveTrip(trip) {
  const rest = loadTrips().filter((item) => item.id !== trip.id);

  write([{ ...trip, updated: Date.now() }, ...rest].slice(0, MAX_TRIPS));
}

export function removeTrip(id) {
  write(loadTrips().filter((item) => item.id !== id));
}
