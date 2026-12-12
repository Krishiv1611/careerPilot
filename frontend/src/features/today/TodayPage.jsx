import { Link } from 'react-router-dom';
import { Button, InlineNotice, PageHeader, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getAllApplications, getToday } from '../../services/api.js';
import { NextStep } from './NextStep.jsx';
import { PipelineStats } from './PipelineStats.jsx';
import { UpcomingDates } from './UpcomingDates.jsx';

const calendarDate = new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long' });

export function TodayPage() {
  const today = useResource(getToday);
  const pipeline = useResource(getAllApplications);

  return (
    <div className="grid gap-12">
      <PageHeader title="Today" eyebrow={calendarDate.format(new Date())}
        actions={<Button asChild variant="secondary"><Link to="/review">Weekly review</Link></Button>} />
      {today.loading && (
        <div role="status" aria-label="Loading Today" className="grid gap-4">
          <Skeleton className="h-24" />
          <Skeleton />
        </div>
      )}
      {today.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={today.reload}>Retry</Button>}>Could not load Today.</InlineNotice>}
      {today.data && (
        <>
          <NextStep action={today.data.action} />
          <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[7fr_5fr]">
            <UpcomingDates dates={today.data.schedule ?? []} />
            {pipeline.loading && <Skeleton />}
            {pipeline.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={pipeline.reload}>Retry</Button>}>Could not load the application pipeline.</InlineNotice>}
            {pipeline.data && <PipelineStats applications={pipeline.data} />}
          </div>
        </>
      )}
    </div>
  );
}
