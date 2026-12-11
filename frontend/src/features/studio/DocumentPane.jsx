import { useState } from 'react';
import { Button, Field, Input, Section, Textarea } from '../../components/ui/index.js';

export function DocumentPane({ version, resume, busy, onDraft, onEdit }) {
  const text = version?.content ?? resume?.raw_text ?? '';
  const [draft, setDraft] = useState(null);
  const [instruction, setInstruction] = useState('');
  const lines = text.split('\n');

  return (
    <Section
      title="Resume document"
      actions={version && draft === null && <Button variant="ghost" size="sm" onClick={() => setDraft(text)}>Edit document</Button>}
    >
      <div data-theme="light" className="grid min-w-0 gap-4 rounded-lg border border-line bg-surface p-4 text-fg sm:p-6">
        {draft !== null ? (
          <div className="grid gap-3">
            <Field label="Resume text"><Textarea rows={16} value={draft} onChange={(event) => setDraft(event.target.value)} /></Field>
            <div className="flex gap-2">
              <Button disabled={!draft.trim() || draft === text} loading={busy === 'draft'} onClick={async () => { if (await onDraft(draft)) setDraft(null); }}>Save draft</Button>
              <Button variant="ghost" onClick={() => setDraft(null)}>Cancel</Button>
            </div>
          </div>
        ) : (
          <div className="max-w-prose whitespace-pre-wrap break-words text-body-lg">
            {text ? lines.map((line, index) => (
              <p key={index} className="group min-h-4">
                {line}
                {version && /^\s*[-•]\s/.test(line) && (
                  <Button
                    variant="ghost" size="sm"
                    className="ml-2 opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
                    aria-label={`Polish bullet: ${line.trim()}`}
                    disabled={Boolean(busy)}
                    onClick={() => onEdit(`Polish this bullet without adding facts: ${line.trim()}`)}
                  >
                    Polish
                  </Button>
                )}
              </p>
            )) : <p>Choose a resume to see its text here.</p>}
          </div>
        )}
      </div>
      {version && (
        <form className="grid gap-2" onSubmit={async (event) => {
          event.preventDefault();
          if (await onEdit(instruction.trim())) setInstruction('');
        }}>
          <Field label="Ask for an edit" hint="Try moving a section before drafting new wording.">
            <Input value={instruction} maxLength={2000} onChange={(event) => setInstruction(event.target.value)} />
          </Field>
          <Button className="justify-self-start" type="submit" variant="secondary" disabled={!instruction.trim()} loading={busy === 'edit'}>Propose edit</Button>
        </form>
      )}
    </Section>
  );
}
