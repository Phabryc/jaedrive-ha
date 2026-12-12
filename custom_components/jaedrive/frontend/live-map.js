import { circleMarker, latLngBounds, map, polyline, TileLayer } from "./vendor/leaflet.js";

const TILE_PATH = "/api/map_tiles/raster/{z}/{x}/{y}.png";

class HomeAssistantTiles extends TileLayer {
  createTile(coords, done) {
    const tile = document.createElement("img");
    tile.alt = "";
    const request = new AbortController();
    let url;
    const cleanup = () => {
      tile.onload = tile.onerror = null;
      if (url) {
        URL.revokeObjectURL(url);
        url = undefined;
      }
    };
    tile.cancelRequest = () => {
      request.abort();
      cleanup();
    };

    (async () => {
      const response = await this.options.fetchTile(this.getTileUrl(coords), { signal: request.signal, redirect: "error" });
      if (!response.ok) throw new Error(`Map tile HTTP ${response.status}`);
      const blob = await response.blob();
      if (request.signal.aborted) return;
      url = URL.createObjectURL(blob);
      tile.onload = () => { cleanup(); done(null, tile); };
      tile.onerror = () => { cleanup(); done(new Error("Invalid map tile"), tile); };
      tile.src = url;
    })().catch((error) => {
      if (!request.signal.aborted) done(error, tile);
    });
    return tile;
  }
}

export class LiveRouteMap {
  constructor(fetchTile) {
    this.fetchTile = fetchTile;
    this.canvas = document.createElement("div");
    this.canvas.className = "map-canvas";
    this.style = document.createElement("link");
    this.style.rel = "stylesheet";
    this.style.href = new URL("./vendor/leaflet.css", import.meta.url).href;
    this.status = document.createElement("span");
    this.status.className = "map-status";
    this.status.setAttribute("role", "status");
    this.status.hidden = true;
  }

  render(holder, points, maxGap, tilesUnavailable) {
    this.status.textContent = tilesUnavailable;
    holder.replaceChildren(this.style, this.canvas, this.status);
    const last = points.at(-1);
    if (!this.map) {
      this.map = map(this.canvas, { scrollWheelZoom: false });
      this.map.setView([last.lat, last.lon], 16);
      new HomeAssistantTiles(TILE_PATH, {
        fetchTile: this.fetchTile,
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      })
        .on("tileabort tileunload", ({ tile }) => tile.cancelRequest())
        .on("loading", () => { this.status.hidden = true; })
        .on("tileerror", () => { this.status.hidden = false; })
        .addTo(this.map);
      this.route = polyline([], { color: "#03a3ee", weight: 4 }).addTo(this.map);
      this.marker = circleMarker([last.lat, last.lon], { radius: 7, color: "#fff", fillColor: "#03a3ee", fillOpacity: 1 }).addTo(this.map);
    }
    this.map.invalidateSize({ pan: false });
    const signature = JSON.stringify([points, maxGap]);
    if (signature === this.signature) return;
    this.signature = signature;
    const segments = [[]];
    for (const [i, point] of points.entries()) {
      if (i > 0 && point.t - points[i - 1].t > maxGap) segments.push([]);
      const lon = last.lon + ((point.lon - last.lon + 540) % 360) - 180;
      segments.at(-1).push([point.lat, lon]);
    }
    this.route.setLatLngs(segments);
    this.marker.setLatLng([last.lat, last.lon]);
    if (points.length > 1) this.map.fitBounds(latLngBounds(segments.flat()), { maxZoom: 16, padding: [20, 20], animate: false });
    else this.map.setView([last.lat, last.lon], 16, { animate: false });
  }

  remove() {
    this.map?.remove();
  }
}
