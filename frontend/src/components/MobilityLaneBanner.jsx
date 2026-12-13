import React from 'react';
import { Car, Bike, ParkingSquare } from 'lucide-react';

function AnimatedCarSvg() {
  return (
    <svg
      width="86"
      height="38"
      viewBox="0 0 86 38"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Moving car"
    >
      {/* Car shadow */}
      <ellipse cx="43" cy="34" rx="34" ry="3" fill="#0f172a" fillOpacity="0.22" />
      {/* Car body */}
      <path
        d="M10 25C10 20.5 13 17 17 17H23L30 9.5C32 7.5 34.8 6.5 38 6.5H54C57.5 6.5 60.5 8 62.8 10.6L68 17H73C77.5 17 80 19.8 80 24.5V27C80 28.1 79.1 29 78 29H12C10.9 29 10 28.1 10 27V25Z"
        fill="#2563EB"
      />
      {/* Windows */}
      <path
        d="M27.5 16.5L32.8 10.2C34 8.9 35.6 8.3 37.5 8.3H44V16.5H27.5Z"
        fill="#DBEAFE"
      />
      <path
        d="M46.5 8.3H53.2C55.4 8.3 57.3 9.2 58.8 10.8L63.8 16.5H46.5V8.3Z"
        fill="#DBEAFE"
      />
      {/* Headlight & Taillight */}
      <rect x="76.5" y="19.5" width="3.5" height="3.2" rx="1.2" fill="#FDE047" />
      <rect x="10" y="20" width="3" height="3" rx="1" fill="#F43F5E" />

      {/* Rear Tyre (spinning) */}
      <g className="tyre-spin">
        <circle cx="24" cy="28.5" r="7.2" fill="#0F172A" />
        <circle cx="24" cy="28.5" r="4.1" fill="#E2E8F0" />
        <line x1="24" y1="24.4" x2="24" y2="32.6" stroke="#475569" strokeWidth="1.3" />
        <line x1="19.9" y1="28.5" x2="28.1" y2="28.5" stroke="#475569" strokeWidth="1.3" />
        <circle cx="24" cy="28.5" r="1.4" fill="#0F172A" />
      </g>

      {/* Front Tyre (spinning) */}
      <g className="tyre-spin">
        <circle cx="64" cy="28.5" r="7.2" fill="#0F172A" />
        <circle cx="64" cy="28.5" r="4.1" fill="#E2E8F0" />
        <line x1="64" y1="24.4" x2="64" y2="32.6" stroke="#475569" strokeWidth="1.3" />
        <line x1="59.9" y1="28.5" x2="68.1" y2="28.5" stroke="#475569" strokeWidth="1.3" />
        <circle cx="64" cy="28.5" r="1.4" fill="#0F172A" />
      </g>
    </svg>
  );
}

function AnimatedBikeSvg() {
  return (
    <svg
      width="62"
      height="36"
      viewBox="0 0 62 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Moving two-wheeler bike"
    >
      {/* Shadow */}
      <ellipse cx="31" cy="33" rx="22" ry="2.4" fill="#0f172a" fillOpacity="0.2" />

      {/* Rear Tyre (spinning) */}
      <g className="tyre-spin-fast">
        <circle cx="14" cy="25.5" r="6.8" fill="#0F172A" />
        <circle cx="14" cy="25.5" r="4.3" fill="#F8FAFC" />
        <line x1="14" y1="21.2" x2="14" y2="29.8" stroke="#64748B" strokeWidth="1.2" />
        <line x1="9.7" y1="25.5" x2="18.3" y2="25.5" stroke="#64748B" strokeWidth="1.2" />
        <line x1="11" y1="22.5" x2="17" y2="28.5" stroke="#64748B" strokeWidth="1" />
        <circle cx="14" cy="25.5" r="1.3" fill="#0F172A" />
      </g>

      {/* Front Tyre (spinning) */}
      <g className="tyre-spin-fast">
        <circle cx="48" cy="25.5" r="6.8" fill="#0F172A" />
        <circle cx="48" cy="25.5" r="4.3" fill="#F8FAFC" />
        <line x1="48" y1="21.2" x2="48" y2="29.8" stroke="#64748B" strokeWidth="1.2" />
        <line x1="43.7" y1="25.5" x2="52.3" y2="25.5" stroke="#64748B" strokeWidth="1.2" />
        <line x1="45" y1="22.5" x2="51" y2="28.5" stroke="#64748B" strokeWidth="1" />
        <circle cx="48" cy="25.5" r="1.3" fill="#0F172A" />
      </g>

      {/* Bike Frame & Tank */}
      <path
        d="M14 25.5L23 16.5H33L42 12L48 25.5M23 16.5L28 24.5H36L39.5 16.5"
        stroke="#059669"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Seat & Handlebar */}
      <path d="M18 15.5H27" stroke="#0F172A" strokeWidth="3" strokeLinecap="round" />
      <path d="M39 10L44 10" stroke="#0F172A" strokeWidth="2.4" strokeLinecap="round" />
      {/* Headlight */}
      <circle cx="44.5" cy="14" r="2" fill="#FDE047" />
    </svg>
  );
}

export default function MobilityLaneBanner({ vehicleType, onSelectVehicle }) {
  return (
    <div className="mb-4 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      {/* Header row with quick vehicle mode selector */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
            <ParkingSquare className="h-4 w-4" />
          </span>
          <span className="font-semibold text-slate-900">
            Nagpur Smart Side-Lane Mobility
          </span>
          <span className="hidden text-slate-500 sm:inline">
            • Shift from congested arterial roads into verified nearby side lanes
          </span>
        </div>

        <div className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => onSelectVehicle('ALL')}
            className={`rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'ALL'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All
          </button>
          <button
            type="button"
            onClick={() => onSelectVehicle('CAR')}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'CAR'
                ? 'bg-white text-blue-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Car className="h-3.5 w-3.5" />
            Car
          </button>
          <button
            type="button"
            onClick={() => onSelectVehicle('TWO_WHEELER')}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'TWO_WHEELER'
                ? 'bg-white text-emerald-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Bike className="h-3.5 w-3.5" />
            Two-Wheeler
          </button>
        </div>
      </div>

      {/* Animated Road Lane Track */}
      <div className="relative h-14 w-full overflow-hidden bg-slate-800">
        {/* Moving center road dashes */}
        <div className="road-lane-dashes absolute left-0 right-0 top-1/2 h-[2px] -translate-y-1/2 opacity-60" />

        {/* Side-lane destination bay badge */}
        <div className="absolute right-3 top-1/2 z-10 flex -translate-y-1/2 items-center gap-1.5 rounded-lg border border-emerald-400/50 bg-emerald-600/90 px-2.5 py-1 text-[11px] font-bold text-white shadow">
          <span>P</span>
          <span className="hidden sm:inline">Side-Lane Bay</span>
        </div>

        {/* Moving Car with Spinning Tyres */}
        {vehicleType !== 'TWO_WHEELER' && (
          <div className="moving-car absolute bottom-1.5 left-0">
            <AnimatedCarSvg />
          </div>
        )}

        {/* Moving Bike with Spinning Tyres */}
        {vehicleType !== 'CAR' && (
          <div className="moving-bike absolute bottom-2 left-0">
            <AnimatedBikeSvg />
          </div>
        )}
      </div>
    </div>
  );
}
