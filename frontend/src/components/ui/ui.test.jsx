import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Download } from 'lucide-react';
import { afterEach, expect, it } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { Badge, Button, DiffView, Field, FileDrop, IconButton, Input, ProvenanceBadge } from './index.js';

afterEach(cleanup);

function renderUi(children) {
  return render(<MotionProvider>{children}</MotionProvider>);
}

it('styles primary buttons and disables them while busy', () => {
  renderUi(<Button loading>Save changes</Button>);
  const button = screen.getByRole('button', { name: 'Save changes' });
  expect(button.classList.contains('bg-ink')).toBe(true);
  expect(button.classList.contains('text-on-ink')).toBe(true);
  expect(button.getAttribute('aria-busy')).toBe('true');
  expect(button.disabled).toBe(true);
});

it('renders a button-styled link without nesting a button', () => {
  renderUi(<Button asChild leadingIcon={Download}><a href="/jobs">Find jobs</a></Button>);
  expect(screen.getByRole('link', { name: 'Find jobs' }).getAttribute('href')).toBe('/jobs');
  expect(screen.queryByRole('button')).toBeNull();
});

it('labels icon-only actions and form controls', () => {
  renderUi(
    <>
      <IconButton label="Download resume" icon={Download} />
      <Field label="Email" hint="Your school address" error="Enter a valid address" required>
        <Input type="email" />
      </Field>
    </>,
  );
  expect(screen.getByRole('button', { name: 'Download resume' })).not.toBeNull();
  const input = screen.getByRole('textbox', { name: 'Email' });
  const describedBy = input.getAttribute('aria-describedby').split(' ').map((id) => document.getElementById(id).textContent);
  expect(describedBy).toEqual(['Your school address', 'Enter a valid address']);
  expect(input.getAttribute('aria-invalid')).toBe('true');
  expect(input.required).toBe(true);
});

it('keeps the file chooser in the tab order and explains an oversized file', async () => {
  const user = userEvent.setup();
  const files = [];
  renderUi(<FileDrop accept=".pdf" maxSize={4} onFile={(file) => files.push(file)} label="Upload resume" />);
  const chooser = screen.getByLabelText('Upload resume');
  await user.tab();
  expect(document.activeElement).toBe(chooser);
  await user.upload(chooser, new File(['12345'], 'resume.pdf', { type: 'application/pdf' }));
  expect(screen.getByRole('alert').textContent).toMatch(/too large/i);
  expect(files).toEqual([]);
  await user.upload(chooser, new File(['1234'], 'resume.pdf', { type: 'application/pdf' }));
  expect(files[0].name).toBe('resume.pdf');
});

it('marks replacements without hiding unaffected words', () => {
  const { container } = renderUi(<DiffView before="Built tests for Python" after="Built APIs for Python" />);
  expect(container.querySelector('del').textContent.trim()).toBe('tests');
  expect(container.querySelector('ins').textContent.trim()).toBe('APIs');
  expect(container.textContent.match(/for Python/g)).toHaveLength(1);
});

it('labels generated and template content and skips manual provenance', () => {
  const { container } = renderUi(
    <>
      <ProvenanceBadge provenance="llm:gemini" />
      <ProvenanceBadge provenance="template" />
      <ProvenanceBadge provenance="rule:checklist" />
      <span data-manual><ProvenanceBadge provenance="manual" /></span>
      <Badge tone="success">Evidence found</Badge>
    </>,
  );
  for (const text of ['Drafted by AI', 'Template', 'Rule-based', 'Evidence found']) expect(screen.getByText(text)).not.toBeNull();
  expect(container.querySelector('[data-manual]').childNodes).toHaveLength(0);
});
