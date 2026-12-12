import { Link } from 'react-router-dom';
import { Button, Card, EmptyState } from '../../components/ui/index.js';
import { CheckCircle2 } from 'lucide-react';

const eyebrows = {
  follow_up: 'Follow-up due',
  prepare_interview: 'Interview soon',
  apply: 'Apply',
  review_fresh: 'Fresh roles',
  onboarding: 'Get started',
  resume_review: 'Resume draft',
  application_action: 'Your plan',
  find_jobs: 'Find roles',
  growth: 'Growth',
};

export function TodayQueue({ items }) {
  if (!items.length) {
    return <EmptyState icon={CheckCircle2} title="Nothing urgent today" description="No follow-ups, interviews or deadlines need you right now." />;
  }
  return (
    <ol aria-label="Today’s queue" className="grid gap-3">
      {items.map((item, index) => (
        <Card as="li" key={`${item.kind}-${item.action.href}`} padding={index === 0 ? 'lg' : 'md'}
          className="flex flex-wrap items-center justify-between gap-4">
          <div className="min-w-0">
            <p className="mb-1 text-caption text-fg-tertiary">{eyebrows[item.kind] ?? 'Next step'}</p>
            <h2 className={index === 0 ? 'text-title-3' : 'text-body-lg font-medium'}>{item.title}</h2>
            <p className="mt-1 max-w-prose text-body text-fg-secondary">{item.reason}</p>
          </div>
          <Button asChild variant={index === 0 ? 'primary' : 'secondary'}><Link to={item.action.href}>{item.action.label}</Link></Button>
        </Card>
      ))}
    </ol>
  );
}
