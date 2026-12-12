import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import {
  Badge, Button, CopyButton, Dialog, Field, InlineNotice, Input, LayoutTabs, ProvenanceBadge, Skeleton, Textarea,
} from '../../components/ui/index.js';
import { downloadBlob } from '../../lib/download.js';
import { useResource } from '../../lib/useResource.js';
import { draftApplicationPack, exportApplicationPack, getApplicationPack, saveApplicationPack } from '../../services/api.js';
import { OutreachDrafts } from './OutreachDrafts.jsx';

const tabs = [
  { value: 'letter', label: 'Cover letter' },
  { value: 'outreach', label: 'Outreach' },
  { value: 'screening', label: 'Screening' },
];

function ClaimFlags({ flags = [] }) {
  return flags.length > 0 && (
    <InlineNotice tone="warning">
      <ul className="grid gap-1">
        {flags.map(({ kind, span, message }, index) => <li key={'flag-' + kind + '-' + span + '-' + index}>{message}</li>)}
      </ul>
    </InlineNotice>
  );
}

function ManualDraft({ pack, questions, save, close, busy }) {
  const [letter, setLetter] = useState(pack?.cover_letter ?? '');
  const [outreach, setOutreach] = useState(() => ({
    linkedin_note: pack?.outreach?.linkedin_note ?? '',
    email_subject: pack?.outreach?.email_subject ?? '',
    email_body: pack?.outreach?.email_body ?? '',
  }));
  const [screening, setScreening] = useState(pack?.screening?.map(({ question, answer }) => ({ question, answer }))
    ?? questions.map((question) => ({ question, answer: '' })));
  const bind = (field) => ({ value: outreach[field], onChange: (event) => {
    setOutreach((current) => ({ ...current, [field]: event.target.value }));
  } });

  return (
    <form className="grid gap-4" onSubmit={(event) => {
      event.preventDefault(); save({ cover_letter: letter, screening, outreach });
    }}>
      <Field label="Cover letter"><Textarea rows={8} maxLength={30000} value={letter} onChange={(event) => setLetter(event.target.value)} /></Field>
      {screening.map(({ question, answer }, index) => (
        <Field key={question + index} label={question}>
          <Textarea rows={3} maxLength={5000} value={answer} onChange={(event) => {
            setScreening((rows) => rows.map((row, position) => position === index ? { ...row, answer: event.target.value } : row));
          }} />
        </Field>
      ))}
      <Field label="LinkedIn note"><Textarea rows={3} maxLength={299} {...bind('linkedin_note')} /></Field>
      <Field label="Email subject"><Input maxLength={300} {...bind('email_subject')} /></Field>
      <Field label="Email body"><Textarea rows={5} maxLength={10000} {...bind('email_body')} /></Field>
      <div className="flex gap-2">
        <Button type="submit" loading={busy}>Save draft</Button>
        <Button type="button" variant="ghost" onClick={close}>Cancel</Button>
      </div>
    </form>
  );
}

