import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck,
  PlusCircle,
  CheckCircle2,
  XCircle,
  Camera,
  RefreshCw,
  BarChart3,
  MapPin,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { adminApi } from '../services/api';
import { formatRelativeTime } from '../utils/format';

export default function AdminDashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const [tab, setTab] = useState('analytics');
  const [dashboard, setDashboard] = useState(null);
  const [locations, setLocations] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState('');

  // New Parking form state
  const [newForm, setNewForm] = useState({
    name: '',
    address: '',
    street_name: '',
    area_name: 'Sitabuldi',
    latitude: '21.1450',
    longitude: '79.0830',
    capacity: '15',
    legal_status: 'PERMITTED',
    verification_method: 'Field sign & municipal marking check',
    initial_available_spaces: '10',
    is_side_lane: true,
    is_demo: false,
  });

  const loadAdminData = useCallback(async () => {
    if (!user || user.role !== 'ADMIN') return;
    setLoading(true);
    try {
      const [dashRes, locRes, repRes] = await Promise.all([
        adminApi.dashboard(),
        adminApi.listParking(),
        adminApi.listReports(),
      ]);
      setDashboard(dashRes);
      setLocations(locRes);
      setReports(repRes);
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to load admin dashboard.');
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  if (authLoading) {
    return <div className="mx-auto max-w-6xl p-6 text-sm text-slate-600">Checking credentials...</div>;
  }

  if (!user || user.role !== 'ADMIN') {
    return (
      <div className="mx-auto max-w-lg px-4 py-14 text-center">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <ShieldCheck className="mx-auto h-10 w-10 text-blue-600" />
          <h1 className="mt-3 text-lg font-bold text-slate-900">Administrator Access Required</h1>
          <p className="mt-1 text-sm text-slate-600">
            Parking legal verification, occupancy overrides, and utilization analytics are protected
            by role-based access control.
          </p>
          <Link
            to="/login"
            className="mt-5 inline-flex items-center justify-center rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Sign in with Admin Account
          </Link>
        </div>
      </div>
    );
  }

  const handleCreateLocation = async (e) => {
    e.preventDefault();
    setFeedback('');
    try {
      await adminApi.createParking({
        name: newForm.name,
        address: newForm.address,
        street_name: newForm.street_name || newForm.address,
        area_name: newForm.area_name,
        latitude: parseFloat(newForm.latitude),
        longitude: parseFloat(newForm.longitude),
        capacity: parseInt(newForm.capacity, 10),
        vehicle_types: ['CAR', 'TWO_WHEELER'],
        legal_status: newForm.legal_status,
        source: 'ADMIN',
        verification_method: newForm.verification_method,
        is_side_lane: newForm.is_side_lane,
        is_demo: newForm.is_demo,
        initial_available_spaces: parseInt(newForm.initial_available_spaces, 10),
      });
      setFeedback('New parking location added.');
      setNewForm({ ...newForm, name: '', address: '', street_name: '' });
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Could not create parking location.');
    }
  };

  const handleVerifyStatus = async (id, legalStatus) => {
    try {
      await adminApi.updateParking(id, { legal_status: legalStatus });
      setFeedback(`Updated legal status to ${legalStatus}.`);
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to update legal status.');
    }
  };

  const handleUpdateOccupancy = async (loc) => {
    const input = window.prompt(
      `Enter available spaces for "${loc.name}" (0 to ${loc.capacity}):`,
      String(loc.status?.available_spaces ?? 0)
    );
    if (input === null) return;
    const val = parseInt(input, 10);
    if (Number.isNaN(val) || val < 0 || val > loc.capacity) {
      setFeedback(`Value must be between 0 and ${loc.capacity}.`);
      return;
    }
    try {
      await adminApi.updateParking(loc.id, { available_spaces_override: val });
      setFeedback(`Updated available spaces for ${loc.name} to ${val}.`);
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Occupancy update failed.');
    }
  };

  const handleModerate = async (reportId, statusVal) => {
    try {
      await adminApi.moderateReport(reportId, { moderation_status: statusVal });
      setFeedback(`Report marked ${statusVal} and status recomputed.`);
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Moderation failed.');
    }
  };

  const handleCvUpload = async (parkingId, file) => {
    if (!file) return;
    setFeedback('Running YOLO + OpenCV slot occupancy detection...');
    try {
      const res = await adminApi.cvDetect(parkingId, file);
      setFeedback(
        `CV complete: ${res.cv_summary.occupied_slots}/${res.cv_summary.total_mapped_slots} mapped slots occupied.`
      );
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'CV detection failed.');
    }
  };

  const handleImportOsm = async () => {
    setFeedback('Querying Nagpur Overpass API...');
    try {
      const res = await adminApi.importOsm();
      setFeedback(
        `OSM Import complete: ${res.imported} imported as UNVERIFIED, ${res.skipped_existing} existing skipped.`
      );
      loadAdminData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'OSM Overpass import unavailable.');
    }
  };

  const summary = dashboard?.summary;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Nagpur Parking Admin & Analytics</h1>
          <p className="text-xs text-slate-500">
            Manage verified side-lane bays, moderate availability reports, and track utilization.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleImportOsm}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <MapPin className="h-4 w-4 text-blue-600" /> Import Nagpur OSM
          </button>
          <button
            onClick={loadAdminData}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {feedback && (
        <div className="mt-4 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-medium text-blue-900">
          {feedback}
        </div>
      )}

      {/* Tabs */}
      <div className="mt-5 flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: 'analytics', label: 'Utilization Analytics', icon: BarChart3 },
          { id: 'locations', label: `Parking Locations (${locations.length})`, icon: MapPin },
          { id: 'reports', label: `Availability Reports (${reports.length})`, icon: CheckCircle2 },
          { id: 'add', label: 'Register New Parking', icon: PlusCircle },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              tab === t.id
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            <t.icon className="h-4 w-4" />
            {t.label}
          </button>
        ))}
      </div>

      {/* ANALYTICS TAB */}
      {tab === 'analytics' && summary && (
        <div className="mt-5 space-y-6">
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            <strong>Data Integrity Notice:</strong> {dashboard.data_integrity_notice}
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {[
              { label: 'Registered Locations', value: summary.total_registered_locations },
              { label: 'Verified Legal', value: summary.verified_parking_locations },
              { label: 'Total Capacity', value: `${summary.total_registered_capacity} bays` },
              { label: 'Estimated Vacant', value: summary.estimated_vacant_spaces },
              { label: 'Utilization', value: `${summary.parking_utilization_pct}%` },
              { label: 'Side-Lane Utilization', value: `${summary.side_lane_utilization_pct}%` },
              { label: 'Availability Reports', value: summary.total_availability_reports },
              { label: 'Search Success Rate', value: `${summary.search_success_rate_pct}%` },
              { label: 'Avg API Discovery', value: `${summary.average_discovery_time_ms} ms` },
              {
                label: 'Real vs Demo',
                value: `${summary.real_verified_locations} real / ${summary.demo_locations} demo`,
              },
            ].map((kpi) => (
              <div key={kpi.label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs text-slate-500">{kpi.label}</p>
                <p className="mt-1 text-lg font-bold text-slate-900">{kpi.value}</p>
              </div>
            ))}
          </div>

          {/* Area Breakdown */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Nagpur Area Breakdown</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Area</th>
                    <th className="py-2 pr-4">Locations</th>
                    <th className="py-2 pr-4">Verified</th>
                    <th className="py-2 pr-4">Capacity</th>
                    <th className="py-2 pr-4">Available</th>
                    <th className="py-2">Occupied</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {dashboard.area_breakdown.map((row) => (
                    <tr key={row.area}>
                      <td className="py-2.5 pr-4 font-semibold text-slate-900">{row.area}</td>
                      <td className="py-2.5 pr-4">{row.locations}</td>
                      <td className="py-2.5 pr-4">{row.verified}</td>
                      <td className="py-2.5 pr-4">{row.capacity}</td>
                      <td className="py-2.5 pr-4 font-semibold text-emerald-700">{row.available}</td>
                      <td className="py-2.5">{row.occupied}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Controlled Simulation Comparison */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">
              Controlled Demo Comparison: Traditional Cruising vs. ParkSmart AI
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {dashboard.controlled_comparison.disclaimer}
            </p>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Corridor Scenario</th>
                    <th className="py-2 pr-4">Traditional Search</th>
                    <th className="py-2 pr-4">ParkSmart AI</th>
                    <th className="py-2">Selected Side-Lane</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {dashboard.controlled_comparison.scenarios.map((s) => (
                    <tr key={s.scenario_name}>
                      <td className="py-2.5 pr-4 font-semibold text-slate-900">
                        {s.scenario_name}{' '}
                        <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                          SIMULATED
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 text-rose-700">
                        {s.traditional_cruising_distance_m} m ({s.traditional_estimated_time_min} min)
                      </td>
                      <td className="py-2.5 pr-4 font-semibold text-emerald-700">
                        {s.parksmart_distance_m} m ({s.parksmart_estimated_time_min} min)
                      </td>
                      <td className="py-2.5 text-slate-700">{s.recommended_parking_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* LOCATIONS TAB */}
      {tab === 'locations' && (
        <div className="mt-5 space-y-3">
          {locations.map((loc) => (
            <div
              key={loc.id}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm lg:flex-row lg:items-center"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-slate-900">{loc.name}</span>
                  {loc.is_demo && (
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                      DEMO
                    </span>
                  )}
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {loc.legal_status}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  {loc.area_name || 'Nagpur'} • Capacity: {loc.capacity} • Available:{' '}
                  {loc.status?.available_spaces ?? 0} • Confidence:{' '}
                  {Math.round(loc.status?.confidence ?? 0)}%
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => handleVerifyStatus(loc.id, 'PERMITTED')}
                  className="rounded-lg bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                >
                  Verify Legal
                </button>
                <button
                  onClick={() => handleVerifyStatus(loc.id, 'UNVERIFIED')}
                  className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-200"
                >
                  Mark Unverified
                </button>
                <button
                  onClick={() => handleVerifyStatus(loc.id, 'PROHIBITED')}
                  className="rounded-lg bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                >
                  Prohibit
                </button>
                <button
                  onClick={() => handleUpdateOccupancy(loc)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Update Occupancy
                </button>
                {loc.polygon_zones?.length > 0 && (
                  <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100">
                    <Camera className="h-3.5 w-3.5" />
                    YOLO CV Check
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) => handleCvUpload(loc.id, e.target.files?.[0])}
                    />
                  </label>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* REPORTS TAB */}
      {tab === 'reports' && (
        <div className="mt-5 space-y-3">
          {reports.map((rep) => (
            <div
              key={rep.id}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
            >
              <div className="text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-900">
                    {rep.available_spaces} spaces available
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold">
                    {rep.source}
                  </span>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-800">
                    {rep.moderation_status}
                  </span>
                </div>
                {rep.notes && <p className="mt-1 text-slate-600">{rep.notes}</p>}
                <p className="mt-0.5 text-slate-400">
                  Parking ID: {rep.parking_id} • Observed {formatRelativeTime(rep.observed_at)}
                </p>
              </div>

              <div className="flex gap-2">
                <button
                  onClick={() => handleModerate(rep.id, 'ACCEPTED')}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                </button>
                <button
                  onClick={() => handleModerate(rep.id, 'REJECTED')}
                  className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                >
                  <XCircle className="h-3.5 w-3.5" /> Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* REGISTER NEW PARKING TAB */}
      {tab === 'add' && (
        <form
          onSubmit={handleCreateLocation}
          className="mt-5 max-w-2xl space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-base font-bold text-slate-900">Register Nagpur Parking Location</h2>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Name</label>
              <input
                required
                value={newForm.name}
                onChange={(e) => setNewForm({ ...newForm, name: e.target.value })}
                placeholder="e.g. Abhyankar Road Side Bay"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Nagpur Area</label>
              <select
                value={newForm.area_name}
                onChange={(e) => setNewForm({ ...newForm, area_name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="Sitabuldi">Sitabuldi</option>
                <option value="Dharampeth">Dharampeth</option>
                <option value="Sadar">Sadar</option>
                <option value="Civil Lines">Civil Lines</option>
                <option value="Nagpur">Other Nagpur</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Full Address</label>
            <input
              required
              value={newForm.address}
              onChange={(e) => setNewForm({ ...newForm, address: e.target.value })}
              placeholder="Street / lane, area, Nagpur, Maharashtra"
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className="block text-xs font-medium text-slate-700">Latitude</label>
              <input
                type="number"
                step="0.0001"
                required
                value={newForm.latitude}
                onChange={(e) => setNewForm({ ...newForm, latitude: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Longitude</label>
              <input
                type="number"
                step="0.0001"
                required
                value={newForm.longitude}
                onChange={(e) => setNewForm({ ...newForm, longitude: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Capacity</label>
              <input
                type="number"
                min={0}
                required
                value={newForm.capacity}
                onChange={(e) => setNewForm({ ...newForm, capacity: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Initial Free</label>
              <input
                type="number"
                min={0}
                required
                value={newForm.initial_available_spaces}
                onChange={(e) => setNewForm({ ...newForm, initial_available_spaces: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Legal Status</label>
              <select
                value={newForm.legal_status}
                onChange={(e) => setNewForm({ ...newForm, legal_status: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="PERMITTED">PERMITTED (Verified legal)</option>
                <option value="UNVERIFIED">UNVERIFIED</option>
                <option value="PROHIBITED">PROHIBITED</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Verification Source</label>
              <input
                value={newForm.verification_method}
                onChange={(e) => setNewForm({ ...newForm, verification_method: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex items-center gap-6 text-xs font-medium text-slate-700">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={newForm.is_side_lane}
                onChange={(e) => setNewForm({ ...newForm, is_side_lane: e.target.checked })}
              />
              Side-lane parking bay
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={newForm.is_demo}
                onChange={(e) => setNewForm({ ...newForm, is_demo: e.target.checked })}
              />
              Mark as DEMO / simulated record
            </label>
          </div>

          <button
            type="submit"
            className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Save Parking Location
          </button>
        </form>
      )}
    </div>
  );
}
