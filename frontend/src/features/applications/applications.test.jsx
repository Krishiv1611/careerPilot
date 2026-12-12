import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { AuthContext } from '../../context/auth-context.js';
import { MotionProvider } from '../../motion/index.js';
import { getAllApplications, getApplicationTransitions, getApplicationPack, updateApplicationStatus } from '../../services/api.js';
import { ApplicationsPage } from './ApplicationsPage.jsx';

vi.mock('../../services/api.js', () => ({
  getAllApplications: vi.fn(),
  getApplicationTransitions: vi.fn(),
  getApplicationEvents: vi.fn(async () => ({ items: [] })),
  updateApplicationStatus: vi.fn(),
  updateApplicationDetails: vi.fn(),
  completeFollowUp: vi.fn(),
  getApplicationPack: vi.fn(),
  draftApplicationPack: vi.fn(),
  saveApplicationPack: vi.fn(),
  exportApplicationPack: vi.fn(),
  getCandidateProfile: vi.fn(async () => ({})),
  getAllResumes: vi.fn(async () => []),
  getResumeVersions: vi.fn(async () => []),
  linkApplicationResume: vi.fn(),
  downloadResumeVersion: vi.fn(),
  deleteApplication: vi.fn(),
  getApplicationPracticeTopics: vi.fn(),
  getApplicationAutopsy: vi.fn(),
}));

const application = {
  id: 'a1', job_id: 'j1', status: 'Saved', created_at: '2026-12-01T00:00:00Z', timeline: [],
  job: { id: 'j1', title: 'Backend Intern', company: 'Example Labs', description: 'Build APIs' },
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getAllApplications).mockResolvedValue([application]);
  vi.mocked(getApplicationTransitions).mockResolvedValue({
    statuses: ['Saved', 'Preparing', 'Applied', 'Interview', 'Offer', 'Rejected'],
    transitions: { Saved: ['Preparing'], Preparing: ['Applied'] },
  });
  vi.mocked(updateApplicationStatus).mockImplementation(async (_, update) => ({ ...application, ...update }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function mount() {
  render(
    <MemoryRouter>
      <AuthContext.Provider value={{ user: { email: 'asha@example.com', full_name: 'Asha' } }}>
        <MotionProvider><ApplicationsPage /></MotionProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

it('renders a real application and announces a legal keyboard move', async () => {
  mount();
  const card = await screen.findByRole('button', { name: 'Backend Intern' });
  card.focus();
  await userEvent.keyboard('{Alt>}{ArrowRight}{/Alt}');
  await waitFor(() => expect(updateApplicationStatus).toHaveBeenCalledWith('a1', { status: 'Preparing' }));
  expect(await screen.findByText('Moved Backend Intern at Example Labs to Preparing.')).not.toBeNull();
});

it('rejects dropping on a stage outside the server transition list', async () => {
  mount();
  const card = await screen.findByRole('button', { name: 'Backend Intern' });
  const dataTransfer = { setData: vi.fn(), getData: () => 'a1', dropEffect: 'move', effectAllowed: 'move' };
  fireEvent.dragStart(card.closest('li'), { dataTransfer });
  fireEvent.drop(screen.getByRole('region', { name: 'Offer' }), { dataTransfer });
  expect(updateApplicationStatus).not.toHaveBeenCalled();
});

it('offers a single active stage on narrow screens', async () => {
  vi.stubGlobal('matchMedia', vi.fn((query) => ({ matches: query.includes('767'), addEventListener() {}, removeEventListener() {} })));
  mount();
  expect(await screen.findByRole('tab', { name: /saved/i })).not.toBeNull();
  expect(screen.getAllByRole('region')).toHaveLength(1);
});

it('opens the details from the list and shows truthful pack provenance', async () => {
  vi.mocked(getApplicationPack).mockResolvedValue({ provenance: 'llm:fake-model', cover_letter: 'Sample cover letter', screening: [] });
  const user = userEvent.setup();
  mount();
  await user.click(await screen.findByRole('tab', { name: 'List' }));
  await user.click(await screen.findByRole('button', { name: 'Backend Intern' }));
  const dialog = screen.getByRole('dialog', { name: 'Backend Intern' });
  await user.click(within(dialog).getByRole('button', { name: /application pack/i }));
  expect(await screen.findByText('Drafted by AI')).not.toBeNull();
  expect(screen.getByText('Sample cover letter')).not.toBeNull();
});

it('reports a failed API call instead of presenting an empty board', async () => {
  vi.mocked(getAllApplications).mockRejectedValue(new Error('offline'));
  mount();
  expect((await screen.findByRole('alert')).textContent).toMatch(/could not load/i);
  expect(screen.queryByText('No applications yet')).toBeNull();
});
