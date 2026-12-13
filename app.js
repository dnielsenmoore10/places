"use strict";

const DATA_URL = "./restaurants.json";
const TILE_URL = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";

const workspace = document.querySelector("#workspace");
const sidebar = document.querySelector("#sidebar");
const mapPanel = document.querySelector("#map-panel");
const toggleButton = document.querySelector("#sidebar-toggle");
const locateButton = document.querySelector("#locate-button");
const searchInput = document.querySelector("#search-input");
const restaurantList = document.querySelector("#restaurant-list");
const resultCount = document.querySelector("#result-count");
const placeCount = document.querySelector("#place-count");
const mapMessage = document.querySelector("#map-message");
const mobileMapTab = document.querySelector("#map-tab");
const mobileListTab = document.querySelector("#list-tab");
const mobileViewport = window.matchMedia("(max-width: 768px)");

const map = L.map("map", { zoomControl: false }).setView([40.7128, -73.98], 12);
L.control.zoom({ position: "bottomright" }).addTo(map);
L.tileLayer(TILE_URL, {
  attribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  subdomains: "abc",
  maxZoom: 20,
}).addTo(map);

const pinsLayer = L.featureGroup().addTo(map);
const entries = [];
let currentLocationMarker;
let mobileView = "map";

function showMapMessage(message) {
  mapMessage.textContent = message;
  mapMessage.hidden = false;
}

function clearMapMessage() {
  mapMessage.hidden = true;
  mapMessage.textContent = "";
}

function instagramURL(value) {
  try {
    const url = new URL(value);
    if (
      (url.protocol === "https:" || url.protocol === "http:") &&
      (url.hostname === "instagram.com" || url.hostname.endsWith(".instagram.com"))
    ) {
      return url.href;
    }
  } catch {
    return null;
  }
  return null;
}

function makePopup(restaurant) {
  const content = document.createElement("article");
  const title = document.createElement("h2");
  title.className = "popup-title";
  title.textContent = restaurant.name || "Saved place";
  content.append(title);

  if (restaurant.location) {
    const location = document.createElement("p");
    location.className = "popup-location";
    location.textContent = restaurant.location;
    content.append(location);
  }

  if (restaurant.notes) {
    const notes = document.createElement("p");
    notes.className = "popup-notes";
    notes.textContent = restaurant.notes;
    content.append(notes);
  }

  const links = document.createElement("div");
  links.className = "popup-links";
  const instagramHref = instagramURL(restaurant.ig_url);
  if (instagramHref) {
    const instagram = document.createElement("a");
    instagram.href = instagramHref;
    instagram.target = "_blank";
    instagram.rel = "noopener noreferrer";
    instagram.textContent = "View on Instagram ↗";
    links.append(instagram);
  }

  const directions = document.createElement("a");
  directions.href =
    "https://www.google.com/maps/dir/?api=1&destination=" +
    encodeURIComponent(`${restaurant.lat},${restaurant.lng}`);
  directions.target = "_blank";
  directions.rel = "noopener noreferrer";
  directions.textContent = "Directions ↗";
  links.append(directions);
  content.append(links);
  return content;
}

function visibleEntries() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  if (!query) return entries;
  return entries.filter(({ restaurant }) =>
    [restaurant.name, restaurant.location, restaurant.notes]
      .join(" ")
      .toLocaleLowerCase()
      .includes(query),
  );
}

