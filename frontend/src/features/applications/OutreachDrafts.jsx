import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Card, CopyButton, Field, InlineNotice, Input, ProvenanceBadge } from '../../components/ui/index.js';
import { generateOutreach } from '../../services/api.js';

export function OutreachDrafts({ job, pack }) {
  const [recruiter, setRecruiter] = useState('');
  const [skills, setSkills] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function draft(event) {
    event.preventDefault();
    setError('');
    setLoading(true);
    try {
      setResult(await generateOutreach({
        job_title: job.title ?? '',
        company_name: job.company ?? '',
        recruiter_name: recruiter || null,
        key_skills: skills.split(',').map((skill) => skill.trim()).filter(Boolean),
      }));
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not prepare outreach drafts.'));
    } finally {
      setLoading(false);
    }
  }

  const email = pack?.cold_email_pitch ?? result?.cold_email;
  const drafts = [
    ['LinkedIn connection note', pack?.linkedin_connection_note ?? result?.linkedin_note],
    ['Recruiter note', pack?.outreach_note_300],
    ['Alumni note', pack?.alumni_casual_note ?? result?.alumni_note],
    ['Email draft', email && [email.subject, email.body].join('\n\n')],
    ['Follow-up note', result?.follow_up_note],
  ].filter(([, value]) => value);

  return (
    <div className="grid gap-4">
      {!pack && (
        <form className="grid gap-4" onSubmit={draft}>
          <Field label="Recruiter name"><Input value={recruiter} onChange={(event) => setRecruiter(event.target.value)} /></Field>
          <Field label="Relevant skills" hint="Separate skills with commas."><Input value={skills} onChange={(event) => setSkills(event.target.value)} /></Field>
          <Button type="submit" className="justify-self-start" loading={loading}>Prepare drafts</Button>
        </form>
      )}
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {!pack && result && <ProvenanceBadge provenance={result.provenance} />}
      {drafts.map(([label, value]) => (
        <Card key={label} className="grid gap-3">
          <h3 className="text-title-3">{label}</h3>
          <p className="whitespace-pre-wrap text-callout text-fg-secondary">{value}</p>
          <CopyButton value={value} className="justify-self-start" label={`Copy ${label.toLowerCase()}`} />
        </Card>
      ))}
    </div>
  );
}
