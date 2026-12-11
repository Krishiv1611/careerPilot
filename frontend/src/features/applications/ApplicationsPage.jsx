import { useCallback, useState } from 'react';
import { BriefcaseBusiness } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import {
  AlertDialog, Button, Dialog, EmptyState, InlineNotice, LayoutTabs, List, ListRow, PageHeader, Sheet, Skeleton, toast,
} from '../../components/ui/index.js';
import { downloadBlob } from '../../lib/download.js';
import { useResource } from '../../lib/useResource.js';
import { downloadResumeVersion, getApplicationAutopsy } from '../../services/api.js';
import { ApplicationSheet } from './ApplicationSheet.jsx';
import { ApplicationsTable } from './ApplicationsTable.jsx';
import { Board } from './Board.jsx';
import { OutreachDrafts } from './OutreachDrafts.jsx';
import { PackDialog } from './PackDialog.jsx';
import { PracticeTopicsSheet } from './PracticeTopicsSheet.jsx';
import { useApplications } from './useApplications.js';

const viewTabs = [{ value: 'board', label: 'Board' }, { value: 'list', label: 'List' }];

function ReviewSheet({ application, onClose }) {
  const load = useCallback(() => getApplicationAutopsy(application.id), [application.id]);
  const { data, loading, error, reload } = useResource(load);
  return (
    <Sheet open onOpenChange={(open) => { if (!open) onClose(); }} title="Application review" description={application.job?.title}>
      {loading && <div role="status" aria-label="Loading application review"><Skeleton /></div>}
      {error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={reload}>Retry</Button>}>Could not load this review.</InlineNotice>}
      {data && (
        <div className="grid gap-4 text-body">
          {data.outcome_summary && <p className="font-medium">{data.outcome_summary}</p>}
          <p className="text-fg-secondary">{data.summary}</p>
          {data.application_notes && <p className="whitespace-pre-wrap">{data.application_notes}</p>}
          {data.gaps?.length > 0 && (
            <List>
              {data.gaps.map((gap) => (
                <ListRow
                  key={gap.skill} title={gap.skill} meta={gap.posting_excerpt}
                  trailing={gap.blueprint && <Link className="text-accent hover:underline" to={gap.blueprint.url}>View blueprint</Link>}
                />
              ))}
            </List>
          )}
        </div>
      )}
    </Sheet>
  );
}

async function download(application) {
  try {
    const blob = await downloadResumeVersion(application.resume_version_id);
    const extension = blob.type.includes('wordprocessingml.document') ? 'docx' : 'pdf';
    downloadBlob(blob, `submitted-resume.${extension}`);
  } catch (error) {
    toast.error(apiErrorMessage(error, 'Could not download the submitted resume.'));
  }
}

function ApplicationAction({ selection, onClose, remove }) {
  const { item, type } = selection;
  const onOpenChange = (open) => { if (!open) onClose(); };
  if (type === 'pack') return <PackDialog job={item.job} application={item} onClose={onClose} />;
  if (type === 'practice') return <PracticeTopicsSheet application={item} onClose={onClose} />;
  if (type === 'review') return <ReviewSheet application={item} onClose={onClose} />;
  if (type === 'outreach') return (
    <Dialog title="Outreach drafts" description={item.job?.title} open onOpenChange={onOpenChange}>
      <OutreachDrafts job={item.job} />
    </Dialog>
  );
  if (type === 'delete') return (
    <AlertDialog
      open
      onOpenChange={onOpenChange}
      title="Delete application"
      description={`Remove ${item.job?.title || 'this role'} from your application tracker?`}
      confirmLabel="Delete application"
      onConfirm={() => remove(item)}
    />
  );
  return null;
}

export function ApplicationsPage() {
  const { applications, statuses, transitions, loading, loadError, error, announcement, move, remove, replace, retry } = useApplications();
  const [view, setView] = useState('board');
  const [selection, setSelection] = useState(null);
  const [params, setParams] = useSearchParams();
  const detailId = params.get('application');
  const requestedStage = params.get('status');
  const stage = statuses.includes(requestedStage) ? requestedStage : null;
  const visibleApplications = stage ? applications.filter((application) => application.status === stage) : applications;
  const details = applications.find(({ id }) => id === detailId);
  const interviewCount = applications.filter(({ status }) => status === 'Interview').length;
  const offerCount = applications.filter(({ status }) => status === 'Offer').length;

  function action(type, application, target) {
    if (type === 'details') setParams((previous) => { previous.set('application', application.id); return previous; });
    else if (type === 'move') move(application, target);
    else if (type === 'download') download(application);
    else setSelection({ type, item: application });
  }

  return (
    <div className="grid min-w-0 grid-cols-1 gap-6">
      <PageHeader title="Applications" />
      {!loading && !loadError && applications.length > 0 && (
        <p className="text-footnote tabular-nums text-fg-secondary">{applications.length} {applications.length === 1 ? 'application' : 'applications'} · {interviewCount} interviewing · {offerCount} {offerCount === 1 ? 'offer' : 'offers'}</p>
      )}
      {loading && <div role="status" aria-label="Loading applications"><Skeleton className="h-40" /></div>}
      {loadError && <InlineNotice tone="danger" action={<Button variant="secondary" onClick={retry}>Retry</Button>}>{loadError}</InlineNotice>}
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      {stage && <Button variant="ghost" className="justify-self-start" onClick={() => setParams((previous) => {
        previous.delete('status');
        return previous;
      })}>Show all stages</Button>}
      {!loading && !loadError && (
        applications.length ? (
          <LayoutTabs aria-label="Application view" items={viewTabs} value={view} onValueChange={setView} variant="segmented">
            <div className="pt-4">
              {view === 'board'
                ? <Board applications={applications} statuses={statuses} transitions={transitions} onAction={action} initialStage={stage} stageFilter={stage} />
                : <ApplicationsTable applications={visibleApplications} onOpen={(item) => action('details', item)} />}
            </div>
          </LayoutTabs>
        ) : (
          <EmptyState
            icon={BriefcaseBusiness}
            title="No applications yet"
            description="Save a role to your tracker to plan your next step."
            action={<Button asChild><Link to="/jobs">Find jobs</Link></Button>}
          />
        )
      )}
      <p className="sr-only" aria-live="polite">{announcement}</p>
      {details && (
        <ApplicationSheet
          key={details.id}
          application={details}
          allowed={transitions[details.status] ?? []}
          onClose={() => setParams((previous) => { previous.delete('application'); return previous; }, { replace: true })}
          onAction={action}
          onUpdate={replace}
        />
      )}
      {selection && (
        <ApplicationAction key={`${selection.type}-${selection.item.id}`} selection={selection} remove={remove} onClose={() => setSelection(null)} />
      )}
    </div>
  );
}
