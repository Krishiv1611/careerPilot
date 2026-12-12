import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { getGrowthPlan, getSkillBlueprint } from '../../services/api.js';
import { GrowthSection } from './GrowthSection.jsx';

vi.mock('../../services/api.js', () => ({
  getGrowthPlan: vi.fn(), refreshGrowthPlan: vi.fn(), getSkillBlueprint: vi.fn(),
  completeGrowthPriority: vi.fn(), verifyGitHubRepo: vi.fn(),
}));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

afterEach(cleanup);

function mount(route = '/growth') {
  render(<MemoryRouter initialEntries={[route]}><MotionProvider><GrowthSection /></MotionProvider></MemoryRouter>);
}

it('shows a factual priority without a blueprint action when none is available', async () => {
  getGrowthPlan.mockResolvedValue({ priorities: [{ id: '1', skill: 'Python', skill_key: 'python', job_count: 2, blueprint_available: false, status: 'active' }], evidence_source_count: 5 });
  mount();
  expect(await screen.findByText('Python')).not.toBeNull();
  expect(screen.queryByRole('button', { name: 'View blueprint' })).toBeNull();
  expect(screen.getByRole('button', { name: 'Record evidence' })).not.toBeNull();
});

it('reports request failures without substituting an empty growth plan', async () => {
  getGrowthPlan.mockRejectedValue(new Error('offline'));
  mount();
  expect((await screen.findByRole('alert')).textContent).toMatch(/could not load/i);
  expect(screen.queryByText('No priorities yet')).toBeNull();
});

it('opens a linked blueprint without a matching growth priority', async () => {
  getGrowthPlan.mockResolvedValue({ priorities: [], evidence_source_count: 0 });
  getSkillBlueprint.mockResolvedValue({ title: 'Docker health checks', steps: ['Add a health check'] });
  mount('/growth?skill=docker');
  expect(await screen.findByRole('dialog', { name: 'Docker health checks' })).not.toBeNull();
  expect(screen.getByText('Add a health check')).not.toBeNull();
  expect(getSkillBlueprint).toHaveBeenCalledWith('docker');
  expect(screen.queryByRole('button', { name: 'Record completion' })).toBeNull();
});
