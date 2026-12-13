import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { MapPin, ShieldCheck, LogIn, LogOut, Camera, MapPinPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();

  const isActive = (path) =>
    location.pathname === path
      ? 'bg-slate-800 text-white font-semibold border border-slate-700'
      : 'text-slate-300 hover:text-white hover:bg-slate-900';

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950 text-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2.5 sm:px-6">
        <Link to="/" className="flex items-center gap-3">
          {/* Spinning Tyre Emblem */}
          <div className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-700 bg-slate-900 shadow-inner">
            <svg width="26" height="26" viewBox="0 0 26 26" className="tyre-spin">
              <circle cx="13" cy="13" r="10.5" fill="#090d14" stroke="#475569" strokeWidth="2.5" />
              <circle cx="13" cy="13" r="5.6" fill="none" stroke="#38bdf8" strokeWidth="1.5" />
              <line x1="13" y1="6.5" x2="13" y2="19.5" stroke="#cbd5e1" strokeWidth="1.3" />
              <line x1="6.5" y1="13" x2="19.5" y2="13" stroke="#cbd5e1" strokeWidth="1.3" />
              <circle cx="13" cy="13" r="2" fill="#2563eb" />
            </svg>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span
                className="text-base font-bold tracking-tight text-white"
                style={{ fontFamily: "'Space Grotesk', sans-serif" }}
              >
                ParkSmart AI
              </span>
              <span className="hidden rounded border border-emerald-500/40 bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-300 sm:inline-block">
                Nagpur
              </span>
            </div>
            <p className="hidden text-[11px] text-slate-400 sm:block">
              Side-Lane Parking & Congestion Relief
            </p>
          </div>
        </Link>

        <nav className="flex items-center gap-1.5 sm:gap-2">
          <Link
            to="/"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs sm:text-sm transition ${isActive(
              '/'
            )}`}
          >
            <MapPin className="h-4 w-4 text-emerald-400" />
            <span>Discover</span>
          </Link>

          <Link
            to="/vision"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs sm:text-sm transition ${isActive(
              '/vision'
            )}`}
          >
            <Camera className="h-4 w-4 text-amber-400" />
            <span className="hidden sm:inline">AI Camera</span>
            <span className="sm:hidden">YOLO</span>
          </Link>

          <Link
            to="/register-parking"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs sm:text-sm transition ${isActive(
              '/register-parking'
            )}`}
          >
            <MapPinPlus className="h-4 w-4 text-sky-400" />
            <span className="hidden md:inline">List a Spot</span>
          </Link>

          <Link
            to="/admin"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs sm:text-sm transition ${isActive(
              '/admin'
            )}`}
          >
            <ShieldCheck className="h-4 w-4 text-blue-400" />
            <span>Admin</span>
          </Link>

          {user ? (
            <div className="ml-1 flex items-center gap-2 border-l border-slate-800 pl-2 sm:pl-3">
              <span className="hidden text-xs font-medium text-slate-300 md:inline">
                {user.name} ({user.role})
              </span>
              <button
                onClick={logout}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="ml-1 inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-500"
            >
              <LogIn className="h-3.5 w-3.5" />
              <span>Sign in</span>
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