function renderList(matches) {
  restaurantList.replaceChildren();
  if (!matches.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = entries.length
      ? "No saved places match your search."
      : "No restaurants to show yet. Add places to restaurants.json and refresh.";
    restaurantList.append(empty);
    return;
  }

  const fragment = document.createDocumentFragment();
  matches.forEach(({ restaurant, marker }, index) => {
    const item = document.createElement("button");
    item.className = "restaurant-card";
    item.type = "button";
    item.setAttribute("aria-label", `Show ${restaurant.name || "saved place"} on map`);

    const number = document.createElement("span");
    number.className = "card-number";
    number.textContent = String(index + 1).padStart(2, "0");

    const copy = document.createElement("span");
    copy.className = "card-copy";
    const name = document.createElement("span");
    name.className = "card-name";
    name.textContent = restaurant.name || "Saved place";
    copy.append(name);

    if (restaurant.location) {
      const location = document.createElement("span");
      location.className = "card-location";
      location.textContent = restaurant.location;
      copy.append(location);
    }

    item.append(number, copy);
    item.addEventListener("click", () => {
      const showOnMap = () => {
        map.flyTo(marker.getLatLng(), Math.max(map.getZoom(), 15), {
          duration: 0.65,
        });
        marker.openPopup();
      };
      if (mobileViewport.matches) {
        setMobileView("map");
        window.requestAnimationFrame(showOnMap);
      } else {
        showOnMap();
      }
    });
    fragment.append(item);
  });
  restaurantList.append(fragment);
}

function applySearch() {
  const matches = visibleEntries();
  pinsLayer.clearLayers();
  matches.forEach(({ marker }) => pinsLayer.addLayer(marker));
  renderList(matches);
  resultCount.textContent = `${matches.length} ${
    matches.length === 1 ? "place" : "places"
  }`;
}

function setSidebarOpen(open) {
  if (mobileViewport.matches) {
    setMobileView(open ? "list" : "map");
    return;
  }
  workspace.classList.toggle("sidebar-collapsed", !open);
  toggleButton.setAttribute("aria-expanded", String(open));
  toggleButton.textContent = open ? "Hide list" : "Show list";
  sidebar.setAttribute("aria-hidden", String(!open));
  sidebar.inert = !open;
  window.setTimeout(() => map.invalidateSize({ pan: false }), 220);
}

function setMobileView(view) {
  if (!mobileViewport.matches) return;

  mobileView = view;
  const showList = view === "list";
  workspace.classList.toggle("mobile-list", showList);
  workspace.classList.toggle("mobile-map", !showList);
  sidebar.setAttribute("aria-hidden", String(!showList));
  sidebar.inert = !showList;
  mapPanel.setAttribute("aria-hidden", String(showList));
  mapPanel.inert = showList;
  mobileMapTab.setAttribute("aria-selected", String(!showList));
  mobileMapTab.tabIndex = showList ? -1 : 0;
  mobileListTab.setAttribute("aria-selected", String(showList));
  mobileListTab.tabIndex = showList ? 0 : -1;
  toggleButton.setAttribute("aria-expanded", String(showList));
  window.requestAnimationFrame(() => map.invalidateSize({ pan: false }));
}

function updateResponsiveView() {
  if (mobileViewport.matches) {
    setMobileView(mobileView);
    return;
  }

  workspace.classList.remove("mobile-map", "mobile-list");
  const sidebarOpen = !workspace.classList.contains("sidebar-collapsed");
  sidebar.setAttribute("aria-hidden", String(!sidebarOpen));
  sidebar.inert = !sidebarOpen;
  mapPanel.setAttribute("aria-hidden", "false");
  mapPanel.inert = false;
  window.requestAnimationFrame(() => map.invalidateSize({ pan: false }));
}

function showLoadError(message) {
  placeCount.textContent = "Places unavailable";
  resultCount.textContent = "";
  restaurantList.replaceChildren();
  const error = document.createElement("p");
  error.className = "empty-state";
  error.textContent = message;
  restaurantList.append(error);
  showMapMessage(message);
}

