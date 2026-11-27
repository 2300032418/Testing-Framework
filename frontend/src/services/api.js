import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request Interceptor: Attach JWT Bearer Token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Handle Token Refresh on 401 & Session Expiration
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Handle 401 Unauthorized (Expired Access Token)
    if (error.response && error.response.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem('auth_refresh_token');

      if (refreshToken) {
        try {
          const refreshRes = await axios.post(`${API_BASE_URL}/auth/token/refresh/`, {
            refresh: refreshToken,
          });

          const newAccessToken = refreshRes.data.access;
          localStorage.setItem('auth_token', newAccessToken);

          // Update header and retry original request
          originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
          return apiClient(originalRequest);
        } catch (refreshErr) {
          console.warn('Session expired. Redirecting to login.');
          localStorage.removeItem('auth_token');
          localStorage.removeItem('auth_refresh_token');
          localStorage.removeItem('auth_user');
          if (window.location.pathname !== '/login') {
            window.location.href = '/login?expired=1';
          }
          return Promise.reject(refreshErr);
        }
      } else {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('auth_user');
        if (window.location.pathname !== '/login') {
          window.location.href = '/login?expired=1';
        }
      }
    }

    return Promise.reject(error);
  }
);

// ==============================================================================
// Core & Health APIs
// ==============================================================================
export const getHealthStatus = async () => {
  try {
    const response = await apiClient.get('/health/');
    return { data: response.data, isLive: true };
  } catch (error) {
    return {
      data: {
        status: 'offline',
        service: 'Django REST Backend Unreachable',
        database: { engine: 'disconnected' },
      },
      isLive: false,
    };
  }
};

// ==============================================================================
// Application Management APIs (User Isolated in Backend Database)
// ==============================================================================
export const getApplications = async () => {
  const response = await apiClient.get('/applications/');
  return { data: response.data, isLive: true };
};

export const createApplication = async (appData) => {
  const response = await apiClient.post('/applications/', appData);
  return { data: response.data, isLive: true };
};

export const updateApplication = async (id, appData) => {
  const response = await apiClient.put(`/applications/${id}/`, appData);
  return { data: response.data, isLive: true };
};

export const deleteApplication = async (id) => {
  const response = await apiClient.delete(`/applications/${id}/`);
  return { success: true, isLive: true };
};

// ==============================================================================
// Performance Test Configuration APIs
// ==============================================================================
export const getTestPlans = async () => {
  const response = await apiClient.get('/tests/');
  return { data: response.data, isLive: true };
};

export const createTestPlan = async (testData) => {
  const response = await apiClient.post('/tests/', testData);
  return { data: response.data, isLive: true };
};

export const deleteTestPlan = async (id) => {
  const response = await apiClient.delete(`/tests/${id}/`);
  return { success: true, isLive: true };
};

// ==============================================================================
// Test Execution & Telemetry APIs
// ==============================================================================
export const getExecutions = async () => {
  const response = await apiClient.get('/executions/');
  return { data: response.data, isLive: true };
};

export const startTestExecution = async (executionConfig) => {
  const response = await apiClient.post('/executions/start/', {
    testId: executionConfig.testId,
    metrics: executionConfig.metrics || undefined,
  });
  return { data: response.data, isLive: true };
};

export const getExecutionDetail = async (id) => {
  const response = await apiClient.get(`/executions/${id}/`);
  return { data: response.data, isLive: true };
};

// ==============================================================================
// Performance Results & Reports APIs
// ==============================================================================
export const getPerformanceResults = async () => {
  const response = await apiClient.get('/results/');
  return { data: response.data, isLive: true };
};

export const getReports = async () => {
  const response = await apiClient.get('/reports/');
  return { data: response.data, isLive: true };
};

export const getReportDetail = async (id) => {
  const response = await apiClient.get(`/reports/${id}/`);
  return { data: response.data, isLive: true };
};

export default apiClient;
