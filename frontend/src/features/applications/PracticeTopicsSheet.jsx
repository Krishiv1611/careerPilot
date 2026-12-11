import { useCallback } from 'react';
import { Button, Card, InlineNotice, ProvenanceBadge, Sheet, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getApplicationPracticeTopics } from '../../services/api.js';

export function PracticeTopicsSheet({ application, onClose }) {
  const load = useCallback(() => getApplicationPracticeTopics(application.id), [application.id]);
  const { data, loading, error, reload } = useResource(load);
  return (
    <Sheet open onOpenChange={(open) => { if (!open) onClose(); }} title="Interview practice" description={application.job?.company}>
      {loading && <div role="status" aria-label="Loading practice topics"><Skeleton /></div>}
      {error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={reload}>Retry</Button>}>Could not load practice topics.</InlineNotice>}
      {data && (
        <div className="grid gap-4">
          <ProvenanceBadge provenance={data.provenance} />
          {data.topics.length === 0 && <p className="text-callout text-fg-secondary">No topics were found in the available resume and job description.</p>}
          {data.topics.map((topic) => (
            <Card key={topic.topic} as="article" className="grid gap-3">
              <h3 className="text-title-3">{topic.topic}</h3>
              <p className="text-callout">{topic.question}</p>
              {topic.resume_excerpt && <blockquote className="border-l border-line pl-3 text-footnote text-fg-secondary">{topic.resume_excerpt}</blockquote>}
              {topic.job_excerpt && <blockquote className="border-l border-line pl-3 text-footnote text-fg-secondary">{topic.job_excerpt}</blockquote>}
              <ul className="list-disc space-y-1 pl-4 text-footnote text-fg-secondary">
                {topic.answer_checklist.map((step) => <li key={step}>{step}</li>)}
              </ul>
            </Card>
          ))}
        </div>
      )}
    </Sheet>
  );
}
