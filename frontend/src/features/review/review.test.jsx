import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { getWeeklyReview } from '../../services/api.js';
import { ReviewPage } from './ReviewPage.jsx';

vi.mock('../../services/api.js', () => ({ getWeeklyReview: vi.fn() }));
afterEach(cleanup);

it('uses the recorded funnel and suppresses rates for small samples', async () => {
  getWeeklyReview.mockResolvedValue({
    week: '2026-12-07', funnel: { saved: 4, applied: 3, responses: 1 },
    by_resume_version: [], by_source: [{ source: 'Employer board', applied: 3, responses: 1, rate: null, ci: null }],
    top_gaps: [], next_week: [],
  });
  render(<MemoryRouter><ReviewPage /></MemoryRouter>);
  expect(await screen.findByText('Not enough data yet (n=3)')).not.toBeNull();
  expect(screen.getByRole('heading', { name: 'Application funnel' })).not.toBeNull();
  expect(screen.queryByText('33%')).toBeNull();
});
