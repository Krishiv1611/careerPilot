import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Badge, Button, Card, CopyButton, Field, InlineNotice, Input, Section, Skeleton, Stat, Textarea } from '../../components/ui/index.js';
import { relativeDate } from '../../lib/dates.js';
import { useResource } from '../../lib/useResource.js';
import { Collapse } from '../../motion/Collapse.jsx';
import {
  connectGitHub, disconnectGitHub, getGitHubStatus, getPlatformAccounts, importLinkedInProfile, refreshPlatformAccount,
  removePlatformAccount, savePlatformAccount,
} from '../../services/api.js';
import { connectorError } from './connector-errors.js';

const providerLabels = { github: 'GitHub', leetcode: 'LeetCode' };
const oauthMessages = {
  invalid_state: 'The GitHub connection request expired. Start a new connection.',
  authorization_required: 'Authorize the GitHub App to finish connecting.',
  installation_not_authorized: 'GitHub did not confirm an installation on your personal account.',
  already_linked: 'This GitHub installation is already linked to another CareerPilot account.',
};

function PlatformRow({ provider, original }) {
  const label = providerLabels[provider];
  const [account, setAccount] = useState(original);
  const [handle, setHandle] = useState(original?.handle ?? '');
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const normalized = handle.trim().replace(/^@/, '');
  const same = provider === 'github' ? normalized.toLowerCase() === account?.handle : normalized === account?.handle;
  const snapshot = account?.last_snapshot;
  const metrics = provider === 'github'
    ? [['Public repositories', snapshot?.total_repos ?? snapshot?.public_repos], ['Stars in sampled repositories', snapshot?.total_stars]]
    : [['Problems solved', snapshot?.total_solved], ['Easy', snapshot?.easy_solved], ['Medium', snapshot?.medium_solved], ['Hard', snapshot?.hard_solved]];

  async function update(action) {
    setBusy(true);
    setError('');
    try {
      if (action === 'remove') {
        await removePlatformAccount(provider);
        setAccount(null);
        setHandle('');
      } else {
        const result = same ? await refreshPlatformAccount(provider) : await savePlatformAccount(provider, normalized);
        setAccount(result);
        setHandle(result.handle);
        setExpanded(true);
      }
    } catch (cause) {
      setError(connectorError(cause, label));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card as="article" className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="grid gap-1">
          <h3 className="text-title-3">{label}</h3>
          {account && <p className="text-footnote text-fg-secondary">@{account.handle}{account.fetched_at && ` · Last synced ${relativeDate(account.fetched_at)}`}</p>}
        </div>
        {account?.verified_at && <Badge tone="success">Ownership verified</Badge>}
      </div>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => { event.preventDefault(); if (normalized) update('save'); }}>
        <Field label={`${label} handle`} className="flex-1"><Input value={handle} onChange={(event) => setHandle(event.target.value)} /></Field>
        <Button type="submit" variant="secondary" loading={busy} disabled={!normalized}>{same ? 'Refresh profile' : 'Save profile'}</Button>
      </form>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {account && (
        <>
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" size="sm" aria-expanded={expanded} onClick={() => setExpanded((last) => !last)}>{expanded ? 'Hide profile details' : 'Show profile details'}</Button>
            <Button variant="ghost" size="sm" disabled={busy} onClick={() => update('remove')}>Remove profile</Button>
          </div>
          <Collapse open={expanded}>
            <div className="grid gap-3 border-t border-line pt-4">
              <div className="grid grid-cols-2 gap-3">
                {metrics.filter(([, value]) => Number.isFinite(value)).map(([name, value]) => <Stat key={name} label={name} value={value} />)}
              </div>
              {account.verified_at && snapshot?.bullet_point && (
                <>
                  <p className="text-footnote text-fg-secondary">Suggested resume bullet</p>
                  <p className="text-callout">{snapshot.bullet_point}</p>
                  <CopyButton className="justify-self-start" label="Copy suggested bullet" value={snapshot.bullet_point} />
                </>
              )}
            </div>
          </Collapse>
        </>
      )}
    </Card>
  );
}

function LinkedInRow() {
  const [text, setText] = useState('');
  const [profile, setProfile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      setProfile(await importLinkedInProfile(text));
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not read that profile text.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card as="article" className="grid gap-4">
      <h3 className="text-title-3">LinkedIn</h3>
      <form className="grid gap-3" onSubmit={submit}>
        <Field label="Profile text" hint="Paste text from an exported profile."><Textarea rows={3} value={text} onChange={(event) => setText(event.target.value)} /></Field>
        <Button className="justify-self-start" type="submit" variant="secondary" disabled={!text.trim()} loading={busy}>Read profile text</Button>
      </form>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {profile && (
        <div className="grid gap-2 border-t border-line pt-4 text-callout">
          {profile.name && <p className="font-medium">{profile.name}</p>}
          {profile.headline && <p>{profile.headline}</p>}
          {profile.education && <p className="text-fg-secondary">{profile.education}</p>}
          <div className="flex flex-wrap gap-2">{(profile.skills ?? []).map((skill) => <Badge key={skill}>{skill}</Badge>)}</div>
        </div>
      )}
    </Card>
  );
}

function GitHubInstallation() {
  const status = useResource(getGitHubStatus);
  const [query] = useSearchParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const callbackError = query.get('github') === 'error'
    ? oauthMessages[query.get('reason')] ?? 'The GitHub connection could not be completed.'
    : '';

  async function change() {
    setBusy(true);
    setError('');
    try {
      if (status.data.connected) {
        await disconnectGitHub();
        window.location.reload();
      } else {
        const result = await connectGitHub();
        window.location.assign(result.authorization_url);
      }
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not update the GitHub App connection.'));
      setBusy(false);
    }
  }

  return (
    <Card as="article" className="grid gap-3">
      <h3 className="text-title-3">GitHub App</h3>
      {status.loading && <Skeleton variant="text" />}
      {status.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={status.reload}>Retry</Button>}>Could not check the GitHub App connection.</InlineNotice>}
      {(error || callbackError) && <InlineNotice tone="danger">{error || callbackError}</InlineNotice>}
      {status.data && (
        <>
          <p className="text-callout text-fg-secondary">{status.data.connected ? `Connected as @${status.data.account_login}` : 'Connect a personal GitHub account to review repository evidence in Resume Studio.'}</p>
          {status.data.configured || status.data.connected ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" loading={busy} onClick={change}>{status.data.connected ? 'Disconnect GitHub App' : 'Connect GitHub App'}</Button>
              {status.data.connected && <Button asChild variant="link"><Link to="/profile/tailor">Open Resume Studio</Link></Button>}
            </div>
          ) : <p className="text-footnote text-fg-tertiary">The GitHub App is unavailable for this workspace.</p>}
        </>
      )}
    </Card>
  );
}

export function ConnectorsSection() {
  const accounts = useResource(getPlatformAccounts);
  return (
    <Section title="Connected profiles">
      {accounts.loading && <Skeleton />}
      {accounts.error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={accounts.reload}>Retry</Button>}>Could not load saved profiles.</InlineNotice>}
      {accounts.data && Object.keys(providerLabels).map((provider) => (
        <PlatformRow key={provider} provider={provider} original={accounts.data.find((account) => account.provider === provider)} />
      ))}
      <GitHubInstallation />
      <LinkedInRow />
    </Section>
  );
}
