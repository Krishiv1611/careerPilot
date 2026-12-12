import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { AuthContext } from '../../context/auth-context.js';
import * as api from '../../services/api.js';
import { OnboardingGate } from './OnboardingGate.jsx';
import { OnboardingPage } from './OnboardingPage.jsx';

vi.mock('../../services/api.js', () => ({
  saveOnboardingStep: vi.fn(), markOnboarded: vi.fn(), uploadResume: vi.fn(), importLinkedInProfile: vi.fn(),
  savePlatformAccount: vi.fn(), updateCandidateProfile: vi.fn(), getFeed: vi.fn(), saveSearch: vi.fn(),
  getAllResumes: vi.fn(), saveJob: vi.fn(), tailorResume: vi.fn(), reviewResumeVersion: vi.fn(),
  createApplication: vi.fn(), updateApplicationStatus: vi.fn(), downloadResumeVersion: vi.fn(),
  getCandidateProfile: vi.fn(), getPreferences: vi.fn(), updatePreferences: vi.fn(), calendarSubscriptionUrl: vi.fn(),
}));

const refreshSession = vi.fn();

beforeEach(() => {
  vi.resetAllMocks();
  api.saveOnboardingStep.mockResolvedValue({});
  api.markOnboarded.mockResolvedValue({});
  api.getPreferences.mockResolvedValue({ calendar_path: '/calendar/token.ics', email_digest: false });
  api.getCandidateProfile.mockResolvedValue({ target_roles: ['Data Analyst'], preferred_locations: ['Bengaluru'] });
  api.calendarSubscriptionUrl.mockImplementation((path) => `https://api.example${path}`);
  refreshSession.mockResolvedValue({});
});
afterEach(cleanup);

function mount(step = 0) {
  const user = { id: 1, email: 'student@example.com', onboarded_at: null, onboarding_step: step };
  render(
    <AuthContext.Provider value={{ user, refreshSession }}>
      <MemoryRouter initialEntries={['/welcome']}>
        <Routes>
          <Route path="/welcome" element={<OnboardingPage />} />
          <Route path="/dashboard" element={<p>Today page</p>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

const feedItem = {
  job: { id: 'job-1', title: 'Data Analyst', company: 'Acme', location: 'Bengaluru' },
  facts: {}, eligibility: { status: 'eligible', reasons: [] },
  coverage: { must_have_met: 3, must_have_total: 4 },
};

it('unlocks targets after any single evidence source and lets skills be removed', async () => {
  api.savePlatformAccount.mockResolvedValue({ last_snapshot: { top_languages: ['Python', 'SQL'] } });
  mount();
  const next = screen.getByRole('button', { name: 'Continue' });
  expect(next.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('GitHub username'), { target: { value: 'octo' } });
  fireEvent.click(screen.getByRole('button', { name: 'Use GitHub' }));
  expect(await screen.findByRole('button', { name: 'Remove SQL' })).not.toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Remove SQL' }));
  expect(screen.queryByRole('button', { name: 'Remove SQL' })).toBeNull();
  expect(api.savePlatformAccount).toHaveBeenCalledWith('github', 'octo');
  fireEvent.click(screen.getByRole('button', { name: 'Continue' }));
  expect(await screen.findByRole('heading', { name: 'What are you looking for?' })).not.toBeNull();
  expect(screen.getByRole('button', { name: 'Data Analyst' })).not.toBeNull();
  expect(api.saveOnboardingStep).toHaveBeenCalledWith(1);
});

it('skipping marks the account onboarded and opens Today', async () => {
  mount();
  fireEvent.click(screen.getByRole('button', { name: 'Skip setup' }));
  expect(await screen.findByText('Today page')).not.toBeNull();
  expect(api.markOnboarded).toHaveBeenCalled();
  expect(refreshSession).toHaveBeenCalled();
});

it('shows an honest message and real next steps when the feed is empty', async () => {
  api.getFeed.mockResolvedValue({ items: [] });
  api.saveSearch.mockResolvedValue({ id: 's1' });
  mount(2);
  expect(await screen.findByText(/No indexed postings match your targets yet/)).not.toBeNull();
  expect(screen.queryByRole('list', { name: 'Your first matches' })).toBeNull();
  await waitFor(() => expect(screen.getByRole('link', { name: 'Widen search' }).getAttribute('href')).toBe('/jobs?role=Data+Analyst'));
  fireEvent.click(screen.getByRole('button', { name: 'Alert me about new roles' }));
  await waitFor(() => expect(api.saveSearch).toHaveBeenCalledWith({ role: 'Data Analyst', location: 'Bengaluru' }));
  expect(await screen.findByText(/We’ll notify you/)).not.toBeNull();
});

it('completing the first application records Applied with its follow-up date', async () => {
  api.getFeed.mockResolvedValue({ items: [feedItem] });
  api.getAllResumes.mockResolvedValue([{ id: 'resume-1', original_filename: 'cv.pdf' }]);
  api.saveJob.mockResolvedValue({});
  api.tailorResume.mockResolvedValue({ id: 'draft-1', changes: [{ id: 'c1', before: 'Old', after: 'New', status: 'proposed' }] });
  api.reviewResumeVersion.mockResolvedValue({ id: 'approved-1' });
  api.createApplication.mockResolvedValue({ id: 'app-1', status: 'Saved' });
  api.updateApplicationStatus.mockResolvedValue({ id: 'app-1', status: 'Applied', follow_up_at: '2026-12-19T09:00:00Z' });
  mount(2);
  fireEvent.click(await screen.findByRole('button', { name: 'Tailor for Data Analyst' }));
  expect(await screen.findByText('New')).not.toBeNull();
  expect(api.saveJob).toHaveBeenCalledWith('job-1');
  expect(api.tailorResume).toHaveBeenCalledWith({ resume_id: 'resume-1', job_id: 'job-1' });
  fireEvent.click(screen.getByRole('button', { name: 'Accept' }));
  fireEvent.click(screen.getByRole('button', { name: 'Approve resume' }));
  expect(await screen.findByRole('button', { name: 'Download PDF' })).not.toBeNull();
  expect(api.reviewResumeVersion).toHaveBeenCalledWith('draft-1', { decisions: [{ change_id: 'c1', status: 'accepted' }] });
  expect(api.createApplication).toHaveBeenCalledWith('job-1', 'resume-1', 'approved-1');
  fireEvent.click(screen.getByRole('button', { name: 'Yes, I applied' }));
  expect(await screen.findByText(/Follow-up set for/)).not.toBeNull();
  expect(api.updateApplicationStatus).toHaveBeenCalledWith('app-1', { status: 'Applied' });
  expect(screen.getByRole('link', { name: /Subscribe to calendar/ })).not.toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Finish' }));
  expect(await screen.findByText('Today page')).not.toBeNull();
  expect(api.markOnboarded).toHaveBeenCalled();
});

function gate(user, path) {
  render(
    <AuthContext.Provider value={{ user }}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/welcome" element={<p>Welcome page</p>} />
          <Route path="*" element={<OnboardingGate><p>Workspace</p></OnboardingGate>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

it('sends accounts without onboarded_at to the wizard, except the capture popup', () => {
  gate({ id: 1, onboarded_at: null }, '/jobs');
  expect(screen.getByText('Welcome page')).not.toBeNull();
  cleanup();
  gate({ id: 1, onboarded_at: null }, '/capture');
  expect(screen.getByText('Workspace')).not.toBeNull();
  cleanup();
  gate({ id: 1, onboarded_at: '2026-12-12T00:00:00Z' }, '/jobs');
  expect(screen.getByText('Workspace')).not.toBeNull();
});
