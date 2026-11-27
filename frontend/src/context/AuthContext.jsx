import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authAPI, TOKEN_KEY, USER_KEY } from '../services/api';

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext(null);

function readStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState(() => readStoredUser());
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)));

  const clearSession = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const persistUser = useCallback((userData) => {
    if (userData) {
      localStorage.setItem(USER_KEY, JSON.stringify(userData));
    } else {
      localStorage.removeItem(USER_KEY);
    }
    setUser(userData);
  }, []);

  // Load current user on mount when token exists
  useEffect(() => {
    let active = true;

    async function loadCurrentUser() {
      const storedToken = localStorage.getItem(TOKEN_KEY);
      if (!storedToken) {
        if (active) setLoading(false);
        return;
      }

      try {
        const me = await authAPI.getMe();
        if (active) {
          persistUser(me);
        }
      } catch {
        if (active) {
          clearSession();
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadCurrentUser();

    const handleUnauthorized = () => {
      clearSession();
    };
    window.addEventListener('visionguard:unauthorized', handleUnauthorized);

    return () => {
      active = false;
      window.removeEventListener('visionguard:unauthorized', handleUnauthorized);
    };
  }, [clearSession, persistUser]);

  const login = useCallback(
    async (credentials) => {
      const data = await authAPI.login(credentials);
      const accessToken = data?.access_token || data?.token;

      if (!accessToken) {
        throw new Error('Authentication token missing from server response.');
      }

      localStorage.setItem(TOKEN_KEY, accessToken);
      setToken(accessToken);

      if (data?.user) {
        persistUser(data.user);
        return data.user;
      }

      const me = await authAPI.getMe();
      persistUser(me);
      return me;
    },
    [persistUser]
  );

  const register = useCallback(
    async (userData) => {
      const data = await authAPI.register(userData);
      const accessToken = data?.access_token || data?.token;

      if (accessToken) {
        localStorage.setItem(TOKEN_KEY, accessToken);
        setToken(accessToken);
        if (data?.user) {
          persistUser(data.user);
        } else {
          const me = await authAPI.getMe();
          persistUser(me);
        }
      }

      return data;
    },
    [persistUser]
  );

  const logout = useCallback(() => {
    clearSession();
  }, [clearSession]);

  const value = {
    user,
    token,
    loading,
    isAuthenticated: Boolean(token && user),
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;
