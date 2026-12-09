import { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../context/auth-context';
import { AuthForm, AuthInput } from '../components/auth/AuthForm';

export default function Login() {
  const { user, login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  if (user) return <Navigate to="/dashboard" replace />;

  return (
    <AuthForm title="Sign in" description="Continue your job search in CareerPilot." action="Sign in"
      onSubmit={() => login(email, password)}
      footer={<>New to CareerPilot? <Link to="/signup">Create a workspace</Link></>}>
      <AuthInput label="Email" type="email" value={email} onChange={setEmail} autoComplete="email" />
      <AuthInput label="Password" type="password" value={password} onChange={setPassword} autoComplete="current-password" />
    </AuthForm>
  );
}
