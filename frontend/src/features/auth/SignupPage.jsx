import { Link, Navigate } from 'react-router-dom';
import { Field, Input } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { AuthPanel } from './AuthPanel.jsx';

export function SignupPage() {
  const { user, signup } = useAuth();
  if (user) return <Navigate replace to="/dashboard" />;

  return (
    <AuthPanel
      title="Create your workspace" button="Create workspace"
      onSubmit={({ email, password, name }) => signup(email, password, name)}
      footer={<Link to="/login" className="w-fit text-accent hover:underline">Already have an account? Sign in</Link>}
    >
      <Field label="Full name"><Input size="lg" name="name" autoComplete="name" /></Field>
      <Field label="Email" required><Input size="lg" name="email" type="email" autoComplete="email" /></Field>
      <Field label="Password" hint="Use at least 10 characters." required>
        <Input size="lg" name="password" type="password" autoComplete="new-password" minLength={10} maxLength={128} />
      </Field>
    </AuthPanel>
  );
}
