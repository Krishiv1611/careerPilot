import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { TargetsForm } from './TargetsForm.jsx';

afterEach(cleanup);

it('validates graduation year before sending updated targets', async () => {
  const user = userEvent.setup();
  const save = vi.fn(async () => ({}));
  render(<MotionProvider><TargetsForm profile={{ target_roles: ['Intern'] }} onSave={save} /></MotionProvider>);
  const field = screen.getByLabelText('Graduation year');
  await user.type(field, '2014');
  await user.click(screen.getByRole('button', { name: 'Save preferences' }));
  expect(screen.getByRole('alert').textContent).toMatch(/2015.*2035/);
  expect(save).not.toHaveBeenCalled();
  await user.clear(field);
  await user.type(field, '2028');
  await user.click(screen.getByRole('button', { name: 'Save preferences' }));
  expect(save).toHaveBeenCalledWith(expect.objectContaining({ graduation_year: 2028, target_roles: ['Intern'] }));
});
