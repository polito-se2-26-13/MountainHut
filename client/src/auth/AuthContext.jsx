/* eslint-disable react-refresh/only-export-components */
import { createContext, startTransition, useContext, useLayoutEffect, useMemo, useState } from 'react';

const AuthContext = createContext(null);
const STORAGE_KEY = 'mountainhut.auth';
const SIGNED_OUT_KEY = 'mountainhut.signedOut';
const PHOTO_KEY = 'mountainhut.photo';
// the photos of the hut: each login takes one that differs from the last, for the home and the header of every page
const HUT_PHOTOS = ['/DSC00187.JPG', '/DSC00260.JPG', '/DSC00277.JPG', '/DSC00372.jpg'];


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
    const nextSession = { isAuthenticated: true, token, userProfile };
    const otherPhotos = HUT_PHOTOS.filter((photo) => photo !== localStorage.getItem(PHOTO_KEY));
    localStorage.setItem(PHOTO_KEY, otherPhotos[Math.floor(Math.random() * otherPhotos.length)]);
    localStorage.removeItem(SIGNED_OUT_KEY);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(nextSession));
    // in the transition of the page change that follows, so both show at once: on its own it redrew the old page first,
    // the top bar over the guest home at sign-in and an empty window at sign-out
    startTransition(() => setSession(nextSession));
    return nextSession;
  }

  function signOut() {
    forgetStoredSession();
    startTransition(() => setSession(null));
  }

  // before the first paint, so a page never shows another photo first
  useLayoutEffect(() => {
    const photo = session && localStorage.getItem(PHOTO_KEY);
    if (photo) document.documentElement.style.setProperty('--hut-photo', `url("${photo}")`);
    else document.documentElement.style.removeProperty('--hut-photo');
  }, [session]);

  const value = useMemo(() => ({ session, signIn, signOut }), [session]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
}
