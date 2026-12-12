import { Link } from 'react-router-dom';
import { Badge, Button, InlineNotice, PageHeader, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getToday } from '../../services/api.js';
import { PipelineStats } from './PipelineStats.jsx';
import { TodayQueue } from './TodayQueue.jsx';
import { UpcomingDates } from './UpcomingDates.jsx';

const calendarDate = new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long' });

export function TodayPage() {
  const today = useResource(getToday);

  return (
    <div className="grid gap-12">
      <PageHeader title="Today" eyebrow={calendarDate.format(new Date())}
        actions={(
          <Button asChild variant="secondary">
            <Link to="/review">Weekly review{today.data?.review_ready && <Badge tone="accent" className="ml-2">Ready</Badge>}</Link>
          </Button>
        )} />
      {today.loading && (
        <div role="status" aria-label="Loading Today" className="grid gap-4">
          <Skeleton className="h-24" />
          <Skeleton />
        </div>
      )}
      {today.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={today.reload}>Retry</Button>}>Could not load Today.</InlineNotice>}
      {today.data && (
        <>
          <TodayQueue items={today.data.queue} />
          <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[7fr_5fr]">
            <UpcomingDates dates={today.data.upcoming} />
            <PipelineStats counts={today.data.pipeline} />
          </div>
        </>
      )}
    </div>
  );
}
