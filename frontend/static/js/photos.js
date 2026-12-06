/*
  A photograph for a destination.

  The eight curated places use the photographs shipped with the app. Any other
  destination uses its Wikipedia lead image, fetched from the public REST API.
*/

const CURATED = {
  jaipur: "jaipur", goa: "goa", kyoto: "kyoto", ladakh: "ladakh", leh: "ladakh",
  santorini: "santorini", bali: "bali", udaipur: "udaipur", kerala: "kerala",
  "kerala backwaters": "kerala", alleppey: "kerala", alappuzha: "kerala",
};

const CREDITS_PAGE = "https://github.com/PathakSiddhant/TravelBrain/blob/main/CREDITS.md";

/* Lead images that are maps, flags or crests make poor headers. */
const POOR_IMAGE = /(map|flag|locator|coat[_ ]of[_ ]arms|seal|logo)/i;

export async function destinationPhoto(name) {
  const key = String(name || "").trim().toLowerCase();

  if (!key) return null;

  if (CURATED[key]) {
    return {
      src: "/static/img/places/" + CURATED[key] + ".webp",
      page: CREDITS_PAGE,
      label: "Photo credits",
    };
  }

  try {
    const response = await fetch(
      "https://en.wikipedia.org/api/rest_v1/page/summary/" + encodeURIComponent(key.replace(/ /g, "_")),
      { headers: { Accept: "application/json" } }
    );

    if (!response.ok) return null;

    const data = await response.json();
    const thumb = data.thumbnail && data.thumbnail.source;

    if (!thumb || data.type === "disambiguation" || POOR_IMAGE.test(thumb)) return null;

    return {
      src: thumb.replace(/\/\d+px-/, "/1280px-"),
      fallback: thumb,
      page: data.content_urls && data.content_urls.desktop ? data.content_urls.desktop.page : CREDITS_PAGE,
      label: "Photo: Wikipedia",
    };
  } catch (error) {
    return null;
  }
}

/* Resolves with the first source that actually loads, or null. */
export function loadImage(sources) {
  const list = sources.filter(Boolean);

  return new Promise((resolve) => {
    const attempt = (index) => {
      if (index >= list.length) return resolve(null);

      const image = new Image();
      image.onload = () => resolve(list[index]);
      image.onerror = () => attempt(index + 1);
      image.src = list[index];
    };

    attempt(0);
  });
}
