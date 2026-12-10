import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  Code2,
  Copy,
  Download,
  Eye,
  Github,
  KeyRound,
  Layers,
  Linkedin,
  Loader2,
  LogOut,
  Sparkles,
  Star,
  User,
} from 'lucide-react';

import { apiErrorMessage } from '../app/api-errors';
import { useAuth } from '../context/auth-context';
import {
  getAllApplications,
  getAllResumes,
  getCandidateProfile,
  getPlatformAccounts,
  getResumeVersions,
  getSavedJobs,
  importLinkedInProfile,
  refreshPlatformAccount,
  removePlatformAccount,
  savePlatformAccount,
} from '../services/api';
import {
  StudioBadge,
  StudioButton,
  StudioCard,
} from '../components/studio/StudioPrimitives';

const GITHUB_ERRORS = new Map([
  ['invalid_state', 'The GitHub connection request expired or came from another session.'],
  ['installation_not_authorized', 'GitHub did not confirm a CareerPilot installation on your personal account.'],
  ['authorization_required', 'Authorize the GitHub App to finish connecting.'],
  ['already_linked', 'This GitHub installation is already linked to another CareerPilot account.'],
]);

function ProfileLink({ account, busy, onRemove }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div>
        <p className="text-sm font-semibold">@{account.handle}</p>
        <p className="mt-1 text-xs text-muted-foreground">
          {account.verified_at ? 'Ownership verified' : 'Ownership unverified'} · Last synced {new Date(account.fetched_at).toLocaleString('en-IN')}
        </p>
      </div>
      <button type="button" disabled={busy} onClick={onRemove} className="text-xs font-semibold text-primary disabled:opacity-50">
        Remove profile
      </button>
    </div>
  );
}

