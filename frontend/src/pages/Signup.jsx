import { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../context/auth-context';
import { AuthForm, AuthInput } from '../components/auth/AuthForm';

export default function Signup() {
  const { user, signup } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  if (user) return <Navigate to="/dashboard" replace />;

  return (
    <AuthForm title="Create your workspace" description="Keep your roles, resumes, and applications together." action="Create workspace"
      onSubmit={() => signup(email, password, name)}
      footer={<>Already have an account? <Link to="/login">Sign in</Link></>}>
      <AuthInput label="Full name" value={name} onChange={setName} autoComplete="name" />
      <AuthInput label="Email" type="email" value={email} onChange={setEmail} autoComplete="email" />
      <AuthInput label="Password" type="password" value={password} onChange={setPassword} autoComplete="new-password" minLength={10} />
      <p className="auth-password-hint">Use at least 10 characters.</p>
    </AuthForm>
  );
}
