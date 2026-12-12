import { useEffect, useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Card, FileDrop, InlineNotice, Skeleton } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';
import { downloadBlob } from '../../lib/download.js';
import {
  calendarSubscriptionUrl, createApplication, downloadResumeVersion, getAllResumes, getPreferences, reviewResumeVersion,
  saveJob, tailorResume, updateApplicationStatus, updatePreferences, uploadResume,
} from '../../services/api.js';
import { ChangeItem } from '../studio/ChangeItem.jsx';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

async function prepareDraft(job, resume) {
  await saveJob(job.id);
  return tailorResume({ resume_id: resume.id, job_id: job.id });
}

export function FirstApplicationStep({ job, onBack, onFinish }) {
  const [phase, setPhase] = useState('loading');
  const [resume, setResume] = useState(null);
  const [draft, setDraft] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [version, setVersion] = useState(null);
  const [application, setApplication] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!job) return undefined;
    let active = true;
    (async () => {
      try {
        const [latest] = await getAllResumes();
        if (!active) return;
        if (!latest) {
          setPhase('needs_resume');
          return;
        }
        setResume(latest);
        const created = await prepareDraft(job, latest);
        if (active) {
          setDraft(created);
          setPhase('review');
        }
      } catch (cause) {
        if (active) {
          setError(apiErrorMessage(cause, 'Could not tailor your resume for this role.'));
          setPhase('error');
        }
      }
    })();
    return () => { active = false; };
  }, [job]);

  async function run(work, fallback) {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch (cause) {
      setError(apiErrorMessage(cause, fallback));
    } finally {
      setBusy(false);
    }
  }

  const upload = (file) => run(async () => {
    const uploaded = await uploadResume(file);
    setResume(uploaded);
    setDraft(await prepareDraft(job, uploaded));
    setPhase('review');
  }, 'Could not use that resume.');

  const approve = () => run(async () => {
    const payload = { decisions: (draft.changes ?? []).map((change) => ({ change_id: change.id, status: decisions[change.id] ?? 'rejected' })) };
    const approved = await reviewResumeVersion(draft.id, payload);
    setVersion(approved);
    setApplication(await createApplication(job.id, resume.id, approved.id));
    setPhase('ready');
  }, 'Could not approve this resume.');

  const download = () => run(async () => {
    downloadBlob(await downloadResumeVersion(version.id), `${job.company} - ${job.title} resume.pdf`);
  }, 'Could not download the PDF.');

  const markApplied = () => run(async () => {
    setApplication(await updateApplicationStatus(application.id, { status: 'Applied' }));
    setPreferences(await getPreferences());
    setPhase('applied');
  }, 'Could not record the application.');

  const enableDigest = () => run(async () => setPreferences(await updatePreferences({ email_digest: true })), 'Could not update email preferences.');

  if (!job) {
    return (
      <div className="grid gap-4">
        <InlineNotice>Choose a role from your matches first.</InlineNotice>
        <Button variant="secondary" className="justify-self-start" onClick={onBack}>Back to matches</Button>
      </div>
    );
  }
  const heading = <p className="text-callout text-fg-secondary">{job.title} at {job.company}</p>;
  const notice = error && <InlineNotice tone="danger">{error}</InlineNotice>;

  if (phase === 'loading') {
    return <div role="status" aria-label="Tailoring your resume" className="grid gap-3">{heading}<Skeleton /><Skeleton /></div>;
  }
  if (phase === 'error') {
    return <div className="grid gap-4">{heading}{notice}<Button variant="secondary" className="justify-self-start" onClick={onBack}>Pick another role</Button></div>;
  }
  if (phase === 'needs_resume') {
    return (
      <div className="grid gap-4">
        {heading}
        <InlineNotice>Tailoring rewrites your own resume, so it needs one. Upload it to continue.</InlineNotice>
        <FileDrop accept=".pdf,.docx" maxSize={MAX_RESUME_BYTES} label="Upload a PDF or DOCX resume" disabled={busy} onFile={upload} />
        {notice}
      </div>
    );
  }
  if (phase === 'review') {
    const changes = draft.changes ?? [];
    return (
      <div className="grid gap-4">
        {heading}
        <p className="text-body text-fg-secondary">
          {changes.length ? 'Accept the changes you can stand behind. Anything you leave undecided is rejected.' : 'No changes were needed; your resume already covers this role.'}
        </p>
        {changes.map((change) => (
          <ChangeItem key={change.id} change={change} decision={decisions[change.id]} busy={busy}
            onDecision={(id, value) => setDecisions((current) => ({ ...current, [id]: value }))} />
        ))}
        {notice}
        <Button className="justify-self-start" loading={busy} onClick={approve}>Approve resume</Button>
      </div>
    );
  }
  if (phase === 'ready') {
    return (
      <div className="grid gap-4">
        {heading}
        <Card className="grid gap-3">
          <p className="text-body">Your tailored resume is approved and linked to a new application.</p>
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={download} loading={busy}>Download PDF</Button>
            {job.url && <Button asChild variant="secondary"><a href={job.url} target="_blank" rel="noreferrer">Open the employer posting</a></Button>}
          </div>
        </Card>
        <Card className="grid gap-3">
          <h3 className="text-title-3">Did you apply?</h3>
          <div className="flex flex-wrap gap-3">
            <Button onClick={markApplied} loading={busy}>Yes, I applied</Button>
            <Button variant="ghost" onClick={onFinish}>Not yet</Button>
          </div>
        </Card>
        {notice}
      </div>
    );
  }
  return (
    <div className="grid gap-4">
      {heading}
      <InlineNotice tone="success">
        Marked as applied. {application.follow_up_at && `Follow-up set for ${formatDate(application.follow_up_at)}.`}
      </InlineNotice>
      {preferences && (
        <Card className="grid gap-3">
          <h3 className="text-title-3">Stay on top of it</h3>
          <div className="flex flex-wrap gap-3">
            <Button asChild variant="secondary"><a href={calendarSubscriptionUrl(preferences.calendar_path)}>Subscribe to calendar</a></Button>
            {preferences.email_digest
              ? <p className="self-center text-callout text-fg-secondary">Email digest is on.</p>
              : <Button variant="secondary" onClick={enableDigest} loading={busy}>Email me new matches</Button>}
          </div>
        </Card>
      )}
      {notice}
      <Button className="justify-self-start" onClick={onFinish}>Finish</Button>
    </div>
  );
}
