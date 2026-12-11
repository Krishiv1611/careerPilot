import { useState } from 'react';
import { Button, Dialog, Field, Select, Textarea } from '../../components/ui/index.js';

export function TargetBar({ resumes, jobs, resumeId, jobId, description, onResume, onJob, onDescription, onAnalyze, onTailor, busy, aiUnavailable }) {
  const [paste, setPaste] = useState(false);
  const [draft, setDraft] = useState('');
  const canAnalyze = Boolean(resumeId && (jobId || description.trim()));

  return (
    <>
      <div className="flex flex-wrap items-end gap-3 rounded-lg border border-line bg-surface p-4">
        <Field label="Resume" className="min-w-0 grow basis-full grid-cols-1 sm:basis-48">
          <Select value={resumeId} disabled={Boolean(busy)} onChange={(event) => onResume(event.target.value)}>
            <option value="">Choose a resume</option>
            {resumes.map((resume) => <option key={resume.id} value={resume.id}>{resume.original_filename || resume.user_name || 'Resume'}</option>)}
          </Select>
        </Field>
        <Field label="Target job" className="min-w-0 grow basis-full grid-cols-1 sm:basis-48">
          <Select value={jobId} disabled={Boolean(busy)} onChange={(event) => onJob(event.target.value)}>
            <option value="">{description ? 'Pasted description' : 'Choose a job'}</option>
            {jobs.map((job) => <option key={job.id} value={job.id}>{job.title} · {job.company}</option>)}
          </Select>
        </Field>
        <Button variant="secondary" disabled={Boolean(busy)} onClick={() => { setDraft(description); setPaste(true); }}>Paste description</Button>
        <Button disabled={!canAnalyze || Boolean(busy)} loading={busy === 'analysis'} onClick={onAnalyze}>Analyze</Button>
        <Button variant="secondary" disabled={!resumeId || !jobId || aiUnavailable || Boolean(busy)} loading={busy === 'tailor'} onClick={onTailor}>Tailor with AI</Button>
      </div>
      {paste && (
        <Dialog open title="Paste a job description" onOpenChange={(open) => { if (!open) setPaste(false); }}>
          <form className="grid gap-4" onSubmit={(event) => { event.preventDefault(); onDescription(draft.trim()); setPaste(false); }}>
            <Field label="Job description" required><Textarea rows={7} value={draft} onChange={(event) => setDraft(event.target.value)} maxLength={50000} /></Field>
            <Button className="justify-self-start" type="submit" disabled={!draft.trim()}>Use description</Button>
          </form>
        </Dialog>
      )}
    </>
  );
}
