import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Field, InlineNotice, Input } from '../../components/ui/index.js';
import { resetPassword } from '../../services/api.js';
import { AuthPanel } from './AuthPanel.jsx';

export function ResetPasswordPage() {
  const [query] = useSearchParams();
  const [done, setDone] = useState(false);
  const token = query.get('token') ?? '';
  const canReset = token.length >= 20 && token.length <= 200 && !done;

  async function submit({ password }) {
    await resetPassword(token, password);
    setDone(true);
  }

  return (
    <AuthPanel title="Reset password" button="Reset password" onSubmit={canReset ? submit : undefined}
      footer={done
        ? <Link to="/login" className="w-fit text-accent hover:underline">Sign in with your new password</Link>
        : <Link to="/forgot-password" className="w-fit text-accent hover:underline">Request a new reset link</Link>}>
      {done ? <InlineNotice>Your password was reset.</InlineNotice> : canReset ? (
        <Field label="New password" hint="Use at least 10 characters." required>
          <Input size="lg" name="password" type="password" autoComplete="new-password" minLength={10} maxLength={128} />
        </Field>
      ) : <InlineNotice tone="danger">This reset link is invalid or missing.</InlineNotice>}
    </AuthPanel>
  );
}
