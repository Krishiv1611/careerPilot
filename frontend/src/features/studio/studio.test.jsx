import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { ChangeItem } from './ChangeItem.jsx';
import { ChangesTab } from './ChangesTab.jsx';
import { DownloadMenu } from './DownloadMenu.jsx';
import { StudioPage } from './StudioPage.jsx';
import { getResumeVersions, tailorResume } from '../../services/api.js';

vi.mock('../../services/api.js', async (importOriginal) => ({
  ...await importOriginal(),
  getAllJobs: vi.fn(async () => [{ id: 'job', title: 'Developer', company: 'Example' }]),
  getAllResumes: vi.fn(async () => [{ id: 'resume', original_filename: 'resume.pdf' }]),
  getResumeVersions: vi.fn(async () => []),
  tailorResume: vi.fn(),
}));

afterEach(cleanup);

vi.mock('framer-motion', async (importOriginal) => ({
  ...await importOriginal(),
  useReducedMotion: () => true,
}));

const blocked = {
  id: 'c1', status: 'blocked', before: 'Built APIs', after: 'Led a team building APIs',
  questions: ['How many people were involved?'], jd_requirements: ['Python'], source_bullet_ids: ['L4'],
};

function mount(children) {
  return render(<MotionProvider>{children}</MotionProvider>);
}

it('requires clarification and never accepts a blocked change', async () => {
  const user = userEvent.setup();
  const propose = vi.fn(async () => {});
  mount(<ChangeItem change={blocked} onDecision={vi.fn()} onClarify={propose} />);
  expect(screen.getByRole('button', { name: 'Accept' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: 'Request revision' }).disabled).toBe(true);
  await user.type(screen.getByLabelText('How many people were involved?'), 'Two students');
  await user.click(screen.getByRole('button', { name: 'Request revision' }));
  expect(propose).toHaveBeenCalledWith(expect.stringContaining('Two students'));
});

it('disables approval until each change has an explicit decision', () => {
  mount(<ChangesTab version={{ changes: [blocked], approval_status: 'draft' }} decisions={{}} />);
  expect(screen.getByRole('button', { name: 'Approve version' }).disabled).toBe(true);
});

it('disables download for a draft', () => {
  mount(<DownloadMenu version={{ id: 'v1', approval_status: 'draft' }} fileType="pdf" />);
  expect(screen.getByRole('button', { name: 'Download' }).disabled).toBe(true);
});

it('explains when AI drafting is unavailable and disables tailoring', async () => {
  const user = userEvent.setup();
  tailorResume.mockRejectedValue({ response: { status: 503, data: { detail: { code: 'ai_unavailable', reason: 'no_key' } } } });
  mount(<MemoryRouter initialEntries={['/profile/tailor?job=job']}><StudioPage /></MemoryRouter>);
  await screen.findByRole('option', { name: 'Developer · Example' });
  const action = screen.getByRole('button', { name: 'Tailor with AI' });
  await user.click(action);
  expect(await screen.findByText('AI drafting is unavailable right now.')).not.toBeNull();
  expect(action.disabled).toBe(true);
});

it('shows the target that belongs to the active historical version', async () => {
  const user = userEvent.setup();
  getResumeVersions.mockResolvedValueOnce([
    { id: 'v2', job_id: 'job', content: 'Developer resume', fit_report: {} },
    { id: 'v1', job_id: null, job_description: 'Seeking a systems analyst.', content: 'Analyst resume', fit_report: {} },
  ]);
  mount(<MemoryRouter><StudioPage /></MemoryRouter>);
  const target = screen.getByLabelText('Target job');
  await waitFor(() => expect(target.value).toBe('job'));

  await user.click(screen.getByRole('button', { name: 'Version 2' }));
  await user.click(await screen.findByRole('menuitem', { name: /Version 1/ }));
  expect(target.selectedOptions[0].textContent).toBe('Pasted description');
  expect((await screen.findByRole('button', { name: 'Analyze' })).disabled).toBe(false);
  await user.click(screen.getByRole('button', { name: 'Paste description' }));
  expect(screen.getByLabelText('Job description').value).toBe('Seeking a systems analyst.');
});