export function PackDialog({ job, application, onClose, initialTab = 'letter' }) {
  const [tab, setTab] = useState(initialTab);
  const [newPack, setNewPack] = useState(null);
  const [screening, setScreening] = useState('');
  const [manual, setManual] = useState(false);
  const [busy, setBusy] = useState('');
  const [problem, setProblem] = useState('');
  const load = useCallback(async () => {
    try {
      return await getApplicationPack(application.id);
    } catch (error) {
      if (error?.response?.status === 404) return null;
      throw error;
    }
  }, [application.id]);
  const { data, error, loading, reload } = useResource(load);
  const pack = newPack ?? data;
  const frozen = Boolean(pack?.frozen_at);
  const editable = !frozen && ['Saved', 'Preparing'].includes(application.status);
  const ready = editable && Boolean(application.resume_version_id);
  const questions = screening.split('\n').map((line) => line.trim()).filter(Boolean);
  const validQuestions = questions.length <= 10 && questions.every((question) => question.length <= 1000);
  const snapshot = pack?.job_snapshot ?? job;

  async function run(kind, action) {
    setBusy(kind);
    setProblem('');
    try {
      setNewPack(await action());
      setManual(false);
    } catch (cause) {
      const code = cause?.response?.data?.detail?.code;
      setProblem(code === 'ai_unavailable' ? 'AI drafting is unavailable right now.' : apiErrorMessage(cause, 'Could not update the application pack.'));
    } finally {
      setBusy('');
    }
  }

  async function download(format) {
    setProblem('');
    try {
      const { blob, disposition } = await exportApplicationPack(application.id, format);
      downloadBlob(blob, format === 'pdf' ? 'cover-letter.pdf' : 'application-pack.zip', disposition);
    } catch (cause) {
      setProblem(apiErrorMessage(cause, 'Could not download this pack.'));
    }
  }

  return (
    <Dialog open size="lg" onOpenChange={(open) => { if (!open) onClose(); }} title="Application pack"
      description={snapshot ? [snapshot.title, snapshot.company].filter(Boolean).join(' · ') : undefined}>
      <div className="grid gap-4">
        {loading && <div role="status" aria-label="Loading the application pack"><Skeleton /></div>}
        {error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={reload}>Retry</Button>}>Could not load the application pack.</InlineNotice>}
        {problem && <InlineNotice tone="danger">{problem}</InlineNotice>}
        {frozen && <InlineNotice>Sent version · read only</InlineNotice>}
        {editable && !ready && <InlineNotice action={
          <Button asChild variant="link"><Link to={'/profile/tailor?job=' + encodeURIComponent(application.job_id)}>Open Resume Studio</Link></Button>
        }>Link an approved resume version to build a pack.</InlineNotice>}
        {ready && !manual && (
          <div className="grid gap-3">
            <Field label="Screening questions" hint="Optional. Add up to 10 questions, one per line." error={validQuestions ? undefined : 'Use at most 10 questions of up to 1,000 characters.'}>
              <Textarea rows={3} value={screening} onChange={(event) => setScreening(event.target.value)} />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button disabled={!validQuestions || Boolean(busy)} loading={busy === 'draft'}
                onClick={() => run('draft', () => draftApplicationPack(application.id, questions))}>Draft pack</Button>
              <Button variant="secondary" disabled={!validQuestions || Boolean(busy)} onClick={() => setManual(true)}>
                {pack ? 'Edit draft' : 'Write it yourself'}
              </Button>
            </div>
          </div>
        )}
        {manual && <ManualDraft pack={pack} questions={questions} busy={busy === 'save'}
          close={() => setManual(false)} save={(value) => run('save', () => saveApplicationPack(application.id, value))} />}
        {pack && !manual && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              {pack.provenance === 'manual' ? <Badge>Written by you</Badge> : <ProvenanceBadge provenance={pack.provenance} />}
              <Button variant="secondary" size="sm" onClick={() => download('pdf')}>Cover letter PDF</Button>
              <Button variant="secondary" size="sm" onClick={() => download('zip')}>Download pack ZIP</Button>
            </div>
            <LayoutTabs aria-label="Application pack sections" value={tab} onValueChange={setTab} items={tabs}>
              <div className="grid gap-4 pt-4">
                {tab === 'letter' && (
                  <>
                    {(pack.cover_letter || '').split('\n\n').filter(Boolean).map((paragraph, index) => (
                      <div className="grid gap-2" key={paragraph + index}>
                        <p className="max-w-prose whitespace-pre-wrap text-body">{paragraph}</p>
                        <ClaimFlags flags={pack.flags?.filter((flag) => flag.section === 'cover_letter' && flag.index === index)} />
                      </div>
                    ))}
                    {pack.cover_letter && <CopyButton className="justify-self-start" value={pack.cover_letter} label="Copy cover letter" />}
                  </>
                )}
                {tab === 'outreach' && <OutreachDrafts outreach={pack.outreach} />}
                {tab === 'screening' && (
                  <ul className="grid gap-4">
                    {(pack.screening ?? []).map(({ question, answer, flags }, index) => (
                      <li key={question + index} className="grid gap-2 border-b border-line pb-4">
                        <p className="font-medium">{question}</p>
                        {answer ? <p className="whitespace-pre-wrap">{answer}</p> : <p className="text-fg-secondary">No answer drafted.</p>}
                        <ClaimFlags flags={flags} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </LayoutTabs>
          </>
        )}
      </div>
    </Dialog>
  );
}
