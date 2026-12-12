import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { captureJob } from '../../services/api.js';
import { CapturePage } from './CapturePage.jsx';

vi.mock('../../services/api.js', () => ({ captureJob: vi.fn() }));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));
afterEach(cleanup);

it('saves the provided URL without sending page text', async () => {
  captureJob.mockResolvedValue({ title: 'Backend Intern', company: 'Example' });
  const user = userEvent.setup();
  render(<MemoryRouter initialEntries={['/capture?url=https%3A%2F%2Fexample.com%2Fjobs%2F1']}>
    <MotionProvider><CapturePage /></MotionProvider>
  </MemoryRouter>);
  await user.click(screen.getByRole('button', { name: 'Save posting' }));
  expect(captureJob).toHaveBeenCalledWith({ url: 'https://example.com/jobs/1' });
  expect(await screen.findByText('Backend Intern at Example saved.')).not.toBeNull();
});
