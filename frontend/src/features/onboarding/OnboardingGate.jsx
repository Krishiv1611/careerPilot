import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/auth-context.js';

// The capture popup is opened by the bookmarklet and must work before setup is finished.
const EXEMPT = ['/capture'];

export function OnboardingGate({ children }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  if (user && !user.onboarded_at && !EXEMPT.includes(pathname)) return <Navigate to="/welcome" replace />;
  return children;
}