async function loadRestaurants() {
  try {
    const response = await fetch(DATA_URL);
    if (!response.ok) {
      throw new Error(`Could not load restaurants.json (${response.status}).`);
    }
    const data = await response.json();
    if (!Array.isArray(data)) {
      throw new Error("restaurants.json must contain a list of places.");
    }
    if (!data.length) {
      entries.length = 0;
      placeCount.textContent = "No saved places";
      applySearch();
      showMapMessage("No restaurants yet. Add places to restaurants.json and refresh.");
      return;
    }

    const valid = data.filter(
      (restaurant) =>
        restaurant &&
        restaurant.lat !== null &&
        restaurant.lat !== "" &&
        restaurant.lng !== null &&
        restaurant.lng !== "" &&
        Number.isFinite(Number(restaurant.lat)) &&
        Number.isFinite(Number(restaurant.lng)),
    );
    if (!valid.length) {
      throw new Error("No restaurants with valid map coordinates were found.");
    }

    valid.forEach((restaurant) => {
      restaurant.lat = Number(restaurant.lat);
      restaurant.lng = Number(restaurant.lng);
      const marker = L.circleMarker([restaurant.lat, restaurant.lng], {
        radius: 7,
        color: "#fff",
        weight: 2,
        fillColor: "#245c49",
        fillOpacity: 0.95,
      }).bindPopup(makePopup(restaurant), { maxWidth: 300 });
      marker.addTo(pinsLayer);
      marker.on("click", () => {
        const card = [...restaurantList.querySelectorAll(".restaurant-card")].find(
          (button) =>
            button.getAttribute("aria-label") ===
            `Show ${restaurant.name || "saved place"} on map`,
        );
        card?.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
      entries.push({ restaurant, marker });
    });

    placeCount.textContent = `${entries.length} saved ${
      entries.length === 1 ? "place" : "places"
    }`;
    applySearch();
    if (entries.length === 1) {
      map.setView(entries[0].marker.getLatLng(), 15);
    } else {
      map.fitBounds(pinsLayer.getBounds(), { padding: [36, 36], maxZoom: 14 });
    }
    clearMapMessage();
  } catch (error) {
    console.error(error);
    showLoadError(
      error instanceof TypeError
        ? "Could not load restaurants.json. Serve this folder over HTTP and check that the file exists."
        : error.message,
    );
  }
}

toggleButton.addEventListener("click", () => {
  setSidebarOpen(workspace.classList.contains("sidebar-collapsed"));
});

mobileMapTab.addEventListener("click", () => setMobileView("map"));
mobileListTab.addEventListener("click", () => setMobileView("list"));
document.querySelector(".mobile-view-switcher").addEventListener("keydown", (event) => {
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  event.preventDefault();
  const nextTab = event.target === mobileMapTab ? mobileListTab : mobileMapTab;
  setMobileView(nextTab === mobileListTab ? "list" : "map");
  nextTab.focus();
});
mobileViewport.addEventListener("change", updateResponsiveView);
updateResponsiveView();

searchInput.addEventListener("input", applySearch);

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && document.activeElement === searchInput) {
    searchInput.value = "";
    applySearch();
    searchInput.blur();
  }
});

locateButton.addEventListener("click", () => {
  if (!("geolocation" in navigator)) {
    showMapMessage("Location is not available in this browser.");
    return;
  }

  locateButton.disabled = true;
  locateButton.setAttribute("aria-busy", "true");
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      const position = [coords.latitude, coords.longitude];
      map.flyTo(position, 15, { duration: 0.8 });
      if (currentLocationMarker) map.removeLayer(currentLocationMarker);
      currentLocationMarker = L.circleMarker(position, {
        radius: 8,
        color: "#fff",
        weight: 3,
        fillColor: "#4383c3",
        fillOpacity: 1,
      })
        .addTo(map)
        .bindPopup("You are here");
      currentLocationMarker.openPopup();
      clearMapMessage();
      locateButton.disabled = false;
      locateButton.removeAttribute("aria-busy");
    },
    (error) => {
      const messages = {
        1: "Location permission was denied. Allow location access in your browser to use this feature.",
        2: "Your location could not be determined. Try again in a moment.",
        3: "Location request timed out. Please try again.",
      };
      showMapMessage(messages[error.code] || "Unable to get your location.");
      locateButton.disabled = false;
      locateButton.removeAttribute("aria-busy");
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
  );
});

loadRestaurants();
