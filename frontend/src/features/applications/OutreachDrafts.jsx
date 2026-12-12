import { CopyButton } from '../../components/ui/index.js';

export function OutreachDrafts({ outreach }) {
  const drafts = [
    ['LinkedIn note', outreach?.linkedin_note],
    ['Email subject', outreach?.email_subject],
    ['Email body', outreach?.email_body],
  ].filter(([, value]) => value);
  if (drafts.length === 0) return <p className="text-callout text-fg-secondary">No outreach drafts yet.</p>;
  return (
    <div className="grid gap-4">
      {drafts.map(([label, value]) => (
        <div key={label} className="grid gap-2">
          <h3 className="text-callout font-medium">{label}</h3>
          <p className="whitespace-pre-wrap text-body">{value}</p>
          <CopyButton className="justify-self-start" value={value} label={'Copy ' + label.toLowerCase()} />
        </div>
      ))}
    </div>
  );
}
