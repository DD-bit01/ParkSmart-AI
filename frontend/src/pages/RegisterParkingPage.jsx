import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { MapContainer, Marker, TileLayer, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import { MapPinPlus, CheckCircle2, AlertTriangle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { parkingApi } from '../services/api';
import { NAGPUR_CENTER } from '../utils/format';

const pinIcon = new L.Icon({
  iconUrl:
    'data:image/svg+xml;base64,' +
    btoa(
      `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="#2563eb" stroke="#ffffff" stroke-width="2"><path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/></svg>`
    ),
  iconSize: [32, 32],
  iconAnchor: [16, 32],
});

function LocationPicker({ position, onPick }) {
  useMapEvents({
    click(e) {
      onPick({ lat: e.latlng.lat, lon: e.latlng.lng });
    },
  });
  return <Marker position={[position.lat, position.lon]} icon={pinIcon} />;
}

export default function RegisterParkingPage() {
  const { user, loading: authLoading } = useAuth();
  const [coords, setCoords] = useState({ lat: 21.1446, lon: 79.0830 });
  const [form, setForm] = useState({
    name: '',
    address: '',
    street_name: '',
    area_name: 'Sitabuldi',
    capacity: '10',
    initial_available_spaces: '6',
    is_side_lane: true,
    allow_car: true,
    allow_bike: true,
    notes: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [createdSpot, setCreatedSpot] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  if (authLoading) {
    return <div className="mx-auto max-w-4xl p-6 text-sm text-slate-600">Loading...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-14 text-center">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <MapPinPlus className="mx-auto h-10 w-10 text-blue-600" />
          <h1 className="mt-3 text-lg font-bold text-slate-900">Sign in to Register a Parking Space</h1>
          <p className="mt-1 text-sm text-slate-600">
            Community members, shopkeepers, and property owners in Nagpur can submit side-lane or private parking spaces for verification.
          </p>
          <Link
            to="/login"
            className="mt-5 inline-flex items-center justify-center rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Sign in / Create Driver Account
          </Link>
        </div>
      </div>
    );
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setCreatedSpot(null);
    const vehicleTypes = [];
    if (form.allow_car) vehicleTypes.push('CAR');
    if (form.allow_bike) vehicleTypes.push('TWO_WHEELER');
    if (vehicleTypes.length === 0) {
      setErrorMsg('Select at least one compatible vehicle type.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await parkingApi.submitParkingSpot({
        name: form.name,
        address: form.address,
        street_name: form.street_name || form.address,
        area_name: form.area_name,
        is_side_lane: form.is_side_lane,
        latitude: Number(coords.lat.toFixed(6)),
        longitude: Number(coords.lon.toFixed(6)),
        capacity: parseInt(form.capacity, 10),
        initial_available_spaces: parseInt(form.initial_available_spaces, 10),
        vehicle_types: vehicleTypes,
        notes: form.notes.trim() || undefined,
      });
      setCreatedSpot(res);
      setForm({ ...form, name: '', address: '', street_name: '', notes: '' });
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to register parking space.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1
            className="text-xl font-bold text-slate-900"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            Register Your Parking Space in Nagpur
          </h1>
          <p className="text-xs text-slate-600">
            Click anywhere on the Nagpur map to pin your side-lane bay, shop frontage, or private parking lot.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900">
          <AlertTriangle className="h-3.5 w-3.5" />
          New submissions start as UNVERIFIED until admin review
        </span>
      </div>

      {createdSpot && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
          <div className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            <span>
              Registered <strong>{createdSpot.name}</strong> ({createdSpot.legal_status}). It is now visible on the Nagpur map!
            </span>
          </div>
          <Link to={`/parking/${createdSpot.id}`} className="font-semibold text-blue-700 underline">
            View Spot Details
          </Link>
        </div>
      )}

      {errorMsg && (
        <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-semibold text-slate-700">
              Click on Map to Pin Location ({coords.lat.toFixed(5)}, {coords.lon.toFixed(5)})
            </div>
            <div className="h-[380px] w-full">
              <MapContainer center={[NAGPUR_CENTER.lat, NAGPUR_CENTER.lon]} zoom={14} className="h-full w-full">
                <TileLayer
                  attribution='&copy; OpenStreetMap contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                <LocationPicker position={coords} onPick={setCoords} />
              </MapContainer>
            </div>
          </div>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-6"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Parking Space Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Tekdi Lane Shopper Bay"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Nagpur Area</label>
              <select
                value={form.area_name}
                onChange={(e) => setForm({ ...form, area_name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="Sitabuldi">Sitabuldi</option>
                <option value="Dharampeth">Dharampeth</option>
                <option value="Sadar">Sadar</option>
                <option value="Dhantoli">Dhantoli</option>
                <option value="Civil Lines">Civil Lines</option>
                <option value="Nagpur">Other Nagpur</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Street / Lane Address</label>
            <input
              required
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
              placeholder="Lane name, landmark, Nagpur, Maharashtra"
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Total Capacity (Spaces)</label>
              <input
                type="number"
                min={1}
                max={500}
                required
                value={form.capacity}
                onChange={(e) => setForm({ ...form, capacity: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Available Right Now</label>
              <input
                type="number"
                min={0}
                max={500}
                required
                value={form.initial_available_spaces}
                onChange={(e) => setForm({ ...form, initial_available_spaces: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-4 text-xs font-medium text-slate-700">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.allow_car}
                onChange={(e) => setForm({ ...form, allow_car: e.target.checked })}
              />
              Suitable for Cars
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.allow_bike}
                onChange={(e) => setForm({ ...form, allow_bike: e.target.checked })}
              />
              Suitable for Two-Wheelers
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_side_lane}
                onChange={(e) => setForm({ ...form, is_side_lane: e.target.checked })}
              />
              Off main road / Side lane
            </label>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Signage / Ownership Note (helps verification)
            </label>
            <input
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              placeholder="e.g. Private compound bay / white-line side parking sign"
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {submitting ? 'Submitting...' : 'Register Parking Space'}
          </button>
        </form>
      </div>
    </div>
  );
}
