import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Crosshair,
  Search,
  Sparkles,
  Navigation,
  ExternalLink,
  AlertCircle,
  X,
} from 'lucide-react';
import NagpurMap from '../components/NagpurMap';
import Road3DShowcase from '../components/Road3DShowcase';
import ParkingCard from '../components/ParkingCard';
import ReportModal from '../components/ReportModal';
import { parkingApi } from '../services/api';
import {
  formatDistance,
  formatDuration,
  NAGPUR_CENTER,
  NAGPUR_PRESETS,
} from '../utils/format';

export default function DiscoveryPage() {
  // Default search origin starts at Sitabuldi (Nagpur) or user-selected location;
  // map fallback remains Nagpur city center (21.1458, 79.0882).
  const [origin, setOrigin] = useState({ lat: 21.1449, lon: 79.0846, label: 'Sitabuldi, Nagpur' });
  const [searchQuery, setSearchQuery] = useState('');
  const [searchingPlace, setSearchingPlace] = useState(false);

  const [radiusM, setRadiusM] = useState(2500);
  const [vehicleType, setVehicleType] = useState('ALL');
  const [sortBy, setSortBy] = useState('recommended');
  const [includeDemo, setIncludeDemo] = useState(false);

  const [nearbyList, setNearbyList] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const [selectedParking, setSelectedParking] = useState(null);
  const [routeData, setRouteData] = useState(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [reportTarget, setReportTarget] = useState(null);
  const [toastMsg, setToastMsg] = useState('');

  const fetchDiscoveryData = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const vehParam = vehicleType === 'ALL' ? undefined : vehicleType;
      const [nearbyRes, recRes] = await Promise.all([
        parkingApi.nearby({
          lat: origin.lat,
          lon: origin.lon,
          radius_m: radiusM,
          vehicle_type: vehParam,
          sort_by: sortBy === 'recommended' ? 'distance' : sortBy,
          include_prohibited: true,
          include_demo: includeDemo,
        }),
        parkingApi.recommend({
          origin_lat: origin.lat,
          origin_lon: origin.lon,
          radius_m: radiusM,
          vehicle_type: vehParam,
          exclude_stale: false,
          include_unverified: true,
          include_demo: includeDemo,
          limit: 10,
        }),
      ]);
      setNearbyList(nearbyRes);
      setRecommendations(recRes.recommendations || []);
    } catch (err) {
      setErrorMsg(
        err.response?.data?.detail ||
          'Unable to reach ParkSmart backend. Please ensure the API server is running.'
      );
    } finally {
      setLoading(false);
    }
  }, [origin.lat, origin.lon, radiusM, vehicleType, sortBy, includeDemo]);

  useEffect(() => {
    fetchDiscoveryData();
  }, [fetchDiscoveryData]);

  const recById = useMemo(() => {
    const map = {};
    for (const r of recommendations) {
      map[r.parking.id] = r;
    }
    return map;
  }, [recommendations]);

  const displayedParkings = useMemo(() => {
    if (sortBy !== 'recommended') return nearbyList;
    // Put AI-recommended locations first in rank order, followed by remaining nearby locations
    const recOrder = recommendations.map((r) => r.parking);
    const recIds = new Set(recOrder.map((p) => p.id));
    const rest = nearbyList.filter((p) => !recIds.has(p.id));
    return [...recOrder, ...rest];
  }, [sortBy, nearbyList, recommendations]);

  const handleUseMyLocation = () => {
    if (!navigator.geolocation) {
      setToastMsg('Geolocation is not supported by your browser; centered on Nagpur.');
      setOrigin({ ...NAGPUR_CENTER, label: 'Nagpur Centre' });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setOrigin({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          label: 'Your current location',
        });
        setRouteData(null);
        setToastMsg('Centered on your GPS location.');
      },
      () => {
        setOrigin({ ...NAGPUR_CENTER, label: 'Nagpur Centre (Fallback)' });
        setToastMsg('Location permission declined; using Nagpur city center.');
      },
      { timeout: 8000 }
    );
  };

  const handlePlaceSearch = async (e) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (!q) return;

    // Check quick local preset match first
    const preset = NAGPUR_PRESETS.find((p) =>
      p.label.toLowerCase().includes(q.toLowerCase())
    );
    if (preset) {
      setOrigin({ lat: preset.lat, lon: preset.lon, label: `${preset.label}, Nagpur` });
      setRouteData(null);
      return;
    }

    setSearchingPlace(true);
    try {
      const resp = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(
          `${q}, Nagpur, Maharashtra, India`
        )}`
      );
      const data = await resp.json();
      if (Array.isArray(data) && data.length > 0) {
        setOrigin({
          lat: parseFloat(data[0].lat),
          lon: parseFloat(data[0].lon),
          label: data[0].display_name.split(',').slice(0, 2).join(', '),
        });
        setRouteData(null);
      } else {
        setToastMsg(`No Nagpur location matched "${q}". Try Sitabuldi, Dharampeth, or Sadar.`);
      }
    } catch {
      setToastMsg('Address lookup unavailable right now. Use area chips below.');
    } finally {
      setSearchingPlace(false);
    }
  };

  const handleNavigate = async (parking) => {
    setSelectedParking(parking);
    setRouteLoading(true);
    try {
      const res = await parkingApi.route({
        origin_lat: origin.lat,
        origin_lon: origin.lon,
        parking_id: parking.id,
      });
      setRouteData(res);
    } catch {
      setToastMsg('Could not calculate route right now.');
    } finally {
      setRouteLoading(false);
    }
  };

  const topRec = recommendations[0] || null;

  return (
    <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
      {/* Interactive 3D WebGL Nagpur Road with Rolling Tyres, Car & Two-Wheeler */}
      <Road3DShowcase vehicleType={vehicleType} onSelectVehicle={setVehicleType} />

      {/* Top Search & Filter Controls */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <form onSubmit={handlePlaceSearch} className="flex flex-1 gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search Nagpur area or destination (e.g. Sitabuldi, Dharampeth, Sadar)..."
                className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-blue-500 focus:bg-white focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={searchingPlace}
              className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {searchingPlace ? 'Searching...' : 'Search'}
            </button>
            <button
              type="button"
              onClick={handleUseMyLocation}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              title="Use my current location"
            >
              <Crosshair className="h-4 w-4 text-blue-600" />
              <span className="hidden sm:inline">Locate me</span>
            </button>
          </form>

          {/* Filters */}
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={vehicleType}
              onChange={(e) => setVehicleType(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
              aria-label="Vehicle type"
            >
              <option value="ALL">All Vehicles</option>
              <option value="CAR">Car</option>
              <option value="TWO_WHEELER">Two-Wheeler</option>
            </select>

            <select
              value={radiusM}
              onChange={(e) => setRadiusM(Number(e.target.value))}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
              aria-label="Search radius"
            >
              <option value={500}>Radius: 500 m</option>
              <option value={1000}>Radius: 1 km</option>
              <option value={2500}>Radius: 2.5 km</option>
              <option value={4000}>Radius: 4 km</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
              aria-label="Sort results"
            >
              <option value="recommended">Sort: Best AI Match</option>
              <option value="distance">Sort: Nearest</option>
              <option value="available">Sort: Most Available</option>
              <option value="confidence">Sort: Highest Confidence</option>
            </select>

            <button
              type="button"
              onClick={() => setIncludeDemo((v) => !v)}
              className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                includeDemo
                  ? 'border-amber-300 bg-amber-50 text-amber-800'
                  : 'border-emerald-300 bg-emerald-50 text-emerald-800'
              }`}
            >
              {includeDemo ? 'Mode: Real + Demo' : 'Mode: Real Nagpur Spots'}
            </button>
          </div>
        </div>

        {/* Nagpur Focus Corridor Chips */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-medium text-slate-500">Nagpur Corridors:</span>
            {NAGPUR_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => {
                  setOrigin({ lat: p.lat, lon: p.lon, label: `${p.label}, Nagpur` });
                  setRouteData(null);
                }}
                className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                  origin.label.includes(p.label)
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <span className="text-xs text-slate-500">
            Showing around <strong className="text-slate-700">{origin.label}</strong>
          </span>
        </div>
      </div>

      {toastMsg && (
        <div className="mt-3 flex items-center justify-between rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-medium text-blue-800">
          <span>{toastMsg}</span>
          <button onClick={() => setToastMsg('')}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Intelligent Top Side-Lane Recommendation Banner */}
      {topRec && (
        <div className="mt-4 flex flex-col justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-emerald-800">
                  Best Recommended Side-Lane Parking
                </span>
                <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-emerald-700 shadow-sm">
                  Score {Math.round(topRec.score)}/100
                </span>
              </div>
              <p className="mt-0.5 text-sm font-bold text-slate-900">{topRec.parking.name}</p>
              <p className="text-xs text-slate-600">{topRec.reason}</p>
            </div>
          </div>

          <button
            onClick={() => handleNavigate(topRec.parking)}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          >
            <Navigation className="h-4 w-4" />
            Navigate ({formatDistance(topRec.distance_meters)})
          </button>
        </div>
      )}

      {/* Active Route Summary Panel */}
      {(routeData || routeLoading) && (
        <div className="mt-4 rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
          {routeLoading ? (
            <p className="text-sm text-slate-600">Calculating route via OpenStreetMap OSRM...</p>
          ) : (
            routeData && (
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-800">
                      Route to {selectedParking?.name}
                    </span>
                    <span className="text-xs text-slate-500">via {routeData.provider}</span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-slate-900">
                    {formatDistance(routeData.distance_meters)} • Estimated travel time:{' '}
                    {formatDuration(routeData.duration_seconds)}
                  </p>
                  {routeData.warning && (
                    <p className="mt-1 text-xs text-amber-700">{routeData.warning}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={routeData.external_links?.google_maps}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    Google Maps <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                  <a
                    href={routeData.external_links?.openstreetmap}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    OpenStreetMap <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                  <button
                    onClick={() => setRouteData(null)}
                    className="rounded-xl px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100"
                  >
                    Clear route
                  </button>
                </div>
              </div>
            )
          )}
        </div>
      )}

      {/* Main Split View: Interactive Map + Nearby Parking List */}
      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <NagpurMap
            origin={origin}
            radiusMeters={radiusM}
            parkings={displayedParkings}
            selectedParking={selectedParking}
            onSelectParking={setSelectedParking}
            routeData={routeData}
            onNavigate={handleNavigate}
            onReport={(p) => setReportTarget(p)}
          />
          <p className="mt-2 text-[11px] text-slate-500">
            Records marked <strong>DEMO</strong> contain simulated hackathon demonstration data.
            Unverified locations are labeled and never presented as confirmed legal parking.
          </p>
        </div>

        <div className="space-y-3 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-700">
              Nearby Parking ({displayedParkings.length})
            </h2>
            {loading && <span className="text-xs text-slate-500">Updating...</span>}
          </div>

          {!loading && displayedParkings.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
              <p className="text-sm font-semibold text-slate-800">
                No parking locations found within {formatDistance(radiusM)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Try increasing the search radius or selecting another Nagpur corridor.
              </p>
              <button
                onClick={() => setRadiusM(4000)}
                className="mt-3 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Expand radius to 4 km
              </button>
            </div>
          ) : (
            <div className="max-h-[580px] space-y-3 overflow-y-auto pr-1">
              {displayedParkings.map((parking) => (
                <ParkingCard
                  key={parking.id}
                  parking={parking}
                  isSelected={selectedParking?.id === parking.id}
                  recommendationMeta={recById[parking.id]}
                  onSelect={setSelectedParking}
                  onNavigate={handleNavigate}
                  onReport={(p) => setReportTarget(p)}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      {reportTarget && (
        <ReportModal
          parking={reportTarget}
          onClose={() => setReportTarget(null)}
          onSuccess={() => {
            setToastMsg(`Thank you! Availability updated for ${reportTarget.name}.`);
            fetchDiscoveryData();
          }}
        />
      )}
    </div>
  );
}
