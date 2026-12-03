import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

type Place = { lat: number; lng: number };

type Props = {
  /** Where the listing is. */
  home: Place;
  /** True when the website gives only the area, so the point is the middle of the area, not the address. */
  approximate: boolean;
  /** Where the student studies, shown for orientation. */
  campus: Place & { name: string };
};

const APPROXIMATE_RADIUS_M = 600;

// The listing page's map (user tests T11 and T12: "where is it?"): the home, and where the student studies.
// Remount it (key) for another listing; it doesn't follow prop changes.
export default function ListingMap({ home, approximate, campus }: Props) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!container.current) return;
    const map = L.map(container.current, { center: [home.lat, home.lng], zoom: 15, scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    const marker = approximate
      ? L.circle([home.lat, home.lng], { radius: APPROXIMATE_RADIUS_M, color: "#e55242", weight: 2, fillColor: "#e55242", fillOpacity: 0.15 })
      : L.circleMarker([home.lat, home.lng], { radius: 9, color: "#fff9f3", weight: 2, fillColor: "#e55242", fillOpacity: 1 });
    marker.bindTooltip(approximate ? "The listing’s area" : "The listing", { direction: "top" }).addTo(map);
    L.circleMarker([campus.lat, campus.lng], { radius: 6, color: "#fff9f3", weight: 2, fillColor: "#4c2730", fillOpacity: 1 })
      .bindTooltip(`Where you study: ${campus.name}`, { direction: "top" })
      .addTo(map);
    // Both in view, but not zoomed out to all of Bern when the campus is right next door.
    const bounds = approximate ? (marker as L.Circle).getBounds() : L.latLngBounds([[home.lat, home.lng]]);
    map.fitBounds(bounds.extend([campus.lat, campus.lng]), { padding: [28, 28], maxZoom: 15 });
    const resize = window.setTimeout(() => map.invalidateSize(), 50);
    return () => {
      window.clearTimeout(resize);
      map.remove();
    };
  }, [home.lat, home.lng, approximate, campus.lat, campus.lng, campus.name]);

  return <div aria-label="Map showing where the listing is and where you study" className="map-box listing-map" ref={container} role="img" />;
}
