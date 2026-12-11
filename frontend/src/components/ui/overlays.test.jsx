import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { AlertDialog, Button, Dialog, DropdownMenu, LayoutTabs, Sheet, Tooltip } from './index.js';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function mount(children) {
  return render(<MotionProvider>{children}</MotionProvider>);
}

it('traps focus in a dialog, closes on Escape, and returns focus', async () => {
  const user = userEvent.setup();
  mount(
    <>
      <button type="button">Outside</button>
      <Dialog trigger={<Button>Open editor</Button>} title="Edit plan" description="Change your next action">
        <button type="button">First control</button>
        <button type="button">Last control</button>
      </Dialog>
    </>,
  );
  const trigger = screen.getByRole('button', { name: 'Open editor' });
  await user.click(trigger);
  const dialog = screen.getByRole('dialog', { name: 'Edit plan' });
  within(dialog).getByRole('button', { name: 'Last control' }).focus();
  await user.tab();
  expect(dialog.contains(document.activeElement)).toBe(true);
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  await waitFor(() => expect(document.activeElement).toBe(trigger));
});

it('gives a narrow-screen sheet a title and bottom placement', () => {
  vi.stubGlobal('matchMedia', vi.fn((query) => ({ matches: query.includes('767'), addEventListener() {}, removeEventListener() {} })));
  mount(<Sheet open title="Role details">Role description</Sheet>);
  const panel = screen.getByRole('dialog', { name: 'Role details' });
  expect(panel.getAttribute('data-side')).toBe('bottom');
  expect(document.getElementById(panel.getAttribute('aria-labelledby')).textContent).toBe('Role details');
});

it('opens the menu with a keyboard and selects an item', async () => {
  const user = userEvent.setup();
  const selected = vi.fn();
  mount(<DropdownMenu trigger={<Button>Actions</Button>} items={[{ label: 'Archive', onSelect: selected }]} />);
  screen.getByRole('button', { name: 'Actions' }).focus();
  await user.keyboard('{ArrowDown}');
  expect(screen.getByRole('menuitem', { name: 'Archive' })).not.toBeNull();
  await user.keyboard('{Enter}');
  expect(selected).toHaveBeenCalledTimes(1);
});

it('uses arrow keys to move between tabs and activate a panel', async () => {
  const user = userEvent.setup();
  function Demo() {
    const [value, setValue] = useState('results');
    return (
      <LayoutTabs aria-label="Jobs views" value={value} onValueChange={setValue} items={[
        { value: 'results', label: 'Results' }, { value: 'saved', label: 'Saved' },
      ]}>
        {value === 'saved' ? 'Saved jobs' : 'Search results'}
      </LayoutTabs>
    );
  }
  mount(<Demo />);
  screen.getByRole('tab', { name: 'Results' }).focus();
  await user.keyboard('{ArrowRight}');
  await waitFor(() => expect(screen.getByRole('tab', { name: 'Saved' }).getAttribute('aria-selected')).toBe('true'));
  expect(screen.getByRole('tabpanel').textContent).toBe('Saved jobs');
});

it('opens tooltips on focus', async () => {
  const user = userEvent.setup();
  mount(<Tooltip content="Save this job"><button type="button">Bookmark</button></Tooltip>);
  await user.tab();
  expect((await screen.findByRole('tooltip')).textContent).toBe('Save this job');
});

it('requires explicit confirmation before running a destructive action', async () => {
  const user = userEvent.setup();
  const confirm = vi.fn();
  mount(<AlertDialog title="Delete resume" description="This removes the file." trigger={<Button>Delete</Button>} confirmLabel="Delete permanently" onConfirm={confirm} />);
  await user.click(screen.getByRole('button', { name: 'Delete' }));
  expect(screen.getByRole('alertdialog', { name: 'Delete resume' })).not.toBeNull();
  expect(confirm).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull());
  expect(confirm).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: 'Delete' }));
  await user.click(screen.getByRole('button', { name: 'Delete permanently' }));
  expect(confirm).toHaveBeenCalledTimes(1);
});
