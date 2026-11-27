// Baseline seed store for initial state & local persistence
const STORAGE_PREFIX = 'perf_framework_';

export const initialApplications = [
  {
    id: 'app-1',
    name: 'E-Commerce Storefront API',
    targetUrl: 'https://shop.production.internal/api/v1',
    description: 'High-throughput catalog, search, and checkout microservices.',
    status: 'Active',
    createdAt: '2026-11-15T10:30:00Z',
    isSeedData: true,
  },
  {
    id: 'app-2',
    name: 'Authentication & SSO Service',
    targetUrl: 'https://auth.production.internal/oauth/token',
    description: 'OAuth2 / OpenID Connect authorization and session gateway.',
    status: 'Active',
    createdAt: '2026-11-18T14:15:00Z',
    isSeedData: true,
  },
  {
    id: 'app-3',
    name: 'Payment Processing Gateway',
    targetUrl: 'https://payments.internal/v2/transactions',
    description: 'Stripe & Banking rails transaction webhooks and charges.',
    status: 'Active',
    createdAt: '2026-11-20T09:00:00Z',
    isSeedData: true,
  },
];

export const initialTestPlans = [
  {
    id: 'test-1',
    appId: 'app-1',
    appName: 'E-Commerce Storefront API',
    name: 'Checkout Flow Stress Benchmark',
    testType: 'Stress',
    virtualUsers: 500,
    duration: 300, // seconds
    rampUp: 60, // seconds
    thresholdMaxLatency: 250, // ms
    thresholdErrorRate: 1.0, // percent
    createdAt: '2026-11-21T11:00:00Z',
    isSeedData: true,
  },
  {
    id: 'test-2',
    appId: 'app-2',
    appName: 'Authentication & SSO Service',
    name: 'Token Exchange Concurrency Spike',
    testType: 'Spike',
    virtualUsers: 1200,
    duration: 180,
    rampUp: 15,
    thresholdMaxLatency: 400,
    thresholdErrorRate: 2.0,
    createdAt: '2026-11-22T16:45:00Z',
    isSeedData: true,
  },
];

export const initialExecutions = [
  {
    id: 'exec-8492',
    testId: 'test-1',
    testName: 'Checkout Flow Stress Benchmark',
    appName: 'E-Commerce Storefront API',
    status: 'Completed',
    startedAt: '2026-11-23T11:20:00Z',
    endedAt: '2026-11-23T11:25:00Z',
    virtualUsers: 500,
    avgResponseTime: 142,
    p90: 210,
    p95: 238,
    throughput: 840,
    errorRate: 0.12,
    successfulRequests: 251640,
    failedRequests: 302,
    isSeedData: true,
  },
  {
    id: 'exec-8491',
    testId: 'test-2',
    testName: 'Token Exchange Concurrency Spike',
    appName: 'Authentication & SSO Service',
    status: 'Completed',
    startedAt: '2026-11-23T08:10:00Z',
    endedAt: '2026-11-23T08:13:00Z',
    virtualUsers: 1200,
    avgResponseTime: 312,
    p90: 420,
    p95: 495,
    throughput: 1650,
    errorRate: 1.85,
    successfulRequests: 294200,
    failedRequests: 5540,
    isSeedData: true,
  },
  {
    id: 'exec-8490',
    testId: 'test-1',
    testName: 'Checkout Flow Stress Benchmark',
    appName: 'E-Commerce Storefront API',
    status: 'Failed',
    startedAt: '2026-11-22T19:30:00Z',
    endedAt: '2026-11-22T19:32:00Z',
    virtualUsers: 1500,
    avgResponseTime: 980,
    p90: 1650,
    p95: 2400,
    throughput: 320,
    errorRate: 14.5,
    successfulRequests: 32800,
    failedRequests: 5560,
    failureReason: 'Threshold Exceeded: Error Rate > 1.0% (14.5% reached under 1500 VUs)',
    isSeedData: true,
  },
];

// Helper to get or set local store
export const getLocalStore = (key, fallback) => {
  try {
    const raw = localStorage.getItem(STORAGE_PREFIX + key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (e) {
    return fallback;
  }
};

export const setLocalStore = (key, value) => {
  try {
    localStorage.setItem(STORAGE_PREFIX + key, JSON.stringify(value));
  } catch (e) {
    console.error('Local store write error:', e);
  }
};
