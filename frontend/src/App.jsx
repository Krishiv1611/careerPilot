import { lazy, Suspense, useLayoutEffect, useSyncExternalStore } from 'react';
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';

import RequireAuth from './components/auth/RequireAuth.jsx';
import { AppShell } from './components/shell/AppShell.jsx';
import { ErrorBoundary } from './components/shell/ErrorBoundary.jsx';
import { PublicHeader } from './components/shell/PublicHeader.jsx';
import { SkipLink } from './components/shell/SkipLink.jsx';
import { InlineNotice, Skeleton, Toaster } from './components/ui/index.js';
import { AuthProvider } from './context/AuthContext.jsx';
import { useAuth } from './context/auth-context.js';
import { applyTheme, getThemePreference, subscribeThemePreference } from './app/theme.js';
import { PageTransition } from './motion/PageTransition.jsx';
import NotFound from './pages/NotFound.jsx';
import { OnboardingGate } from './features/onboarding/OnboardingGate.jsx';

const Landing = lazy(() => import('./features/landing/LandingPage.jsx').then(({ LandingPage }) => ({ default: LandingPage })));
const Login = lazy(() => import('./features/auth/LoginPage.jsx').then(({ LoginPage }) => ({ default: LoginPage })));
const Signup = lazy(() => import('./features/auth/SignupPage.jsx').then(({ SignupPage }) => ({ default: SignupPage })));
const ForgotPassword = lazy(() => import('./features/auth/ForgotPasswordPage.jsx').then(({ ForgotPasswordPage }) => ({ default: ForgotPasswordPage })));
const ResetPassword = lazy(() => import('./features/auth/ResetPasswordPage.jsx').then(({ ResetPasswordPage }) => ({ default: ResetPasswordPage })));
const VerifyEmail = lazy(() => import('./features/auth/VerifyEmailPage.jsx').then(({ VerifyEmailPage }) => ({ default: VerifyEmailPage })));
const Today = lazy(() => import('./features/today/TodayPage.jsx').then(({ TodayPage }) => ({ default: TodayPage })));
const Jobs = lazy(() => import('./features/jobs/JobsPage.jsx').then(({ JobsPage }) => ({ default: JobsPage })));
const Profile = lazy(() => import('./features/profile/ProfilePage.jsx').then(({ ProfilePage }) => ({ default: ProfilePage })));
const Studio = lazy(() => import('./features/studio/StudioPage.jsx').then(({ StudioPage }) => ({ default: StudioPage })));
const Applications = lazy(() => import('./features/applications/ApplicationsPage.jsx').then(({ ApplicationsPage }) => ({ default: ApplicationsPage })));
const Growth = lazy(() => import('./features/growth/GrowthPage.jsx').then(({ GrowthPage }) => ({ default: GrowthPage })));
const Settings = lazy(() => import('./features/settings/SettingsPage.jsx').then(({ SettingsPage }) => ({ default: SettingsPage })));
const Capture = lazy(() => import('./features/capture/CapturePage.jsx').then(({ CapturePage }) => ({ default: CapturePage })));
const Onboarding = lazy(() => import('./features/onboarding/OnboardingPage.jsx').then(({ OnboardingPage }) => ({ default: OnboardingPage })));
const Review = lazy(() => import('./features/review/ReviewPage.jsx').then(({ ReviewPage }) => ({ default: ReviewPage })));

function ThemeSync() {
  const preference = useSyncExternalStore(subscribeThemePreference, getThemePreference, () => 'system');
  useLayoutEffect(() => applyTheme(preference), [preference]);
  return null;
}

function PublicLayout() {
  const { pathname } = useLocation();
  const { bootError } = useAuth();
  return (
    <div className="min-h-dvh bg-canvas text-fg">
      <SkipLink />
      <PublicHeader />
      <main id="main" tabIndex={-1}>
        {bootError && <InlineNotice className="mx-auto my-4 max-w-page" tone="danger">{bootError}</InlineNotice>}
        <PageTransition key={pathname}><Outlet /></PageTransition>
      </main>
    </div>
  );
}

function ProtectedLayout() {
  return <RequireAuth><OnboardingGate><AppShell /></OnboardingGate></RequireAuth>;
}

function AppContent() {
  return (
    <ErrorBoundary>
      <Suspense fallback={(
        <div aria-label="Loading page" role="status" className="mx-auto max-w-page space-y-4 p-6">
          <Skeleton variant="text" className="w-40" />
          <Skeleton />
          <Skeleton />
        </div>
      )}>
        <Routes>
          <Route element={<PublicLayout />}>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/verify-email" element={<VerifyEmail />} />
            <Route path="*" element={<NotFound />} />
          </Route>
          <Route path="/welcome" element={<RequireAuth><Onboarding /></RequireAuth>} />
          <Route element={<ProtectedLayout />}>
            <Route path="/dashboard" element={<Today />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/profile/tailor" element={<Studio />} />
            <Route path="/applications" element={<Applications />} />
            <Route path="/growth" element={<Growth />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/capture" element={<Capture />} />
            <Route path="/review" element={<Review />} />
          </Route>
          <Route path="/upload" element={<Navigate replace to="/profile" />} />
          <Route path="/add-job" element={<Navigate replace to="/jobs" />} />
          <Route path="/analyze-jd" element={<Navigate replace to="/profile" />} />
          <Route path="/careerpilot" element={<Navigate replace to="/jobs" />} />
        </Routes>
      </Suspense>
      <Toaster />
    </ErrorBoundary>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ThemeSync />
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </BrowserRouter>
  );
}
