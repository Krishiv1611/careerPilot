import { useId, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

export function AuthForm({ title, description, action, onSubmit, footer, children }) {
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError('');
    setLoading(true);
    try {
      const result = await onSubmit();
      if (!result.success) setError(result.error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-layout">
      <section className="auth-panel" aria-labelledby="auth-title">
        <h1 id="auth-title">{title}</h1>
        <p className="auth-description">{description}</p>
        <form className="auth-form" onSubmit={submit}>
          {children}
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button type="submit" className="apple-button apple-button-primary" disabled={loading}>{loading ? 'Please wait…' : action}</button>
        </form>
        <p className="auth-footer">{footer}</p>
      </section>
    </div>
  );
}

export function AuthInput({ label, type = 'text', value, onChange, autoComplete, minLength }) {
  const [show, setShow] = useState(false);
  const id = useId();
  const password = type === 'password';
  return (
    <div className="auth-field">
      <label htmlFor={id}>{label}</label>
      <span className="auth-input-wrap">
        <input id={id} type={show ? 'text' : type} value={value} autoComplete={autoComplete} minLength={minLength}
          className={password ? 'has-toggle' : undefined} required onChange={(event) => onChange(event.target.value)} />
        {password && <button type="button" onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'}>{show ? <EyeOff size={18} /> : <Eye size={18} />}</button>}
      </span>
    </div>
  );
}
