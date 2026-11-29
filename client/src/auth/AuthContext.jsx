/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useMemo, useState } from 'react';

const AuthContext = createContext(null);
const STORAGE_KEY = 'mountainhut.auth';
const SIGNED_OUT_KEY = 'mountainhut.signedOut';


// also used by api.js, which is not a component, when the server says the login is no longer valid
export function forgetStoredSession() {
  localStorage.removeItem(STORAGE_KEY);
  localStorage.setItem(SIGNED_OUT_KEY, 'true');
}

function readStoredSession() {
  try {
    if (localStorage.getItem(SIGNED_OUT_KEY) === 'true') return null;
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(readStoredSession);

  function signIn(token, user) {
    const userProfile = {
      id: user.id,
      email: user.email,
      fullName: [user.firstName, user.lastName].filter(Boolean).join(' '),
      role: user.role,
    };
    const nextSession = { isAuthenticated: true, token, userProfile, mustChangePassword: Boolean(user.must_change_password) };
    localStorage.removeItem(SIGNED_OUT_KEY);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(nextSession));
    setSession(nextSession);
    return nextSession;
  }

  function updateCredentials(token, user) {
    const current = readStoredSession();
    if (!current) return;
    const nextSession = {
      ...current,
      ...(token ? { token } : {}),
      mustChangePassword: false,
      ...(user ? { userProfile: { ...current.userProfile, id: user.id ?? current.userProfile.id, email: user.email ?? current.userProfile.email, fullName: [user.firstName, user.lastName].filter(Boolean).join(' ') || current.userProfile.fullName, role: user.role ?? current.userProfile.role } } : {}),
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(nextSession));
    setSession(nextSession);
  }

  function signOut() {
    forgetStoredSession();
    setSession(null);
  }

  const value = useMemo(() => ({ session, signIn, signOut, updateCredentials }), [session]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
}
