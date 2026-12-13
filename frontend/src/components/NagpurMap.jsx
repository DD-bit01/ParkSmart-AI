import React, { useEffect } from 'react';
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet';
import L from 'leaflet';
import { Marker } from 'react-leaflet';
import { formatDistance, formatRelativeTime, getParkingVisualState, NAGPUR_CENTER } from '../utils/format';

// Clean blue origin pin icon via SVG data URL so Leaflet never loses bundled icon assets
const originIcon = new L.Icon({
  iconUrl:
    'data:image/svg+xml;base64,' +
    btoa(
      `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="#2563eb" stroke="#ffffff" stroke-width="2"><circle cx="12" cy="12" r="8"/></svg>`
    ),
  iconSize: [24, 24],
  iconAnchor: [12, 12],
});

function MapViewportSync({ center, selectedParking }) {
  const map = useMap();

  useEffect(() => {
    if (selectedParking) {
      map.flyTo([selectedParking.latitude, selectedParking.longitude], Math.max(map.getZoom(), 15), {
        duration: 0.6,
      });
    } else if (center) {
      map.flyTo([center.lat, center.lon], 14, { duration: 0.6 });
    }
  }, [center?.lat, center?.lon, selectedParking?.id, map]);

  return null;
}

export default function NagpurMap({
  origin,
  radiusMeters = 2000,
  parkings = [],
  selectedParking,
  onSelectParking,
  routeData,
  onNavigate,
  onReport,
  heightClass = 'h-[440px] lg:h-[580px]',
}) {
  const center = origin || NAGPUR_CENTER;

  const routeLatLngs =
    routeData?.geometry?.coordinates?.map(([lon, lat]) => [lat, lon]) || [];

  return (
    <div className={`relative w-full overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm ${heightClass}`}>
      <MapContainer
        center={[center.lat, center.lon]}
        zoom={14}
        className="h-full w-full"
        scrollWheelZoom={true}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapViewportSync center={center} selectedParking={selectedParking} />

        {/* Search Origin & Radius */}
        {origin && (
          <>
            <Marker position={[origin.lat, origin.lon]} icon={originIcon}>
              <Popup>
                <div className="text-xs font-medium text-slate-800">
                  Search Origin ({origin.lat.toFixed(4)}, {origin.lon.toFixed(4)})
                </div>
              </Popup>
            </Marker>
            <Circle
              center={[origin.lat, origin.lon]}
              radius={radiusMeters}
              pathOptions={{
                color: '#2563eb',
                weight: 1.5,
                dashArray: '5 5',
                fillColor: '#3b82f6',
                fillOpacity: 0.06,
              }}
            />
          </>
        )}

        {/* OSRM Route Polyline */}
        {routeLatLngs.length > 1 && (
          <Polyline
            positions={routeLatLngs}
            pathOptions={{ color: '#2563eb', weight: 5, opacity: 0.85 }}
          />
        )}

        {/* Parking Markers */}
        {parkings.map((p) => {
          const visual = getParkingVisualState(p);
          const isSelected = selectedParking?.id === p.id;
          return (
            <CircleMarker
              key={p.id}
              center={[p.latitude, p.longitude]}
              radius={isSelected ? 12 : 9}
              pathOptions={{
                color: isSelected ? '#1d4ed8' : '#ffffff',
                weight: isSelected ? 3.5 : 2,
                fillColor: visual.markerColor,
                fillOpacity: 0.95,
              }}
              eventHandlers={{
                click: () => onSelectParking && onSelectParking(p),
              }}
            >
              <Popup>
                <div className="min-w-[210px] space-y-1.5 text-slate-900">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-sm font-semibold leading-snug">{p.name}</h4>
                    {p.is_demo && (
                      <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                        DEMO
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-600">{p.street_name || p.address}</p>
                  <div className="flex items-center justify-between text-xs pt-1">
                    <span className="font-medium">{visual.driverStatusText}</span>
                    {p.distance_meters != null && (
                      <span className="text-slate-500">{formatDistance(p.distance_meters)}</span>
                    )}
                  </div>
                  {p.legal_status !== 'PROHIBITED' && (
                    <p className="text-xs text-slate-700">
                      Available:{' '}
                      <span className="font-semibold">
                        {p.status?.available_spaces ?? 0} / {p.capacity}
                      </span>{' '}
                      • {Math.round(p.status?.confidence ?? 0)}% confidence
                    </p>
                  )}
                  <p className="text-[11px] text-slate-500">
                    Updated: {formatRelativeTime(p.status?.updated_at)}
                  </p>
                  {p.legal_status !== 'PROHIBITED' && (
                    <div className="flex gap-1.5 pt-1">
                      {onNavigate && (
                        <button
                          onClick={() => onNavigate(p)}
                          className="flex-1 rounded-md bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700"
                        >
                          Navigate
                        </button>
                      )}
                      {onReport && (
                        <button
                          onClick={() => onReport(p)}
                          className="flex-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Report
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      {/* Map Status Legend */}
      <div className="pointer-events-auto absolute bottom-3 left-3 z-[400] flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-slate-200 bg-white/95 px-3 py-1.5 text-[11px] font-medium text-slate-700 shadow-sm backdrop-blur">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" /> Available
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-600" /> Full / Prohibited
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Stale / Uncertain
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-slate-500" /> Unverified
        </span>
      </div>
    </div>
  );
}
