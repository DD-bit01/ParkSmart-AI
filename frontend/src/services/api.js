import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('parksmart_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authApi = {
  login: (email, password) => api.post('/auth/login', { email, password }).then((r) => r.data),
  register: (name, email, password) =>
    api.post('/auth/register', { name, email, password }).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
};

export const parkingApi = {
  list: (params) => api.get('/parking', { params }).then((r) => r.data),
  nearby: (params) => api.get('/parking/nearby', { params }).then((r) => r.data),
  details: (parkingId) => api.get(`/parking/${parkingId}`).then((r) => r.data),
  recommend: (payload) => api.post('/recommendations', payload).then((r) => r.data),
  route: (params) => api.get('/navigation/route', { params }).then((r) => r.data),
  submitReport: (payload) => api.post('/reports', payload).then((r) => r.data),
  submitParkingSpot: (payload) => api.post('/parking/submit', payload).then((r) => r.data),
};

export const adminApi = {
  dashboard: () => api.get('/admin/dashboard').then((r) => r.data),
  listParking: () => api.get('/admin/parking').then((r) => r.data),
  createParking: (payload) => api.post('/admin/parking', payload).then((r) => r.data),
  updateParking: (id, payload) => api.patch(`/admin/parking/${id}`, payload).then((r) => r.data),
  listReports: (moderation_status) =>
    api.get('/admin/reports', { params: moderation_status ? { moderation_status } : {} }).then((r) => r.data),
  moderateReport: (reportId, payload) =>
    api.post(`/reports/${reportId}/moderate`, payload).then((r) => r.data),
  importOsm: () => api.post('/admin/import-osm').then((r) => r.data),
  cvDetect: (parkingId, file) => {
    const form = new FormData();
    form.append('image', file);
    return api
      .post(`/reports/${parkingId}/cv-detect`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
};

export const visionApi = {
  analyzeFrame: (file, parkingId = null, zonesJson = null, mode = 'SLOT_CNN') => {
    const form = new FormData();
    form.append('image', file);
    if (parkingId) form.append('parking_id', parkingId);
    if (zonesJson) form.append('zones_json', JSON.stringify(zonesJson));
    form.append('mode', mode);
    return api
      .post('/vision/analyze', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
};

export default api;
