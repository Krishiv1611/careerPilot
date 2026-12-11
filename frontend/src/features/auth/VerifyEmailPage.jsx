import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { InlineNotice } from '../../components/ui/index.js';
import { verifyEmail } from '../../services/api.js';
import { AuthPanel } from './AuthPanel.jsx';

export function VerifyEmailPage() {
  const [query] = useSearchParams();
  const [verified, setVerified] = useState(false);
  const token = query.get('token') ?? '';
  const canVerify = token.length >= 20 && token.length <= 200 && !verified;

  async function confirm() {
    await verifyEmail(token);
    setVerified(true);
  }

  return (
    <AuthPanel title="Verify email" button="Verify email" onSubmit={canVerify ? confirm : undefined}
      description={canVerify ? 'Confirm that this email belongs to your CareerPilot account.' : undefined}
      footer={<Link to={verified ? '/dashboard' : '/settings'} className="w-fit text-accent hover:underline">{verified ? 'Open your workspace' : 'Open account settings'}</Link>}>
      {verified && <InlineNotice>Your email address is verified.</InlineNotice>}
      {!canVerify && !verified && <InlineNotice tone="danger">This verification link is invalid or missing.</InlineNotice>}
    </AuthPanel>
  );
}
