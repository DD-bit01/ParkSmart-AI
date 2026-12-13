import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, MessageSquarePlus, Navigation, ShieldCheck, AlertTriangle } from 'lucide-react';
import NagpurMap from '../components/NagpurMap';
import ReportModal from '../components/ReportModal';
import { parkingApi } from '../services/api';
import { formatDistance, formatDuration, formatRelativeTime, getParkingVisualState } from '../utils/format';

export default function ParkingDetailsPage() {
  const { parkingId } = useParams();
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reportOpen, setReportOpen] = useState(false);
  const [routeData, setRouteData] = useState(null);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const res = await parkingApi.details(parkingId);
      setDetail(res);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not load parking details.');
    } finally {
      setLoading(false);
    }
  }, [parkingId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleRouteFromSitabuldi = async () => {
    if (!detail?.parking) return;
    try {
      const r = await parkingApi.route({
        origin_lat: 21.1449,
        origin_lon: 79.0846,
        parking_id: detail.parking.id,
      });
      setRouteData(r);
    } catch {
      // handled gracefully
    }
  };

  if (loading) {
    return <div className="mx-auto max-w-5xl px-4 py-10 text-sm text-slate-600">Loading parking details...</div>;
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10">
        <Link to="/" className="inline-flex items-center gap-1 text-sm font-medium text-blue-600">
          <ArrowLeft className="h-4 w-4" /> Back to Nagpur map
        </Link>
        <p className="mt-4 rounded-xl bg-rose-50 p-4 text-sm text-rose-700">{error || 'Not found'}</p>
      </div>
    );
  }

  const { parking, recent_reports, recent_events } = detail;
  const visual = getParkingVisualState(parking);

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to Discovery Map
      </Link>

      <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-7">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-xl font-bold text-slate-900">{parking.name}</h1>
                  {parking.is_demo && (
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
                      DEMO / SIMULATED
                    </span>
                  )}
                </div>
                <p className="mt-1 text-sm text-slate-600">{parking.address}</p>
              </div>
              <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${visual.badgeBg}`}>
                <span className={`h-2 w-2 rounded-full ${visual.dotClass}`} />
                {visual.driverStatusText}
              </span>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Available</p>
                <p className="text-lg font-bold text-slate-900">
                  {parking.status?.available_spaces ?? 0} / {parking.capacity}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Confidence</p>
                <p className="text-lg font-bold text-slate-900">
                  {Math.round(parking.status?.confidence ?? 0)}%
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Legal Status</p>
                <p className="mt-0.5 flex items-center gap-1 text-sm font-semibold text-slate-900">
                  {parking.legal_status === 'PERMITTED' ? (
                    <ShieldCheck className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  )}
                  {parking.legal_status}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Source</p>
                <p className="text-sm font-semibold text-slate-900">{parking.source}</p>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Clock className="h-4 w-4" />
                Last updated: {formatRelativeTime(parking.status?.updated_at)}
              </span>

              {parking.legal_status !== 'PROHIBITED' && (
                <div className="flex gap-2">
                  <button
                    onClick={handleRouteFromSitabuldi}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Navigation className="h-4 w-4" /> Route preview
                  </button>
                  <button
                    onClick={() => setReportOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <MessageSquarePlus className="h-4 w-4" /> Report availability
                  </button>
                </div>
              )}
            </div>

            {routeData && (
              <div className="mt-3 rounded-xl bg-blue-50 p-3 text-xs text-blue-900">
                Route from Sitabuldi ({routeData.provider}): {formatDistance(routeData.distance_meters)} •{' '}
                {formatDuration(routeData.duration_seconds)}
              </div>
            )}
          </div>

          <NagpurMap
            origin={{ lat: parking.latitude, lon: parking.longitude }}
            radiusMeters={200}
            parkings={[parking]}
            selectedParking={parking}
            routeData={routeData}
            heightClass="h-[340px]"
          />
        </div>

        <div className="space-y-4 lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Recent Availability Reports</h2>
            {recent_reports.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">No availability reports yet.</p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {recent_reports.map((r) => (
                  <div key={r.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>{r.available_spaces} spaces available</span>
                      <span className="rounded bg-white px-2 py-0.5 text-[10px] text-slate-600">
                        {r.source} • {r.moderation_status}
                      </span>
                    </div>
                    {r.notes && <p className="mt-1 text-slate-600">{r.notes}</p>}
                    <p className="mt-1 text-[11px] text-slate-400">
                      Observed {formatRelativeTime(r.observed_at)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Status Audit Events</h2>
            {recent_events.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">No events recorded yet.</p>
            ) : (
              <div className="mt-3 space-y-2">
                {recent_events.map((ev) => (
                  <div key={ev.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs">
                    <div>
                      <span className="font-medium text-slate-800">{ev.event_type}</span>
                      <span className="ml-2 text-slate-500">
                        {ev.old_available ?? '—'} → {ev.new_available ?? '—'}
                      </span>
                    </div>
                    <span className="text-[11px] text-slate-400">
                      {formatRelativeTime(ev.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {reportOpen && (
        <ReportModal
          parking={parking}
          onClose={() => setReportOpen(false)}
          onSuccess={() => loadDetail()}
        />
      )}
    </div>
  );
}
