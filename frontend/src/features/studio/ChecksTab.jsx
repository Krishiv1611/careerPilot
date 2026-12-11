import { Badge, Button, InlineNotice, List, ListRow, ProvenanceBadge, Skeleton } from '../../components/ui/index.js';
import { NumberTicker, ProgressRing } from '../../motion/index.js';

export function ChecksTab({ report, loading, error, onRetry }) {
  if (loading) return <div role="status" aria-label="Checking resume"><Skeleton /></div>;
  if (error) return <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={onRetry}>Retry</Button>}>Could not load the resume checks.</InlineNotice>;
  if (!report) return <InlineNotice>Analyze a role to see checks for this resume.</InlineNotice>;

  return (
    <div className="grid gap-4">
      <div className="flex items-center gap-3">
        <ProgressRing value={report.resume_check_score} label="Resume checklist score" />
        <div>
          <p className="text-title-2"><NumberTicker value={report.resume_check_score} trigger="mount" /></p>
          <p className="text-footnote text-fg-secondary">Resume checklist score</p>
        </div>
      </div>
      <ProvenanceBadge provenance={report.provenance} />
      <List>
        {(report.resume_checks ?? []).map((check) => (
          <ListRow key={check.id} title={check.label} meta={check.detail} trailing={<Badge tone={check.passed ? 'success' : 'warning'}>{check.passed ? 'Pass' : 'Review'}</Badge>} />
        ))}
      </List>
    </div>
  );
}
