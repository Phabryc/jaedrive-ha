import { circleMarker, latLngBounds, map, polyline, tileLayer } from "./vendor/leaflet.js";

export class LiveRouteMap {
  constructor() {
    this.canvas = document.createElement("div");
    this.canvas.className = "map-canvas";
    this.style = document.createElement("link");
    this.style.rel = "stylesheet";
    this.style.href = new URL("./vendor/leaflet.css", import.meta.url).href;
  }

  render(holder, points, maxGap) {
    holder.replaceChildren(this.style, this.canvas);
    const last = points.at(-1);
    if (!this.map) {
      this.map = map(this.canvas, { scrollWheelZoom: false });
      this.map.setView([last.lat, last.lon], 16);
      tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      }).addTo(this.map);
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
