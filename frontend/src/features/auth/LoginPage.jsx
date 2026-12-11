import { Link, Navigate, useLocation } from 'react-router-dom';
import { safeNextPath } from '../../app/auth-redirect.js';
import { Field, Input } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { AuthPanel } from './AuthPanel.jsx';

export function LoginPage() {
  const { user, login } = useAuth();
  const location = useLocation();
  if (user) return <Navigate replace to={safeNextPath(location.search)} />;

  return (
    <AuthPanel
      title="Sign in" button="Sign in"
      onSubmit={({ email, password }) => login(email, password)}
      footer={<>
        <Link to="/forgot-password" className="w-fit text-accent hover:underline">Forgot password?</Link>
        <Link to="/signup" className="w-fit text-accent hover:underline">Create a workspace</Link>
      </>}
    >
      <Field label="Email" required><Input size="lg" name="email" type="email" autoComplete="email" /></Field>
      <Field label="Password" required><Input size="lg" name="password" type="password" autoComplete="current-password" /></Field>
    </AuthPanel>
  );
}
