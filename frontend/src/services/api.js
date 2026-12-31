import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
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
    if (error.response && error.response.status === 401 && originalRequest && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem('auth_refresh_token');

      if (refreshToken) {
        try {
          const refreshRes = await axios.post(`${API_BASE_URL}/auth/token/refresh/`, {
            refresh: refreshToken,
          });

          const newAccessToken = refreshRes.data.access;
          localStorage.setItem('auth_token', newAccessToken);

          originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
          return apiClient(originalRequest);
        } catch (refreshErr) {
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

const unwrapData = (data) => {
  if (data && Array.isArray(data.results)) {
    return data.results;
  }
  return data;
};

export const extractApiError = (error, fallback = 'An unexpected error occurred.') => {
  const data = error?.response?.data;
  if (!data) {
    return error?.message || fallback;
  }
  if (typeof data === 'string') {
    return fallback;
  }
  if (data.error) return String(data.error);
  if (data.detail) return String(data.detail);
  if (Array.isArray(data.non_field_errors) && data.non_field_errors.length > 0) {
    return String(data.non_field_errors[0]);
  }
  const firstKey = Object.keys(data)[0];
  if (firstKey) {
    const val = data[firstKey];
    const msg = Array.isArray(val) ? val[0] : val;
    return `${firstKey}: ${msg}`;
  }
  return fallback;
};

// ==============================================================================
// Core, Health & Dashboard Summary APIs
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

export const getDashboardSummary = async () => {
  const response = await apiClient.get('/dashboard/summary/');
  return { data: response.data, isLive: true };
};

// ==============================================================================
// Application Management APIs
// ==============================================================================
export const getApplications = async () => {
  const response = await apiClient.get('/applications/');
  return { data: unwrapData(response.data), isLive: true };
};

export const getApplicationDetail = async (id) => {
  const response = await apiClient.get(`/applications/${id}/`);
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
  await apiClient.delete(`/applications/${id}/`);
  return { success: true, isLive: true };
};

// ==============================================================================
// Performance Test Configuration APIs
// ==============================================================================
export const getTestPlans = async (params = {}) => {
  const response = await apiClient.get('/tests/', { params });
  return { data: unwrapData(response.data), isLive: true };
};

export const getTestPlanDetail = async (id) => {
  const response = await apiClient.get(`/tests/${id}/`);
  return { data: response.data, isLive: true };
};

export const createTestPlan = async (testData) => {
  const response = await apiClient.post('/tests/', testData);
  return { data: response.data, isLive: true };
};

export const updateTestPlan = async (id, testData) => {
  const response = await apiClient.put(`/tests/${id}/`, testData);
  return { data: response.data, isLive: true };
};

export const deleteTestPlan = async (id) => {
  await apiClient.delete(`/tests/${id}/`);
  return { success: true, isLive: true };
};

// ==============================================================================
// Test Execution & Telemetry APIs
// ==============================================================================
export const getExecutions = async (params = {}) => {
  const response = await apiClient.get('/executions/', { params });
  const payload = response.data;
  const results = unwrapData(payload);
  return {
    data: Array.isArray(results) ? results : [],
    count: typeof payload?.count === 'number' ? payload.count : (Array.isArray(results) ? results.length : 0),
    next: payload?.next || null,
    previous: payload?.previous || null,
    isLive: true,
  };
};

export const startTestExecution = async (executionConfig) => {
  const payload = {
    testId: executionConfig.testId,
    asyncExecution: executionConfig.asyncExecution !== undefined ? executionConfig.asyncExecution : true,
  };
  if (executionConfig.metrics !== undefined) {
    payload.metrics = executionConfig.metrics;
    payload.asyncExecution = false;
  }
  const response = await apiClient.post('/executions/start/', payload);
  return { data: response.data, isLive: true };
};

export const getExecutionDetail = async (id) => {
  const response = await apiClient.get(`/executions/${id}/`);
  return { data: response.data, isLive: true };
};

export const getExecutionResults = async (id) => {
  const response = await apiClient.get(`/executions/${id}/results/`);
  return { data: response.data, isLive: true };
};

export const getExecutionAnalysis = async (id) => {
  const response = await apiClient.get(`/executions/${id}/analysis/`);
  return { data: response.data, isLive: true };
};

export const getExecutionRecommendations = async (id) => {
  const response = await apiClient.get(`/executions/${id}/recommendations/`);
  return { data: response.data, isLive: true };
};

// ==============================================================================
// Performance Results & Reports APIs
// ==============================================================================
export const getPerformanceResults = async () => {
  const response = await apiClient.get('/results/');
  return { data: unwrapData(response.data), isLive: true };
};

export const getReports = async (params = {}) => {
  const response = await apiClient.get('/reports/', { params });
  return { data: unwrapData(response.data), isLive: true };
};

export const getReportDetail = async (id) => {
  const response = await apiClient.get(`/reports/${id}/`);
  return { data: response.data, isLive: true };
};

export const getReportHtml = async (id) => {
  const response = await apiClient.get(`/reports/${id}/html/`, {
    responseType: 'text',
  });
  return response.data;
};

export const getReportJtl = async (id) => {
  const response = await apiClient.get(`/reports/${id}/jtl/`, {
    responseType: 'blob',
  });
  return response.data;
};

export default apiClient;