const Settings = () => {
  const { user, logout } = useAuth();
  const [searchParams] = useSearchParams();
  const githubConnectionError = searchParams.get('github') === 'error'
    ? GITHUB_ERRORS.get(searchParams.get('reason')) || 'The GitHub connection could not be completed.'
    : null;

  // LeetCode state
  const [leetcodeUsername, setLeetcodeUsername] = useState('');
  const [leetcodeLoading, setLeetcodeLoading] = useState(false);
  const [leetcodeAccount, setLeetcodeAccount] = useState(null);
  const [leetcodeError, setLeetcodeError] = useState('');

  // GitHub state
  const [githubUsername, setGithubUsername] = useState('');
  const [githubLoading, setGithubLoading] = useState(false);
  const [githubAccount, setGithubAccount] = useState(null);
  const [githubError, setGithubError] = useState('');
  const leetcodeData = leetcodeAccount?.last_snapshot;
  const githubData = githubAccount?.last_snapshot;
  const leetcodeSubmitLabel = leetcodeUsername.trim() === leetcodeAccount?.handle ? 'Refresh profile' : 'Save profile';
  const githubSubmitLabel = githubUsername.trim().toLowerCase() === githubAccount?.handle ? 'Refresh profile' : 'Save profile';

  // LinkedIn state
  const [linkedinText, setLinkedinText] = useState('');
  const [linkedinLoading, setLinkedinLoading] = useState(false);
  const [linkedinData, setLinkedinData] = useState(null);
  const [linkedinError, setLinkedinError] = useState('');

  // Copy feedback
  const [copiedKey, setCopiedKey] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    getPlatformAccounts(controller.signal).then((accounts) => {
      if (controller.signal.aborted) return;
      const leetcode = accounts.find(({ provider }) => provider === 'leetcode');
      const github = accounts.find(({ provider }) => provider === 'github');
      if (leetcode) {
        setLeetcodeAccount((current) => current || leetcode);
        setLeetcodeUsername((current) => current || leetcode.handle);
      }
      if (github) {
        setGithubAccount((current) => current || github);
        setGithubUsername((current) => current || github.handle);
      }
    }, (error) => {
      if (!controller.signal.aborted) {
        const message = apiErrorMessage(error, 'Saved profiles could not be loaded.');
        setLeetcodeError(message);
        setGithubError(message);
      }
    });
    return () => controller.abort();
  }, []);

  const copyText = (text, key) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleFetchLeetCode = async (e) => {
    e.preventDefault();
    if (!leetcodeUsername.trim()) return;
    setLeetcodeLoading(true);
    setLeetcodeError('');
    try {
      const handle = leetcodeUsername.trim();
      const account = handle === leetcodeAccount?.handle
        ? await refreshPlatformAccount('leetcode')
        : await savePlatformAccount('leetcode', handle);
      setLeetcodeAccount(account);
      setLeetcodeUsername(account.handle);
    } catch (error) {
      setLeetcodeError(apiErrorMessage(error, 'LeetCode profile could not be saved.'));
    } finally {
      setLeetcodeLoading(false);
    }
  };

  const handleFetchGitHub = async (e) => {
    e.preventDefault();
    if (!githubUsername.trim()) return;
    setGithubLoading(true);
    setGithubError('');
    try {
      const handle = githubUsername.trim().toLowerCase();
      const account = handle === githubAccount?.handle
        ? await refreshPlatformAccount('github')
        : await savePlatformAccount('github', handle);
      setGithubAccount(account);
      setGithubUsername(account.handle);
    } catch (error) {
      setGithubError(apiErrorMessage(error, 'GitHub profile could not be saved.'));
    } finally {
      setGithubLoading(false);
    }
  };

  const unlinkProfile = async (provider) => {
    const leetcode = provider === 'leetcode';
    const setLoading = leetcode ? setLeetcodeLoading : setGithubLoading;
    const setError = leetcode ? setLeetcodeError : setGithubError;
    setLoading(true);
    setError('');
    try {
      await removePlatformAccount(provider);
      if (leetcode) {
        setLeetcodeAccount(null);
        setLeetcodeUsername('');
      } else {
        setGithubAccount(null);
        setGithubUsername('');
      }
    } catch (error) {
      setError(apiErrorMessage(error, 'Profile could not be removed.'));
    } finally {
      setLoading(false);
    }
  };

  const handleImportLinkedIn = async (e) => {
    e.preventDefault();
    if (!linkedinText.trim()) return;
    setLinkedinLoading(true);
    setLinkedinError('');
    try {
      const data = await importLinkedInProfile(linkedinText.trim());
      setLinkedinData(data);
    } catch {
      setLinkedinError('Failed to extract LinkedIn profile text.');
    } finally {
      setLinkedinLoading(false);
    }
  };

  const handleExportData = async () => {
    setExporting(true);
    setExportError('');
    try {
      const [profile, savedJobs, applications, resumes, versions] = await Promise.all([
        getCandidateProfile(), getSavedJobs(), getAllApplications(), getAllResumes(), getResumeVersions(),
      ]);
      const exportPayload = {
        exported_at: new Date().toISOString(),
        account: { email: user?.email, name: user?.full_name || user?.name },
        profile, saved_jobs: savedJobs, applications, resumes, resume_versions: versions,
      };
      const blob = new Blob([JSON.stringify(exportPayload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'careerpilot-workspace.json';
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setExportError('Could not export your workspace. Please try again.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8 pb-16">
      {/* Studio Header */}
      <header className="space-y-1.5">
        <h1 className="text-3xl font-bold tracking-[-0.04em] text-foreground sm:text-4xl">
          Settings
        </h1>
        <p className="max-w-2xl text-xs leading-relaxed text-muted-foreground">
          Look up public profiles, export your workspace, and manage your account.
        </p>
      </header>

      {githubConnectionError ? (
        <div role="alert" className="rounded-xl border border-border bg-card p-4 text-sm">
          <p>{githubConnectionError}</p>
          <Link to="/profile/tailor" className="mt-2 inline-block font-semibold text-primary">Return to Resume Studio</Link>
        </div>
      ) : null}

      {/* LeetCode Connector */}
      <StudioCard variant="default" className="p-6 border-border bg-card space-y-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-amber-50 p-2.5 text-amber-700 border border-amber-200">
            <Code2 className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-foreground">LeetCode public profile</h2>
              <StudioBadge variant="amber" size="xs">
                Public statistics
              </StudioBadge>
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Save public problem-solving statistics from a LeetCode profile.
            </p>
          </div>
        </div>

        <form onSubmit={handleFetchLeetCode} className="flex flex-col sm:flex-row gap-2 pt-1">
          <input
            type="text"
            placeholder="LeetCode username (e.g. neetcode)"
            value={leetcodeUsername}
            onChange={(e) => setLeetcodeUsername(e.target.value)}
            className="flex-1 rounded-xl border border-border bg-muted px-3.5 py-2 font-mono text-xs text-foreground placeholder:text-muted-foreground outline-none focus:border-amber-500 transition"
          />
          <StudioButton
            type="submit"
            variant="secondary"
            size="sm"
            loading={leetcodeLoading}
            disabled={leetcodeLoading || !leetcodeUsername.trim()}
          >
            {leetcodeLoading ? 'Loading…' : leetcodeSubmitLabel}
          </StudioButton>
        </form>

        {leetcodeError && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-700" />
            <span>{leetcodeError}</span>
          </div>
        )}

        {leetcodeData && (
          <div className="rounded-xl border border-border bg-muted p-4 space-y-3">
            <ProfileLink account={leetcodeAccount} busy={leetcodeLoading} onRemove={() => unlinkProfile('leetcode')} />
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-muted-foreground uppercase">
                  Total Solved
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {leetcodeData.total_solved}
                </p>
              </div>
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-emerald-700 uppercase">
                  Easy
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {leetcodeData.easy_solved}
                </p>
              </div>
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-amber-700 uppercase">
                  Medium
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {leetcodeData.medium_solved}
                </p>
              </div>
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-rose-700 uppercase">
                  Hard
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {leetcodeData.hard_solved}
                </p>
              </div>
            </div>

          </div>
        )}
      </StudioCard>

      {/* GitHub Connector */}
      <StudioCard variant="default" className="p-6 border-border bg-card space-y-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-accent p-2.5 text-primary border border-blue-200">
            <Github className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-foreground">GitHub public profile</h2>
              <StudioBadge variant="cyan" size="xs">
                Public repositories
              </StudioBadge>
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Save a public GitHub profile and view a sample of its repositories.
            </p>
          </div>
        </div>

        <form onSubmit={handleFetchGitHub} className="flex flex-col sm:flex-row gap-2 pt-1">
          <input
            type="text"
            placeholder="GitHub handle (e.g. torvalds)"
            value={githubUsername}
            onChange={(e) => setGithubUsername(e.target.value)}
            className="flex-1 rounded-xl border border-border bg-muted px-3.5 py-2 font-mono text-xs text-foreground placeholder:text-muted-foreground outline-none focus:border-primary transition"
          />
          <StudioButton
            type="submit"
            variant="secondary"
            size="sm"
            loading={githubLoading}
            disabled={githubLoading || !githubUsername.trim()}
          >
            {githubLoading ? 'Loading…' : githubSubmitLabel}
          </StudioButton>
        </form>

        {githubError && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-700" />
            <span>{githubError}</span>
          </div>
        )}

        {githubData && (
          <div className="rounded-xl border border-border bg-muted p-4 space-y-3">
            <ProfileLink account={githubAccount} busy={githubLoading} onRemove={() => unlinkProfile('github')} />
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-muted-foreground uppercase">
                  Public Repos
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {githubData.public_repos}
                </p>
              </div>
              <div className="rounded-lg bg-card p-3 border border-border">
                <span className="text-[10px] font-mono font-bold text-amber-700 uppercase flex items-center gap-1">
                  <Star className="h-3 w-3 fill-amber-400 text-amber-700" /> Stars in sample
                </span>
                <p className="mt-1 text-lg font-bold font-mono text-foreground">
                  {githubData.total_stars}
                </p>
              </div>
              <div className="rounded-lg bg-card p-3 border border-border col-span-2 sm:col-span-1">
                <span className="text-[10px] font-mono font-bold text-primary uppercase">
                  Languages in sample
                </span>
                <p className="mt-1 text-xs font-mono font-bold text-foreground truncate">
                  {githubData.top_languages.join(', ') || 'None in sample'}
                </p>
              </div>
            </div>

            <p className="text-xs text-muted-foreground">Sample of {githubData.sample_size} public repositories, excluding forks.</p>
            {githubData.bullet_point && (
              <div className="rounded-xl border border-border bg-muted p-3.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-bold text-primary flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5" />
                    Verified GitHub portfolio summary
                  </span>
                  <button
                    type="button"
                    onClick={() => copyText(githubData.bullet_point, 'github-bullet')}
                    className="inline-flex items-center gap-1 rounded-md border border-border bg-muted px-2.5 py-1 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                  >
                    {copiedKey === 'github-bullet' ? (
                      <>
                        <Check className="h-3 w-3 text-emerald-700" /> Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3 text-muted-foreground" /> Copy Bullet
                      </>
                    )}
                  </button>
                </div>
                <p className="text-xs font-mono leading-relaxed text-foreground">
                  {githubData.bullet_point}
                </p>
              </div>
            )}
          </div>
        )}
      </StudioCard>

      {/* LinkedIn Profile Import */}
      <StudioCard variant="default" className="p-6 border-border bg-card space-y-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-blue-50 p-2.5 text-blue-700 border border-blue-500/30">
            <Linkedin className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-foreground">LinkedIn Profile Text Import</h2>
              <StudioBadge variant="neutral" size="xs">
                Profile AST
              </StudioBadge>
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Paste text from exported profile or PDF to extract headline, education, and skills.
            </p>
          </div>
        </div>

        <form onSubmit={handleImportLinkedIn} className="space-y-3 pt-1">
          <textarea
            rows={3}
            placeholder="Paste text from LinkedIn profile or 'Save to PDF' export..."
            value={linkedinText}
            onChange={(e) => setLinkedinText(e.target.value)}
            className="w-full rounded-xl border border-border bg-muted p-3 font-mono text-xs text-foreground placeholder:text-muted-foreground outline-none focus:border-blue-500 transition"
          />
          <div className="flex justify-end">
            <StudioButton
              type="submit"
              variant="secondary"
              size="sm"
              loading={linkedinLoading}
              disabled={linkedinLoading || !linkedinText.trim()}
            >
              {linkedinLoading ? 'Extracting Profile...' : 'Extract LinkedIn Profile'}
            </StudioButton>
          </div>
        </form>

        {linkedinError && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-700" />
            <span>{linkedinError}</span>
          </div>
        )}

        {linkedinData && (
          <div className="rounded-xl border border-border bg-muted p-4 space-y-2.5 font-mono text-xs">
            {linkedinData.name && (
              <p className="text-foreground">
                <span className="font-bold text-primary">Name:</span> {linkedinData.name}
              </p>
            )}
            {linkedinData.headline && (
              <p className="text-foreground">
                <span className="font-bold text-primary">Headline:</span> {linkedinData.headline}
              </p>
            )}
            {linkedinData.education && (
              <p className="text-foreground">
                <span className="font-bold text-primary">Education:</span> {linkedinData.education}
              </p>
            )}
            {linkedinData.skills?.length > 0 && (
              <div className="pt-2">
                <p className="font-bold text-foreground">
                  Extracted Skills ({linkedinData.skills.length}):
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {linkedinData.skills.map((s) => (
                    <span
                      key={s}
                      className="rounded-lg border border-border bg-card px-2 py-0.5 text-[11px] font-semibold text-foreground"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </StudioCard>

      <StudioCard className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold">Export workspace data</h2>
            <p className="mt-1 text-sm text-muted-foreground">Download your profile, saved jobs, applications, and resume records as JSON.</p>
          </div>
          <StudioButton variant="secondary" icon={Download} loading={exporting} onClick={handleExportData}>Export JSON</StudioButton>
        </div>
        {exportError && <p className="mt-3 text-sm text-rose-700" role="alert">{exportError}</p>}
      </StudioCard>

      {/* Account Details & Credentials Deck */}
      <StudioCard variant="default" className="p-6 border-border bg-card space-y-5">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700 border border-emerald-200">
            <User className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-foreground">Account</h2>
              <StudioBadge variant="emerald" size="xs">
                Candidate
              </StudioBadge>
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Your CareerPilot sign-in details.
            </p>
          </div>
        </div>

        <dl className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-border bg-muted p-3.5">
            <dt className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
              Candidate Name
            </dt>
            <dd className="mt-1 text-sm font-bold text-foreground">
              {user?.full_name || 'Candidate'}
            </dd>
          </div>
          <div className="rounded-xl border border-border bg-muted p-3.5">
            <dt className="text-[10px] font-mono font-bold uppercase tracking-wider text-muted-foreground">
              Email Address
            </dt>
            <dd className="mt-1 text-sm font-bold text-foreground font-mono">{user?.email}</dd>
          </div>
        </dl>

        <div className="flex justify-end pt-2">
          <StudioButton
            variant="danger"
            size="sm"
            icon={LogOut}
            onClick={logout}
          >
            Sign out
          </StudioButton>
        </div>
      </StudioCard>
    </div>
  );
};

export default Settings;
