import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Field, InlineNotice, Input } from '../../components/ui/index.js';
import { requestPasswordReset } from '../../services/api.js';
import { AuthPanel } from './AuthPanel.jsx';

export function ForgotPasswordPage() {
  const [sent, setSent] = useState(false);
  const submit = async ({ email }) => {
    await requestPasswordReset(email);
    setSent(true);
  };

  return (
    <AuthPanel title="Forgot password" button="Send reset link" onSubmit={sent ? undefined : submit}
      footer={<Link to="/login" className="w-fit text-accent hover:underline">Back to sign in</Link>}>
      {sent ? <InlineNotice>If an account uses that email, a reset link will be sent.</InlineNotice>
        : <Field label="Email" required><Input size="lg" name="email" type="email" autoComplete="email" /></Field>}
    </AuthPanel>
  );
}
