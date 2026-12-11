import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { AuthContext } from '../../context/auth-context.js';
import { MotionProvider } from '../../motion/index.js';
import * as api from '../../services/api.js';
import { JobsPage } from './JobsPage.jsx';

vi.mock('../../services/api.js', () => ({
  getAllJobs: vi.fn(), getSavedJobs: vi.fn(), discoverJobs: vi.fn(), saveJob: vi.fn(), unsaveJob: vi.fn(),
  dismissJob: vi.fn(), addCustomJob: vi.fn(), createApplication: vi.fn(), getFitReport: vi.fn(), computeFitReport: vi.fn(),
}));

vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

const job = { id: 'job1', title: 'Backend Intern', company: 'Example Labs', location: 'Pune', description: 'Use Python.' };

beforeEach(() => {
  vi.resetAllMocks();
  api.getAllJobs.mockResolvedValue([]);
  api.getSavedJobs.mockResolvedValue([]);
  api.discoverJobs.mockResolvedValue({ jobs: [job], warnings: [] });
});
afterEach(cleanup);

function mount() {
  return render(
    <MemoryRouter>
      <AuthContext.Provider value={{ user: { full_name: 'Asha' } }}>
        <MotionProvider><JobsPage /></MotionProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

it('passes role, location and type and aborts the earlier search on resubmission', async () => {
  const user = userEvent.setup();
  api.discoverJobs.mockImplementationOnce(() => new Promise(() => {}));
  mount();
  await user.type(screen.getByRole('textbox', { name: 'Role' }), 'Backend intern');
  await user.type(screen.getByRole('textbox', { name: 'Location' }), 'Pune');
  await user.selectOptions(screen.getByRole('combobox', { name: 'Employment type' }), 'internship');
  fireEvent.submit(screen.getByRole('search'));
  const [query, previousSignal] = api.discoverJobs.mock.calls[0];
  expect(query).toEqual({ query: 'Backend intern', location: 'Pune', employment_type: 'internship' });
  fireEvent.submit(screen.getByRole('search'));
  expect(previousSignal.aborted).toBe(true);
  await waitFor(() => expect(api.discoverJobs).toHaveBeenCalledTimes(2));
});

it('shows a real posting date and reports failed sources separately', async () => {
  const user = userEvent.setup();
  const posted = new Date(Date.now() - 3 * 86_400_000).toISOString();
  api.discoverJobs.mockResolvedValue({ jobs: [{ ...job, posted_at: posted }, { ...job, id: 'job2', title: 'Web Intern' }], failed_sources: ['Board'] });
  mount();
  await user.type(screen.getByRole('textbox', { name: 'Role' }), 'intern');
  await user.click(screen.getByRole('button', { name: 'Search' }));
  expect(await screen.findByText('Posted 3 days ago')).not.toBeNull();
  expect(screen.getByText(/some sources were unavailable/i)).not.toBeNull();
  expect(screen.queryByText('Entry level')).toBeNull();
});

it('shows quoted evidence from a stored Fit Report', async () => {
  const user = userEvent.setup();
  api.getAllJobs.mockResolvedValue([job]);
  api.getFitReport.mockResolvedValue({
    coverage: { must_have_met: 1, must_have_total: 2 },
    must_haves: [{ requirement: 'Python', status: 'met', evidence: ['Built a Python API'] }, { requirement: 'Docker', status: 'missing', evidence: [] }],
    preferred: [],
  });
  mount();
  await user.click(await screen.findByRole('button', { name: 'Backend Intern' }));
  await user.click(screen.getByRole('button', { name: 'Check fit' }));
  expect(await screen.findByText('Built a Python API')).not.toBeNull();
  expect(screen.getByText('Docker')).not.toBeNull();
  expect(screen.getByRole('meter', { name: 'Must-haves met' }).getAttribute('aria-valuenow')).toBe('50');
});

it('shows workspace jobs after reloading following a failed search', async () => {
  const user = userEvent.setup();
  api.discoverJobs.mockRejectedValueOnce(new Error('offline'));
  mount();
  await user.type(screen.getByRole('textbox', { name: 'Role' }), 'intern');
  await user.click(screen.getByRole('button', { name: 'Search' }));
  const reload = await screen.findByRole('button', { name: 'Reload workspace' });
  api.getAllJobs.mockResolvedValueOnce([job]);
  await user.click(reload);
  expect(await screen.findByRole('button', { name: 'Backend Intern' })).not.toBeNull();
});
