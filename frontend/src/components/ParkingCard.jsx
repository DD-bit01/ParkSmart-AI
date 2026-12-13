import React from 'react';
import { Link } from 'react-router-dom';
import {
  Car,
  Bike,
  Clock,
  Navigation,
  MessageSquarePlus,
  ExternalLink,
} from 'lucide-react';
import { formatDistance, formatRelativeTime, getParkingVisualState } from '../utils/format';

function ConfidenceDial({ value }) {
  const pct = Math.max(0, Math.min(100, Math.round(value || 0)));
  const r = 16;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;
  const stroke = pct >= 70 ? '#059669' : pct >= 40 ? '#d97706' : '#e11d48';

  return (
    <div className="relative flex h-11 w-11 shrink-0 items-center justify-center" title={`Availability confidence: ${pct}%`}>
      <svg className="h-11 w-11 -rotate-90" viewBox="0 0 40 40">
        <circle cx="20" cy="20" r={r} fill="none" stroke="#e2e8f0" strokeWidth="4" />
        <circle
          cx="20"
          cy="20"
          r={r}
          fill="none"
          stroke={stroke}
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
        />
      </svg>
      <span
        className="absolute text-[10px] font-bold text-slate-900"
        style={{ fontFamily: "'JetBrains Mono', monospace" }}
      >
        {pct}%
      </span>
    </div>
  );
}

function RoadSignBadge({ legalStatus }) {
  if (legalStatus === 'PERMITTED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-blue-700/20 bg-blue-600 px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-white">
        P • Verified parking
      </span>
    );
  }
  if (legalStatus === 'PROHIBITED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-rose-600 bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-white">
        NO PARKING
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-amber-400 bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
      ! Unverified location
    </span>
  );
}

export default function ParkingCard({
  parking,
  isSelected = false,
  recommendationMeta = null,
  onSelect,
  onNavigate,
  onReport,
}) {
  const visual = getParkingVisualState(parking);
  const avail = parking.status?.available_spaces ?? 0;
  const cap = parking.capacity || 0;
  const conf = parking.status?.confidence ?? 0;
  const isProhibited = parking.legal_status === 'PROHIBITED';

  // Render up to 12 mini bay-slot blocks to visually communicate free vs occupied bays
  const totalBlocks = Math.min(12, Math.max(cap > 0 ? 4 : 0, cap));
  const openBlocks = cap > 0 ? Math.round((avail / cap) * totalBlocks) : 0;

  return (
    <div
      onClick={() => onSelect && onSelect(parking)}
      className={`cursor-pointer rounded-2xl border bg-white p-4 shadow-sm transition hover:border-slate-300 hover:shadow-md ${
        isSelected ? 'border-blue-600 ring-2 ring-blue-100' : 'border-slate-200'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <RoadSignBadge legalStatus={parking.legal_status} />
            {parking.is_demo && (
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                DEMO
              </span>
            )}
            {recommendationMeta && (
              <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">
                Match {Math.round(recommendationMeta.score)}
              </span>
            )}
          </div>

          <h3 className="mt-1.5 truncate text-sm font-bold text-slate-900">{parking.name}</h3>
          <p className="truncate text-xs text-slate-500">
            {parking.street_name || parking.address}
            {parking.area_name ? ` • ${parking.area_name}` : ''}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!isProhibited && <ConfidenceDial value={conf} />}
          {parking.distance_meters != null && (
            <span
              className="shrink-0 rounded-lg bg-slate-900 px-2 py-1 text-xs font-semibold text-white"
              style={{ fontFamily: "'JetBrains Mono', monospace" }}
            >
              {formatDistance(parking.distance_meters)}
            </span>
          )}
        </div>
      </div>

      {/* Status pill + Vehicle Compatibility */}
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${visual.badgeBg}`}
        >
          <span className={`h-2 w-2 rounded-full ${visual.dotClass}`} />
          {visual.driverStatusText}
        </span>

        {!isProhibited && (
          <div className="flex items-center gap-1.5 text-xs text-slate-600">
            {parking.vehicle_types?.includes('CAR') && (
              <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-1.5 py-0.5">
                <Car className="h-3.5 w-3.5 text-blue-600" /> Car
              </span>
            )}
            {parking.vehicle_types?.includes('TWO_WHEELER') && (
              <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-1.5 py-0.5">
                <Bike className="h-3.5 w-3.5 text-emerald-600" /> 2W
              </span>
            )}
          </div>
        )}
      </div>

      {/* Physical Bay Occupancy Strip */}
      {!isProhibited && cap > 0 ? (
        <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-slate-600">Side-lane / lot bays</span>
            <span
              className="font-bold text-slate-900"
              style={{ fontFamily: "'JetBrains Mono', monospace" }}
            >
              {avail} free / {cap} total
            </span>
          </div>
          <div className="mt-1.5 flex gap-1">
            {Array.from({ length: totalBlocks }).map((_, idx) => (
              <span
                key={idx}
                className={`h-2 flex-1 rounded-sm ${
                  idx < openBlocks ? 'bg-emerald-500' : 'bg-slate-300'
                }`}
              />
            ))}
          </div>
        </div>
      ) : (
        !isProhibited && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            Real {parking.source} location • Capacity unmapped in OpenStreetMap
          </div>
        )
      )}

      {recommendationMeta?.warnings?.length > 0 && (
        <p className="mt-2 rounded-lg bg-amber-50 px-2.5 py-1.5 text-xs text-amber-800">
          {recommendationMeta.warnings[0]}
        </p>
      )}

      {/* Footer Timestamp + Actions */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5">
        <span className="inline-flex items-center gap-1 text-xs text-slate-500">
          <Clock className="h-3.5 w-3.5" />
          Updated {formatRelativeTime(parking.status?.updated_at)}
        </span>

        <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
          {!isProhibited && (
            <>
              <button
                onClick={() => onNavigate && onNavigate(parking)}
                className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
              >
                <Navigation className="h-3.5 w-3.5" />
                Navigate
              </button>
              {cap > 0 && (
                <button
                  onClick={() => onReport && onReport(parking)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" />
                  Report availability
                </button>
              )}
            </>
          )}
          <Link
            to={`/parking/${parking.id}`}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
            title="View full parking history"
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
