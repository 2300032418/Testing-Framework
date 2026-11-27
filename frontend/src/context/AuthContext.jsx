import React, { createContext, useContext, useState, useEffect } from 'react';
import axios from 'axios';

const AuthContext = createContext();

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('auth_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [token, setToken] = useState(() => {
    return localStorage.getItem('auth_token') || null;
  });

  const isAuthenticated = Boolean(token);

  const login = async (email, password) => {
    if (!email || !password) {
      throw new Error('Please enter both email and password.');
    }

    try {
      const response = await axios.post(`${API_BASE_URL}/auth/login/`, {
        username: email.trim(),
        password: password,
      });

      const { access, refresh, user: profile } = response.data;
      const loggedUser = profile || {
        name: email.split('@')[0],
        email,
        role: 'DevOps Tester',
      };

      setUser(loggedUser);
      setToken(access);
      localStorage.setItem('auth_user', JSON.stringify(loggedUser));
      localStorage.setItem('auth_token', access);
      if (refresh) {
        localStorage.setItem('auth_refresh_token', refresh);
      }
      return loggedUser;
    } catch (err) {
      const detail =
        err.response?.data?.detail ||
        err.response?.data?.error ||
        (err.response?.status === 401
          ? 'Invalid credentials. Check your email and password.'
          : 'Unable to connect to authentication service.');
      throw new Error(detail);
    }
  };

  const register = async (name, email, password) => {
    if (!name || !email || !password) {
      throw new Error('All registration fields are required.');
    }

    try {
      const response = await axios.post(`${API_BASE_URL}/auth/register/`, {
        name: name.trim(),
        email: email.trim(),
        password: password,
        confirm_password: password,
      });

      const { tokens, user: profile } = response.data;
      const newUser = profile || {
        name,
        email,
        role: 'Performance Engineer',
      };

      const accessToken = tokens?.access;
      setUser(newUser);
      setToken(accessToken);
      localStorage.setItem('auth_user', JSON.stringify(newUser));
      localStorage.setItem('auth_token', accessToken);
      if (tokens?.refresh) {
        localStorage.setItem('auth_refresh_token', tokens.refresh);
      }
      return newUser;
    } catch (err) {
      if (err.response?.data) {
        const errors = err.response.data;
        const firstErrorKey = Object.keys(errors)[0];
        const errorMsg = Array.isArray(errors[firstErrorKey]) ? errors[firstErrorKey][0] : errors[firstErrorKey];
        throw new Error(errorMsg || 'Registration failed.');
      }
      throw new Error('Network error: unable to reach registration service.');
    }
  };

  const logout = () => {
    setUser(null);
    setToken(null);
    localStorage.removeItem('auth_user');
    localStorage.removeItem('auth_token');
    localStorage.removeItem('auth_refresh_token');
  };

  return (
    <AuthContext.Provider value={{ user, token, isAuthenticated, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
