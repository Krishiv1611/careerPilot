import { useCallback } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, CopyButton, Dialog, InlineNotice, LayoutTabs, ProvenanceBadge, Skeleton } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { downloadBlob } from '../../lib/download.js';
import { useResource } from '../../lib/useResource.js';
import { getAllResumes, getApplicationPack, getResumeVersions } from '../../services/api.js';
import { useState } from 'react';
import { OutreachDrafts } from './OutreachDrafts.jsx';

const tabs = [
  { value: 'letter', label: 'Cover letter' },
  { value: 'outreach', label: 'Outreach' },
  { value: 'screening', label: 'Screening' },
];

export function PackDialog({ job, application, onClose }) {
  const { user } = useAuth();
  const [tab, setTab] = useState('letter');
  const resumeId = application?.resume_id;
  const versionId = application?.resume_version_id;
  const load = useCallback(async () => {
    const [resumes, versions] = await Promise.all([getAllResumes(), versionId ? getResumeVersions(resumeId) : []]);
    const resume = resumeId ? resumes.find(({ id }) => id === resumeId) : resumes[0];
    const version = versions.find(({ id }) => id === versionId);
    if (versionId && !version?.content) throw new Error('The linked resume version is unavailable.');
    const text = version?.content ?? resume?.raw_text ?? '';
    return getApplicationPack({
      candidate_name: user?.full_name || text.split('\n')[0].trim() || 'Candidate',
      resume_text: text,
      job_title: job.title,
      company: job.company,
      job_description: job.description || '',
    });
  }, [job, resumeId, user?.full_name, versionId]);
  const { data, error, loading, reload } = useResource(load);

  return (
    <Dialog open size="lg" onOpenChange={(open) => { if (!open) onClose(); }} title="Application pack" description={`${job.title} at ${job.company}`}>
      {loading && <div role="status" aria-label="Preparing the application pack"><Skeleton /></div>}
      {error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={reload}>Retry</Button>}>{apiErrorMessage(error, error.message || 'Could not prepare the application pack.')}</InlineNotice>}
      {data && (
        <div className="grid gap-4">
          <ProvenanceBadge provenance={data.provenance} />
          <LayoutTabs aria-label="Application pack sections" value={tab} onValueChange={setTab} items={tabs}>
            <div className="grid gap-4 pt-4">
              {tab === 'letter' && (
                <>
                  <h3 className="text-title-3">Cover letter template</h3>
                  <p className="max-w-prose whitespace-pre-wrap text-body text-fg">{data.cover_letter_text}</p>
                  <div className="flex flex-wrap gap-2">
                    <CopyButton value={data.cover_letter_text} label="Copy cover letter" />
                    <Button variant="secondary" onClick={() => downloadBlob(new Blob([data.cover_letter_text], { type: 'text/plain;charset=utf-8' }), 'cover-letter.txt')}>Download text</Button>
                  </div>
                </>
              )}
              {tab === 'outreach' && <OutreachDrafts pack={data} />}
              {tab === 'screening' && (
                <ul className="grid gap-4">
                  {(data.screening_guidance ?? []).map(({ question, how_to_answer: guidance }) => (
                    <li key={question} className="grid gap-2 border-b border-line pb-4">
                      <p className="text-callout font-medium">{question}</p>
                      <p className="text-callout text-fg-secondary">{guidance}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </LayoutTabs>
        </div>
      )}
    </Dialog>
  );
}
