import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { AlertDialog, Button, Field, InlineNotice, Input, Section } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { deleteAccount, sendVerificationEmail } from '../../services/api.js';

export function AccountSection() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [confirmation, setConfirmation] = useState('');
  const [verification, setVerification] = useState(null);
  const [busy, setBusy] = useState(false);
  const email = user?.email ?? '';
  const confirmed = Boolean(email) && confirmation.trim().toLowerCase() === email.toLowerCase();

  async function verify() {
    setBusy(true);
    try {
      await sendVerificationEmail();
      setVerification({ text: 'Check your inbox for the confirmation link if your address still needs verification.' });
    } catch (cause) {
      setVerification({ tone: 'danger', text: apiErrorMessage(cause, 'Could not request a confirmation link.') });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Account">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1 text-callout">
          {user?.full_name && <p className="font-medium">{user.full_name}</p>}
          <p className="break-all text-fg-secondary">{email}</p>
        </div>
        <Button variant="secondary" onClick={logout}>Sign out</Button>
      </div>
      <Button variant="ghost" className="justify-self-start" loading={busy} onClick={verify}>Send verification email</Button>
      {verification && <InlineNotice tone={verification.tone}>{verification.text}</InlineNotice>}
      <Button variant="link" className="justify-self-start text-danger hover:text-danger" onClick={() => { setConfirmation(''); setOpen(true); }}>Delete account</Button>
      {open && (
        <AlertDialog
          title="Delete CareerPilot account" description="This permanently removes your account and workspace data."
          open onOpenChange={setOpen} confirmLabel="Permanently delete account" confirmDisabled={!confirmed}
          onConfirm={async () => { await deleteAccount(confirmation.trim()); await logout(); }}
        >
          <Field label="Confirm email" hint={`Type ${email} to confirm.`} required>
            <Input type="email" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
          </Field>
        </AlertDialog>
      )}
    </Section>
  );
}
