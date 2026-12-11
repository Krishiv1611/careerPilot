import { useState } from 'react';
import { Badge, Button, Card, DiffView, Field, Input } from '../../components/ui/index.js';
import { Collapse } from '../../motion/Collapse.jsx';

export function ChangeItem({ change, decision, busy, onDecision, onClarify }) {
  const [answers, setAnswers] = useState({});
  const [revisiting, setRevisiting] = useState(false);
  const blocked = change.status === 'blocked';
  const questions = change.questions ?? [];
  const before = change.before_lines?.join('\n') ?? change.before ?? '';
  const after = change.after_lines?.join('\n') ?? change.after ?? '';
  const complete = questions.length > 0 && questions.every((question) => answers[question]?.trim());
  const show = !decision || revisiting;

  function choose(value) {
    onDecision?.(change.id, value);
    setRevisiting(false);
  }

  return (
    <Card as="article" className="grid gap-3">
      {decision && !revisiting && (
        <div className="flex items-center justify-between gap-2">
          <span className="text-callout">{decision === 'accepted' ? 'Accepted change' : 'Rejected change'}</span>
          <Button variant="ghost" size="sm" onClick={() => setRevisiting(true)}>Change decision</Button>
        </div>
      )}
      <Collapse open={show}>
        <div className="grid gap-3">
          {blocked && <Badge tone="warning">Needs clarification</Badge>}
          <DiffView before={before} after={after} />
          {change.reason && <p className="text-footnote text-fg-secondary">{change.reason}</p>}
          {change.jd_requirements?.length > 0 && <p className="text-footnote text-fg-secondary">Addresses: {change.jd_requirements.join(', ')}</p>}
          {change.source_bullet_ids?.length > 0 && <p className="text-footnote text-fg-secondary">Source: {change.source_bullet_ids.join(', ')}</p>}
          {change.flags?.map((flag, index) => (
            <p key={index} className="rounded-sm bg-warning-bg px-2 py-1 text-footnote text-warning">{typeof flag === 'string' ? flag : flag.detail ?? flag.message ?? flag.code}</p>
          ))}
          {blocked && questions.map((question) => (
            <Field label={question} key={question}>
              <Input value={answers[question] ?? ''} onChange={(event) => setAnswers((prior) => ({ ...prior, [question]: event.target.value }))} />
            </Field>
          ))}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={blocked || busy} onClick={() => choose('accepted')}>Accept</Button>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => choose('rejected')}>Reject</Button>
            {blocked && questions.length > 0 && (
              <Button
                size="sm" variant="ghost" disabled={busy || !complete}
                onClick={() => onClarify?.(`Revise this proposed wording using only the original resume and confirmed context: ${after}\n${questions.map((question) => `${question}: ${answers[question].trim()}`).join('\n')}`)}
              >
                Request revision
              </Button>
            )}
          </div>
        </div>
      </Collapse>
    </Card>
  );
}
