import { cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { getToday } from '../../services/api.js';
import { TodayPage } from './TodayPage.jsx';

vi.mock('../../services/api.js', () => ({ getToday: vi.fn() }));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);

function mount() {
  render(<MemoryRouter><MotionProvider><TodayPage /></MotionProvider></MemoryRouter>);
}

const item = (kind, title, label, href) => ({ kind, title, reason: `Because of ${title}`, action: { label, href } });

it('renders the ranked queue in order with real links and flags overdue dates', async () => {
  getToday.mockResolvedValue({
    queue: [
      item('follow_up', 'Follow up: Backend Intern at Acme', 'Open application', '/applications?application=1'),
      item('prepare_interview', 'Prepare for Analyst at Beta', 'Open application', '/applications?application=2'),
    ],
    upcoming: [{ id: '01', title: 'Backend Intern', label: 'Follow-up', date: '2020-01-01', path: '/applications?application=1' }],
    fresh_count: 0, pipeline: { Applied: 2 }, review_ready: false,
  });
  mount();
  const queue = await screen.findByRole('list', { name: 'Today’s queue' });
  const rows = within(queue).getAllByRole('listitem');
  expect(rows).toHaveLength(2);
  expect(rows[0].textContent).toMatch(/Follow up: Backend Intern/);
  expect(within(rows[0]).getByRole('link', { name: 'Open application' }).getAttribute('href')).toBe('/applications?application=1');
  expect(screen.getByText('Overdue')).not.toBeNull();
  expect(screen.getByRole('link', { name: /Applied/ }).getAttribute('href')).toBe('/applications?status=Applied');
});

it('shows a loading status, the onboarding item and an empty pipeline', async () => {
  getToday.mockResolvedValue({
    queue: [item('onboarding', 'Set up your workspace', 'Get started', '/welcome')],
    upcoming: [], fresh_count: 0, pipeline: {}, review_ready: false,
  });
  mount();
  expect(screen.getByRole('status', { name: 'Loading Today' })).not.toBeNull();
  expect((await screen.findByRole('link', { name: 'Get started' })).getAttribute('href')).toBe('/welcome');
  expect(screen.getByText('No applications yet')).not.toBeNull();
});

it('marks the weekly review as ready when last week has activity', async () => {
  getToday.mockResolvedValue({ queue: [], upcoming: [], fresh_count: 0, pipeline: {}, review_ready: true });
  mount();
  expect((await screen.findByRole('link', { name: /Weekly review/ })).textContent).toMatch(/Ready/);
});

it('shows a recovery notice when Today cannot be loaded', async () => {
  getToday.mockRejectedValue(new Error('unavailable'));
  mount();
  expect((await screen.findByRole('alert')).textContent).toMatch(/could not load/i);
});
