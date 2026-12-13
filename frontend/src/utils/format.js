export const NAGPUR_CENTER = { lat: 21.1458, lon: 79.0882 };

export const NAGPUR_PRESETS = [
  { label: 'Sitabuldi', lat: 21.1449, lon: 79.0846, subtitle: 'Main Road & Tekdi Corridor' },
  { label: 'Dharampeth', lat: 21.1422, lon: 79.0645, subtitle: 'WHC Road & Shankar Nagar' },
  { label: 'Sadar', lat: 21.1609, lon: 79.0802, subtitle: 'Residency & Mount Road' },
];

export function formatDistance(meters) {
  if (meters == null || Number.isNaN(meters)) return '—';
  if (meters < 1000) return `${Math.round(meters)} m`;
  return `${(meters / 1000).toFixed(2)} km`;
}

export function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(seconds)) return '—';
  const mins = Math.max(1, Math.round(seconds / 60));
  return `${mins} min`;
}

export function formatRelativeTime(isoString) {
  if (!isoString) return 'Not yet reported';
  const date = new Date(isoString);
  const diffSec = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (diffSec < 60) return 'Just now';
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hr${hrs > 1 ? 's' : ''} ago`;
  const days = Math.floor(hrs / 24);
  return `${days} day${days > 1 ? 's' : ''} ago`;
}

export function getParkingVisualState(parking) {
  const legal = parking.legal_status;
  const label = parking.status?.status_label || 'UNKNOWN';

  if (legal === 'PROHIBITED') {
    return {
      markerColor: '#e11d48',
      badgeBg: 'bg-rose-50 text-rose-700 border-rose-200',
      dotClass: 'bg-rose-600',
      driverStatusText: 'No parking zone (Prohibited)',
      legalLabel: 'Prohibited area',
    };
  }

  if (legal === 'UNVERIFIED') {
    return {
      markerColor: '#64748b',
      badgeBg: 'bg-slate-100 text-slate-700 border-slate-300',
      dotClass: 'bg-slate-500',
      driverStatusText:
        label === 'FULL'
          ? 'Fully occupied (Unverified)'
          : label === 'STALE'
          ? 'Availability not recently verified'
          : 'Unverified location',
      legalLabel: 'Unverified location',
    };
  }

  if (label === 'FULL') {
    return {
      markerColor: '#e11d48',
      badgeBg: 'bg-rose-50 text-rose-700 border-rose-200',
      dotClass: 'bg-rose-600',
      driverStatusText: 'Fully occupied',
      legalLabel: 'Verified parking',
    };
  }

  if (label === 'STALE' || label === 'UNKNOWN') {
    return {
      markerColor: '#d97706',
      badgeBg: 'bg-amber-50 text-amber-800 border-amber-200',
      dotClass: 'bg-amber-500',
      driverStatusText: 'Availability not recently verified',
      legalLabel: 'Verified parking',
    };
  }

  return {
    markerColor: '#059669',
    badgeBg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dotClass: 'bg-emerald-600',
    driverStatusText: 'Available parking',
    legalLabel: 'Verified parking',
  };
}
