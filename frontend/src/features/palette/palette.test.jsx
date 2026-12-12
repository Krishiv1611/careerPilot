import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { getAllApplications, getSavedJobs } from '../../services/api.js';
import { GrowthRedirect } from '../growth/GrowthRedirect.jsx';
import { CommandPalette } from './CommandPalette.jsx';

// jsdom lacks the layout APIs cmdk calls.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
Element.prototype.scrollIntoView ??= function scrollIntoView() {};

vi.mock('../../services/api.js', () => ({ getAllApplications: vi.fn(), getSavedJobs: vi.fn() }));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

beforeEach(() => {
  vi.resetAllMocks();
  getAllApplications.mockResolvedValue([{ id: 'a1', status: 'Applied', job: { title: 'Data Analyst', company: 'Acme' } }]);
  getSavedJobs.mockResolvedValue([{ id: 'j1', title: 'Platform Intern', company: 'Beta' }]);
});
afterEach(cleanup);

function Location() {
  const { pathname, search, hash } = useLocation();
  return <output aria-label="Location">{pathname + search + hash}</output>;
}

function mount(path = '/dashboard') {
  render(
    <MemoryRouter initialEntries={[path]}>
      <CommandPalette />
      <Routes>
        <Route path="/growth" element={<GrowthRedirect />} />
        <Route path="*" element={<Location />} />
      </Routes>
    </MemoryRouter>,
  );
}

it('opens with Ctrl+K, filters as you type, and navigates on Enter', async () => {
  mount();
  expect(screen.queryByRole('dialog')).toBeNull();
  fireEvent.keyDown(document, { key: 'k', ctrlKey: true });
  const dialog = await screen.findByRole('dialog', { name: 'Command palette' });
  const input = within(dialog).getByRole('combobox');
  fireEvent.change(input, { target: { value: 'appl' } });
  const options = within(dialog).getAllByRole('option');
  expect(options[0].textContent).toMatch(/^Applications/);
  expect(within(dialog).queryByRole('option', { name: /^Jobs$/ })).toBeNull();
  fireEvent.keyDown(input, { key: 'Enter' });
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(screen.getByLabelText('Location').textContent).toBe('/applications');
});

it('opens with Meta+K, lists recent applications and saved jobs, and closes on Escape', async () => {
  mount();
  fireEvent.keyDown(document, { key: 'k', metaKey: true });
  const dialog = await screen.findByRole('dialog', { name: 'Command palette' });
  expect(await within(dialog).findByRole('option', { name: /Data Analyst at Acme/ })).not.toBeNull();
  expect(within(dialog).getByRole('option', { name: /Platform Intern at Beta/ })).not.toBeNull();
  expect(within(dialog).getByRole('option', { name: /Capture from URL/ })).not.toBeNull();
  fireEvent.keyDown(within(dialog).getByRole('combobox'), { key: 'Escape' });
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
});

it('opens from the topbar trigger event and runs an application link', async () => {
  mount();
  window.dispatchEvent(new Event('careerpilot:open-palette'));
  const dialog = await screen.findByRole('dialog', { name: 'Command palette' });
  fireEvent.click(await within(dialog).findByRole('option', { name: /Data Analyst at Acme/ }));
  await waitFor(() => expect(screen.getByLabelText('Location').textContent).toBe('/applications?application=a1'));
});

it('redirects /growth to the Profile & Proof growth section and keeps the query', () => {
  mount('/growth?skill=docker');
  expect(screen.getByLabelText('Location').textContent).toBe('/profile?skill=docker#growth');
});
