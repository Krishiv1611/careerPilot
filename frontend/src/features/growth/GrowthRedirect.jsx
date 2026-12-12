import { Navigate, useLocation } from 'react-router-dom';

// Growth now lives on Profile & Proof; keep old links such as /growth?skill=docker working.
export function GrowthRedirect() {
  const { search } = useLocation();
  return <Navigate replace to={{ pathname: '/profile', search, hash: '#growth' }} />;
}
