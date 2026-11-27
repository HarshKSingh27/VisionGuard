import axios from 'axios';

export const TOKEN_KEY = 'visionguard_token';
export const USER_KEY = 'visionguard_user';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 60000,
  headers: {
    Accept: 'application/json',
  },
});

// Attach Bearer token to outgoing requests
api.interceptors.request.use(
  (config) => {
    const rawToken = localStorage.getItem(TOKEN_KEY);
    const token = typeof rawToken === 'string' ? rawToken.trim() : '';
    if (token && token !== 'undefined' && token !== 'null') {
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Handle 401 responses globally without breaking SPA state
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const requestUrl = error?.config?.url || '';
    const isAuthAttempt =
      requestUrl.includes('/auth/login') || requestUrl.includes('/auth/register');

    if (status === 401 && !isAuthAttempt) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      window.dispatchEvent(new CustomEvent('visionguard:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  login: (credentials) =>
    api.post('/auth/login', credentials).then((res) => res.data),
  register: (userData) =>
    api.post('/auth/register', userData).then((res) => res.data),
  getMe: () => api.get('/auth/me').then((res) => res.data),
};

export const inspectionAPI = {
  create: (formData, onUploadProgress) =>
    api
      .post('/inspections', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
      })
      .then((res) => res.data),
  list: (params = {}) =>
    api.get('/inspections', { params }).then((res) => res.data),
  getById: (id) => api.get(`/inspections/${id}`).then((res) => res.data),
  delete: (id) => api.delete(`/inspections/${id}`).then((res) => res.data),
};

export const dashboardAPI = {
  getSummary: () => api.get('/dashboard/summary').then((res) => res.data),
  getDefectDistribution: () =>
    api.get('/dashboard/defect-distribution').then((res) => res.data),
  getTrends: (params = {}) =>
    api.get('/dashboard/inspection-trends', { params }).then((res) => res.data),
  getRecent: (params = { limit: 5 }) =>
    api.get('/dashboard/recent', { params }).then((res) => res.data),
};

export const reportAPI = {
  getReport: (id) =>
    api
      .get(`/reports/${id}/report`, { responseType: 'blob' })
      .then((res) => res.data),
};

export const modelAPI = {
  getStatus: () => api.get('/model/status').then((res) => res.data),
};

export default api;
