import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Card, Field, FileDrop, InlineNotice, Input, Textarea } from '../../components/ui/index.js';
import { importLinkedInProfile, savePlatformAccount, uploadResume } from '../../services/api.js';
import { SkillChips } from './SkillChips.jsx';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export function EvidenceStep({ skills, onSkills, onContinue }) {
  const [linkedIn, setLinkedIn] = useState('');
  const [github, setGithub] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [sources, setSources] = useState([]);

  async function read(source, load, pick) {
    setBusy(source);
    setError('');
    try {
      const found = pick(await load());
      onSkills((current) => [...new Set([...current, ...found])]);
      setSources((current) => [...new Set([...current, source])]);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not read that evidence. Try another source.'));
    } finally {
      setBusy('');
    }
  }

  return (
    <div className="grid gap-6">
      <p className="text-body text-fg-secondary">Add any one of these. CareerPilot only uses what you provide.</p>
      <Card className="grid gap-3">
        <h3 className="text-title-3">Resume</h3>
        <FileDrop accept=".pdf,.docx" maxSize={MAX_RESUME_BYTES} label="Upload a PDF or DOCX resume" disabled={Boolean(busy)}
          onFile={(file) => read('resume', () => uploadResume(file), (resume) => resume.extracted_skills ?? [])} />
      </Card>
      <Card as="form" className="grid gap-3" onSubmit={(event) => {
        event.preventDefault();
        read('linkedin', () => importLinkedInProfile(linkedIn), (profile) => profile.skills ?? []);
      }}>
        <h3 className="text-title-3">LinkedIn</h3>
        <Field label="LinkedIn profile text" hint="Paste the text of your profile or its PDF export.">
          <Textarea rows={3} value={linkedIn} onChange={(event) => setLinkedIn(event.target.value)} />
        </Field>
        <Button type="submit" variant="secondary" className="justify-self-start" disabled={!linkedIn.trim()} loading={busy === 'linkedin'}>Use LinkedIn text</Button>
      </Card>
      <Card as="form" className="grid gap-3" onSubmit={(event) => {
        event.preventDefault();
        read('github', () => savePlatformAccount('github', github.trim()), (account) => account.last_snapshot?.top_languages ?? []);
      }}>
        <h3 className="text-title-3">GitHub</h3>
        <Field label="GitHub username"><Input value={github} onChange={(event) => setGithub(event.target.value)} autoComplete="off" /></Field>
        <Button type="submit" variant="secondary" className="justify-self-start" disabled={!github.trim()} loading={busy === 'github'}>Use GitHub</Button>
      </Card>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {sources.length > 0 && (
        <section className="grid gap-2" aria-label="Skills found">
          <h3 className="text-callout font-medium">Skills found</h3>
          {skills.length ? <SkillChips skills={skills} onRemove={(skill) => onSkills((current) => current.filter((item) => item !== skill))} />
            : <p className="text-callout text-fg-secondary">No skills were recognized. You can still choose target roles yourself.</p>}
        </section>
      )}
      <Button className="justify-self-start" disabled={sources.length === 0} onClick={onContinue}>Continue</Button>
    </div>
  );
}
