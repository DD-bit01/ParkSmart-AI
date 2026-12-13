import React from 'react';
import { Link } from 'react-router-dom';
import {
  Car,
  Bike,
  Clock,
  Navigation,
  MessageSquarePlus,
  ShieldCheck,
  AlertTriangle,
  ExternalLink,
} from 'lucide-react';
import { formatDistance, formatRelativeTime, getParkingVisualState } from '../utils/format';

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
  const conf = Math.round(parking.status?.confidence ?? 0);
  const isProhibited = parking.legal_status === 'PROHIBITED';

  return (
    <div
      onClick={() => onSelect && onSelect(parking)}
      className={`cursor-pointer rounded-2xl border bg-white p-4 shadow-sm transition hover:shadow-md ${
        isSelected ? 'border-blue-500 ring-2 ring-blue-100' : 'border-slate-200'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-1.5">
            <h3 className="text-sm font-semibold text-slate-900">{parking.name}</h3>
            {parking.is_demo && (
              <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600">
                DEMO
              </span>
            )}
            {recommendationMeta && (
              <span className="rounded-md bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold text-blue-700">
                AI Score {Math.round(recommendationMeta.score)}/100
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {parking.street_name || parking.address}
            {parking.area_name ? ` • ${parking.area_name}` : ''}
          </p>
        </div>

        {parking.distance_meters != null && (
          <span className="shrink-0 rounded-lg bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-700">
            {formatDistance(parking.distance_meters)}
          </span>
        )}
      </div>

      {/* Status + Legality Pills */}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${visual.badgeBg}`}
        >
          <span className={`h-2 w-2 rounded-full ${visual.dotClass}`} />
          {visual.driverStatusText}
        </span>

        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
            parking.legal_status === 'PERMITTED'
              ? 'bg-emerald-50 text-emerald-700'
              : parking.legal_status === 'PROHIBITED'
              ? 'bg-rose-50 text-rose-700'
              : 'bg-slate-100 text-slate-600'
          }`}
        >
          {parking.legal_status === 'PERMITTED' ? (
            <ShieldCheck className="h-3.5 w-3.5" />
          ) : (
            <AlertTriangle className="h-3.5 w-3.5" />
          )}
          {visual.legalLabel}
        </span>
      </div>

      {/* Availability & Confidence metrics */}
      {!isProhibited && (
        <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-2.5 text-center">
          <div>
            <p className="text-[11px] text-slate-500">Estimated free</p>
            <p className="text-sm font-bold text-slate-900">
              {avail} <span className="text-xs font-normal text-slate-500">/ {parking.capacity}</span>
            </p>
          </div>
          <div>
            <p className="text-[11px] text-slate-500">Confidence</p>
            <p className="text-sm font-bold text-slate-900">{conf}%</p>
          </div>
          <div>
            <p className="text-[11px] text-slate-500">Vehicles</p>
            <div className="mt-0.5 flex items-center justify-center gap-1 text-slate-700">
              {parking.vehicle_types?.includes('CAR') && <Car className="h-4 w-4" title="Cars" />}
              {parking.vehicle_types?.includes('TWO_WHEELER') && (
                <Bike className="h-4 w-4" title="Two-wheelers" />
              )}
            </div>
          </div>
        </div>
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
                className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
              >
                <Navigation className="h-3.5 w-3.5" />
                Navigate
              </button>
              <button
                onClick={() => onReport && onReport(parking)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <MessageSquarePlus className="h-3.5 w-3.5" />
                Report availability
              </button>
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
