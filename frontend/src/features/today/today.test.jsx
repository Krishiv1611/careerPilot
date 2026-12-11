import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { getAllApplications, getToday } from '../../services/api.js';
import { TodayPage } from './TodayPage.jsx';

vi.mock('../../services/api.js', () => ({ getAllApplications: vi.fn(), getToday: vi.fn() }));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

beforeEach(() => {
  vi.resetAllMocks();
  getAllApplications.mockResolvedValue([]);
});
afterEach(cleanup);

function mount() {
  render(<MemoryRouter><MotionProvider><TodayPage /></MotionProvider></MemoryRouter>);
}

it('uses the recommendation and flags an overdue date from the API', async () => {
  getToday.mockResolvedValue({
    action: { title: 'Follow up', description: 'Check the deadline.', action: 'Open application', path: '/applications?application=1' },
    counts: { applications: 1 },
    schedule: [{ id: '01', title: 'Backend Intern', label: 'Deadline', date: '2020-01-01', path: '/applications?application=1' }],
  });
  getAllApplications.mockResolvedValue([{ id: '1', status: 'Applied' }]);
  mount();
  expect((await screen.findByRole('link', { name: 'Open application' })).getAttribute('href')).toBe('/applications?application=1');
  expect(screen.getByText('Overdue')).not.toBeNull();
  expect((await screen.findByRole('link', { name: /Applied/ })).getAttribute('href')).toBe('/applications?status=Applied');
});

it('shows a loading status and a real empty tracker action', async () => {
  getToday.mockResolvedValue({ counts: { applications: 0 }, schedule: [] });
  mount();
  expect(screen.getByRole('status', { name: 'Loading Today' })).not.toBeNull();
  expect((await screen.findByRole('link', { name: 'Find jobs' })).getAttribute('href')).toBe('/jobs');
});

it('shows a recovery notice when Today cannot be loaded', async () => {
  getToday.mockRejectedValue(new Error('unavailable'));
  mount();
  expect((await screen.findByRole('alert')).textContent).toMatch(/could not load/i);
});
