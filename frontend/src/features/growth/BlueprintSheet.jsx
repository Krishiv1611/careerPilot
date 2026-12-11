import { useCallback, useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, CodeBlock, Field, InlineNotice, Input, Section, Sheet, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { completeGrowthPriority, getSkillBlueprint, verifyGitHubRepo } from '../../services/api.js';

export function BlueprintSheet({ skill, priority, expanded, onClose, onComplete }) {
  const key = skill ?? priority.skill_key ?? priority.skill;
  const load = useCallback(() => getSkillBlueprint(key), [key]);
  const blueprint = useResource(expanded && (!priority || priority.blueprint_available) ? load : null);
  const [url, setUrl] = useState('');
  const [elsewhere, setElsewhere] = useState(false);
  const [busy, setBusy] = useState('');
  const [feedback, setFeedback] = useState(null);
  const [error, setError] = useState('');

  async function inspect() {
    setBusy('check');
    setError('');
    try {
      setFeedback(await verifyGitHubRepo(url.trim(), key));
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not check the public repository.'));
    } finally {
      setBusy('');
    }
  }

  async function finish(event) {
    event.preventDefault();
    setBusy('save');
    setError('');
    try {
      const result = await completeGrowthPriority(priority.id, { evidence_url: url.trim() || null, external_confirmation: elsewhere });
      onComplete(result);
      onClose();
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not record completion.'));
    } finally {
      setBusy('');
    }
  }

  return (
    <Sheet open size="lg" title={blueprint.data?.title ?? priority?.skill ?? skill} description={priority?.next_action} onOpenChange={(open) => { if (!open) onClose(); }}>
      <div className="grid gap-8">
        {blueprint.loading && <Skeleton />}
        {blueprint.error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={blueprint.reload}>Retry</Button>}>Could not load this blueprint.</InlineNotice>}
        {blueprint.data && (
          <Section title="Project blueprint" description={blueprint.data.summary}>
            <ol className="list-decimal space-y-2 pl-5 text-callout">
              {(blueprint.data.steps ?? []).map((step) => <li key={step}>{step}</li>)}
            </ol>
            {blueprint.data.starter_snippet && <CodeBlock code={blueprint.data.starter_snippet} language="Starter code" />}
            {blueprint.data.suggested_bullet && <p className="text-callout text-fg-secondary">{blueprint.data.suggested_bullet}</p>}
          </Section>
        )}
        {priority && <Section title="Document your project" description={priority.completion_rule}>
          <form className="grid gap-3" onSubmit={finish}>
            <Field label="Link to your work"><Input type="url" value={url} onChange={(event) => { setUrl(event.target.value); setFeedback(null); }} /></Field>
            <label className="flex items-start gap-2 text-callout">
              <input type="checkbox" checked={elsewhere} onChange={(event) => setElsewhere(event.target.checked)} />
              I completed this work elsewhere.
            </label>
            {feedback && (
              <InlineNotice title={feedback.verified ? 'Checklist entries found' : 'Repository check'}>
                {(feedback.reasons ?? []).map((reason) => <p key={reason}>{reason}</p>)}
              </InlineNotice>
            )}
            {error && <InlineNotice tone="danger">{error}</InlineNotice>}
            <div className="flex flex-wrap gap-2">
              {priority.blueprint_available && <Button variant="secondary" disabled={Boolean(busy) || !url.trim()} loading={busy === 'check'} onClick={inspect}>Check repository</Button>}
              <Button type="submit" loading={busy === 'save'} disabled={Boolean(busy) || (!url.trim() && !elsewhere)}>Record completion</Button>
            </div>
          </form>
        </Section>}
      </div>
    </Sheet>
  );
}
