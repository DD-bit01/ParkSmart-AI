import React, { useState } from 'react';
import { X, CheckCircle2 } from 'lucide-react';
import { parkingApi } from '../services/api';

export default function ReportModal({ parking, onClose, onSuccess }) {
  const capacity = parking?.capacity || 0;
  const initialAvail = parking?.status?.available_spaces ?? Math.floor(capacity / 2);

  const [availableSpaces, setAvailableSpaces] = useState(initialAvail);
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!parking) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const res = await parkingApi.submitReport({
        parking_id: parking.id,
        available_spaces: Number(availableSpaces),
        occupied_spaces: Math.max(0, capacity - Number(availableSpaces)),
        observed_at: new Date().toISOString(),
        notes: notes.trim() || undefined,
      });
      onSuccess && onSuccess(res);
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not submit availability report.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-5 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">Report availability</h3>
            <p className="text-xs text-slate-500">{parking.name}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <div className="flex items-center justify-between text-sm">
              <label className="font-medium text-slate-700">Available spaces right now</label>
              <span className="rounded-md bg-blue-50 px-2 py-0.5 text-sm font-bold text-blue-700">
                {availableSpaces} / {capacity}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={capacity}
              value={availableSpaces}
              onChange={(e) => setAvailableSpaces(Number(e.target.value))}
              className="mt-2 w-full accent-blue-600"
            />
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                onClick={() => setAvailableSpaces(0)}
                className="flex-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
              >
                Full (0)
              </button>
              <button
                type="button"
                onClick={() => setAvailableSpaces(Math.max(1, Math.round(capacity * 0.35)))}
                className="flex-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100"
              >
                Few spaces
              </button>
              <button
                type="button"
                onClick={() => setAvailableSpaces(Math.max(1, Math.round(capacity * 0.75)))}
                className="flex-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
              >
                Plenty open
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Quick note (optional)
            </label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g., Clear entry near side lane corner"
              maxLength={200}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>

          {error && (
            <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              <CheckCircle2 className="h-4 w-4" />
              {submitting ? 'Submitting...' : 'Submit update'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
