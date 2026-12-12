import { useState } from 'react';
import { ChevronRight, FileText, Mail, MessageSquare, ScanText } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Badge, Button, Field, Icon, InlineNotice, List, ListRow, Section, Select, Sheet, Skeleton } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';
import { useResource } from '../../lib/useResource.js';
import { completeFollowUp, getResumeVersions, linkApplicationResume, updateApplicationDetails } from '../../services/api.js';
import { PlanForm } from './PlanForm.jsx';
import { Timeline } from './Timeline.jsx';

function ResumeLink({ application, onUpdate }) {
  const [enabled, setEnabled] = useState(false);
  const [selected, setSelected] = useState(application.resume_version_id ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const versions = useResource(enabled ? getResumeVersions : null);
  const eligible = (versions.data ?? []).filter((version) => version.approval_status === 'approved'
    && (!version.job_id || version.job_id === application.job_id));

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      onUpdate(await linkApplicationResume(application.id, selected));
      setEnabled(false);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not link this resume version.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Resume version">
      {!enabled ? (
        <Button className="justify-self-start" variant="secondary" onClick={() => setEnabled(true)}>
          {application.resume_version_id ? 'Change linked resume' : 'Link an approved resume'}
        </Button>
      ) : (
        <form className="grid gap-3" onSubmit={save}>
          {versions.loading && <Skeleton className="h-9" />}
          {versions.error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={versions.reload}>Retry</Button>}>Could not load approved versions.</InlineNotice>}
          {versions.data && !eligible.length && <Button asChild variant="link" className="justify-self-start"><Link to="/profile/tailor">Approve a version in Resume Studio</Link></Button>}
          {eligible.length > 0 && (
            <Field label="Approved resume">
              <Select value={selected} onChange={(event) => setSelected(event.target.value)}>
                <option value="">Choose a version</option>
                {eligible.map((version, index) => (
                  <option key={version.id} value={version.id}>{formatDate(version.approved_at || version.created_at) || `Version ${index + 1}`}{version.id === application.resume_version_id ? ' (linked)' : ''}</option>
                ))}
              </Select>
            </Field>
          )}
          {error && <InlineNotice tone="danger">{error}</InlineNotice>}
          <div className="flex gap-2">
            {eligible.length > 0 && <Button type="submit" loading={busy} disabled={!eligible.some(({ id }) => id === selected) || selected === application.resume_version_id}>Link version</Button>}
            <Button variant="ghost" onClick={() => setEnabled(false)} disabled={busy}>Cancel</Button>
          </div>
        </form>
      )}
    </Section>
  );
}

const actions = [
  ['pack', 'Application pack', FileText],
  ['outreach', 'Outreach drafts', Mail],
  ['practice', 'Interview practice', MessageSquare],
  ['review', 'Review', ScanText],
];

export function ApplicationSheet({ application, allowed, onClose, onAction, onUpdate }) {
  const { job } = application;
  return (
    <Sheet open size="xl" onOpenChange={(open) => { if (!open) onClose(); }} title={job?.title || 'Application'} description={job?.company}>
      <div className="grid gap-12">
        <div className="grid gap-3">
          <Badge tone={application.status === 'Offer' ? 'success' : application.status === 'Rejected' ? 'danger' : 'neutral'}>{application.status}</Badge>
          {job?.url && (
            <a href={job.url} target="_blank" rel="noreferrer" className="w-fit text-callout text-accent hover:underline">Open original posting</a>
          )}
          {allowed.length > 0 && (
            <div className="flex flex-wrap gap-2" aria-label="Move application">
              {allowed.map((stage) => <Button key={stage} size="sm" variant="secondary" onClick={() => onAction('move', application, stage)}>{stage === application.status ? 'Add interview round' : `Move to ${stage}`}</Button>)}
            </div>
          )}
        </div>
        <PlanForm application={application} onSave={async (update) => onUpdate(await updateApplicationDetails(application.id, update))}
          onFollowUp={async (snooze) => {
            const updated = await completeFollowUp(application.id, snooze);
            onUpdate(updated);
            return updated;
          }} />
        <ResumeLink application={application} onUpdate={onUpdate} />
        <Section title="Prepare">
          <List>
            {actions.filter(([type]) => job || !['pack', 'outreach'].includes(type)).map(([type, title, glyph]) => (
              <ListRow key={type} title={title} leading={<Icon as={glyph} />} trailing={<Icon as={ChevronRight} />} onClick={() => onAction(type, application)} />
            ))}
          </List>
        </Section>
        <Timeline applicationId={application.id} eventCount={application.timeline?.length} />
        <div className="flex flex-wrap gap-2">
          {application.resume_version_id && <Button variant="secondary" onClick={() => onAction('download', application)}>Download submitted resume</Button>}
          <Button variant="link" onClick={() => onAction('delete', application)}>Delete application</Button>
        </div>
      </div>
    </Sheet>
  );
}
