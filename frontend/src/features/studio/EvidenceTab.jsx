import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { buildEvidenceApprovalPayload, initialEvidenceDraft } from '../../app/github-evidence.js';
import { Badge, Button, Card, Field, InlineNotice, Input, Section, Skeleton, Textarea } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { approveGitHubEvidence, findGitHubEvidence, getGitHubRepositories, getGitHubStatus } from '../../services/api.js';

function EvidenceProject({ project, onApprove }) {
  const [draft, setDraft] = useState(() => initialEvidenceDraft(project));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key, value) => setDraft((previous) => ({ ...previous, [key]: value }));

  async function submit(event) {
    event.preventDefault();
    const payload = buildEvidenceApprovalPayload(draft);
    if (!payload.contribution || !payload.wording || !payload.confirmed) return;
    setBusy(true);
    setError('');
    try {
      const result = await approveGitHubEvidence(project.evidence_id, payload);
      onApprove(result.version);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not add the confirmed evidence.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card as="article" className="grid gap-3">
      <h3 className="text-title-3">{project.name ?? project.repository}</h3>
      {project.url && <a className="w-fit text-callout text-accent hover:underline" href={project.url} rel="noreferrer" target="_blank">Open repository</a>}
      {project.reason && <p className="text-footnote text-fg-secondary">{project.reason}</p>}
      <Badge>Contribution confirmation required</Badge>
      <form onSubmit={submit} className="grid gap-3">
        {project.matching_skills?.length > 0 && (
          <fieldset className="grid gap-1 text-callout">
            <legend className="mb-2 font-medium">Skills supported by your work</legend>
            {project.matching_skills.map((skill) => (
              <label className="flex items-center gap-2" key={skill}>
                <input
                  type="checkbox"
                  checked={draft.selectedSkills.includes(skill)}
                  onChange={(event) => update('selectedSkills', event.target.checked ? [...draft.selectedSkills, skill] : draft.selectedSkills.filter((item) => item !== skill))}
                />
                {skill}
              </label>
            ))}
          </fieldset>
        )}
        <Field label="What you contributed" required><Textarea rows={2} value={draft.contribution} onChange={(event) => update('contribution', event.target.value)} /></Field>
        <Field label="Resume wording" required><Textarea rows={2} value={draft.wording} onChange={(event) => update('wording', event.target.value)} /></Field>
        <Field label="Outcome"><Input value={draft.outcome} onChange={(event) => update('outcome', event.target.value)} /></Field>
        <label className="flex items-start gap-2 text-callout"><input type="checkbox" checked={draft.confirmed} onChange={(event) => update('confirmed', event.target.checked)} />I confirm this describes my own contribution.</label>
        {error && <InlineNotice tone="danger">{error}</InlineNotice>}
        <Button className="justify-self-start" type="submit" loading={busy} disabled={!draft.confirmed || !draft.contribution.trim() || !draft.wording.trim()}>Add to a new draft</Button>
      </form>
    </Card>
  );
}

export function EvidenceTab({ version, onApprove }) {
  const status = useResource(getGitHubStatus);
  const repositories = useResource(status.data?.connected ? getGitHubRepositories : null);
  const [names, setNames] = useState([]);
  const [projects, setProjects] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function find() {
    setBusy(true);
    setError('');
    try {
      const result = await findGitHubEvidence(version.id, names);
      setProjects(result.projects ?? []);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not retrieve repository evidence.'));
    } finally {
      setBusy(false);
    }
  }

  if (status.loading) return <Skeleton />;
  if (status.error) return <InlineNotice tone="danger">Could not check the GitHub connection.</InlineNotice>;
  if (!status.data?.connected) return (
    <InlineNotice action={<Button size="sm" variant="link" asChild><Link to="/settings">Open Settings</Link></Button>}>
      Connect GitHub to inspect selected repositories.
    </InlineNotice>
  );
  if (!version) return <InlineNotice>Analyze a role before checking project evidence.</InlineNotice>;

  return (
    <Section title="Repository evidence" description="Choose up to five repositories. You will confirm your own contribution before using it.">
      {repositories.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={repositories.reload}>Retry</Button>}>Could not load repositories.</InlineNotice>}
      {repositories.loading && <Skeleton />}
      {repositories.data?.length === 0 && <p className="text-callout text-fg-secondary">No repositories are available through your installation.</p>}
      {repositories.data?.length > 0 && (
        <ul className="grid max-h-60 gap-2 overflow-auto rounded-lg border border-line bg-surface p-3">
          {repositories.data.map((repo) => (
            <li key={repo.full_name}>
              <label className="flex items-center gap-2 break-all text-callout">
                <input type="checkbox" checked={names.includes(repo.full_name)} disabled={names.length >= 5 && !names.includes(repo.full_name)}
                  onChange={(event) => setNames((previous) => event.target.checked ? [...previous, repo.full_name] : previous.filter((name) => name !== repo.full_name))} />
                {repo.full_name}
              </label>
            </li>
          ))}
        </ul>
      )}
      <Button variant="secondary" className="justify-self-start" disabled={!names.length} loading={busy} onClick={find}>Find evidence</Button>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {projects?.length === 0 && <p className="text-callout text-fg-secondary">No matching evidence was found in the selected repositories.</p>}
      {projects?.map((project) => <EvidenceProject key={project.evidence_id} project={project} onApprove={onApprove} />)}
    </Section>
  );
}
