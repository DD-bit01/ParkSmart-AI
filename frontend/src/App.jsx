import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import Navbar from './components/Navbar';
import DiscoveryPage from './pages/DiscoveryPage';
import ParkingDetailsPage from './pages/ParkingDetailsPage';
import AdminDashboardPage from './pages/AdminDashboardPage';
import LoginPage from './pages/LoginPage';
import VisionPage from './pages/VisionPage';
import RegisterParkingPage from './pages/RegisterParkingPage';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="min-h-screen bg-slate-50 text-slate-900">
          <Navbar />
          <main>
            <Routes>
              <Route path="/" element={<DiscoveryPage />} />
              <Route path="/vision" element={<VisionPage />} />
              <Route path="/register-parking" element={<RegisterParkingPage />} />
              <Route path="/parking/:parkingId" element={<ParkingDetailsPage />} />
              <Route path="/admin" element={<AdminDashboardPage />} />
              <Route path="/login" element={<LoginPage />} />
            </Routes>
          </main>
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}
