import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import Layout from './components/layout/Layout';

// Auth Pages
import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';

// SaaS Core Pages
import DashboardPage from './pages/dashboard/DashboardPage';
import ApplicationsPage from './pages/applications/ApplicationsPage';
import CreateTestPage from './pages/tests/CreateTestPage';
import TestExecutionPage from './pages/execution/TestExecutionPage';
import ExecutionHistoryPage from './pages/history/ExecutionHistoryPage';
import ResultsPage from './pages/results/ResultsPage';
import ReportsPage from './pages/reports/ReportsPage';
import JenkinsVisibilityPage from './pages/jenkins/JenkinsVisibilityPage';

import './App.css';

// Error Boundary to prevent full application crashes
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  componentDidCatch(error, errorInfo) {
    console.error('Unhandled UI Error caught by boundary:', error, errorInfo);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '2rem', textAlign: 'center', color: '#fff', background: '#0b0f17', minHeight: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
          <h2 style={{ fontSize: '1.5rem', marginBottom: '1rem', color: '#f43f5e' }}>Something went wrong</h2>
          <p style={{ color: '#94a3b8', maxWidth: '500px', marginBottom: '1.5rem' }}>{this.state.error?.message || 'An unexpected rendering error occurred.'}</p>
          <button className="btn btn-primary" onClick={() => { this.setState({ hasError: false, error: null }); window.location.href = '/'; }}>
            Reload Application
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

// Guard for protected application routes
const ProtectedRoute = ({ children }) => {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              {/* Public Auth Routes */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              {/* Authenticated Application Routes inside Master Layout */}
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <Layout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<DashboardPage />} />
                <Route path="applications" element={<ApplicationsPage />} />
                <Route path="tests" element={<CreateTestPage />} />
                <Route path="tests/create" element={<CreateTestPage />} />
                <Route path="execution" element={<TestExecutionPage />} />
                <Route path="history" element={<ExecutionHistoryPage />} />
                <Route path="results" element={<ResultsPage />} />
                <Route path="results/:executionId" element={<ResultsPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="jenkins" element={<JenkinsVisibilityPage />} />
              </Route>

              {/* Catch-all route */}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;
