import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { MapPin, ShieldCheck, LogIn, LogOut, Navigation2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();

  const isActive = (path) =>
    location.pathname === path
      ? 'bg-blue-50 text-blue-700 font-semibold'
      : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100';

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm">
            <Navigation2 className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-base font-bold tracking-tight text-slate-900">
                ParkSmart AI
              </span>
              <span className="hidden rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 sm:inline-block">
                Nagpur
              </span>
            </div>
            <p className="hidden text-xs text-slate-500 sm:block">
              Discover Parking. Avoid Congestion.
            </p>
          </div>
        </Link>

        <nav className="flex items-center gap-1.5 sm:gap-2">
          <Link
            to="/"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm transition ${isActive(
              '/'
            )}`}
          >
            <MapPin className="h-4 w-4" />
            <span>Discover</span>
          </Link>

          <Link
            to="/admin"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm transition ${isActive(
              '/admin'
            )}`}
          >
            <ShieldCheck className="h-4 w-4" />
            <span>Admin</span>
          </Link>

          {user ? (
            <div className="ml-1 flex items-center gap-2 border-l border-slate-200 pl-2 sm:pl-3">
              <span className="hidden text-xs font-medium text-slate-700 md:inline">
                {user.name} ({user.role})
              </span>
              <button
                onClick={logout}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="ml-1 inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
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
