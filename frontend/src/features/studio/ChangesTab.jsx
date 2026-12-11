import { Button, InlineNotice, ProvenanceBadge } from '../../components/ui/index.js';
import { NumberTicker } from '../../motion/NumberTicker.jsx';
import { ChangeItem } from './ChangeItem.jsx';
import { reviewProgress } from './resume-proposals.js';

export function ChangesTab({ version, decisions, busy, onDecision, onClarify, onApprove }) {
  if (!version) return <InlineNotice>Analyze a role to create a draft.</InlineNotice>;
  if (version.approval_status === 'approved') return <InlineNotice>This version is approved and ready to download.</InlineNotice>;

  const changes = version.changes ?? [];
  const { reviewed, total, complete } = reviewProgress(changes, decisions);
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ProvenanceBadge provenance={version.provenance} />
        <p className="text-footnote text-fg-secondary"><NumberTicker value={reviewed} trigger="mount" /> of {total} decided</p>
      </div>
      {changes.length ? changes.map((change) => (
        <ChangeItem key={change.id} change={change} busy={busy} decision={decisions[change.id]} onDecision={onDecision} onClarify={onClarify} />
      )) : <p className="text-callout text-fg-secondary">There are no proposed edits for this draft.</p>}
      <Button className="justify-self-start" variant={complete ? 'primary' : 'secondary'} disabled={!complete || busy} onClick={onApprove}>Approve version</Button>
    </div>
  );
}
