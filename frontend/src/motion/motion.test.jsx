import { act, cleanup, render, screen } from '@testing-library/react';
import { motion, useReducedMotion } from 'framer-motion';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import {
  Collapse, Meter, MotionProvider, NumberTicker, PageTransition, ProgressRing, Reveal,
  ScrollScene, Stagger, SwapIcon,
} from './index.js';

const StrictViolation = motion.div;

vi.mock('framer-motion', async (importOriginal) => ({
  ...await importOriginal(),
  useReducedMotion: vi.fn(),
}));

beforeEach(() => {
  vi.mocked(useReducedMotion).mockReturnValue(true);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it('exposes progress ring and meter values with accessible names', () => {
  render(
    <MotionProvider>
      <ProgressRing value={72} label="Must-haves met" />
      <Meter value={3} max={5} label="Checklist" showValue />
    </MotionProvider>,
  );
  const ring = screen.getByRole('meter', { name: 'Must-haves met' });
  expect(ring.getAttribute('aria-valuenow')).toBe('72');
  expect(ring.querySelector('[stroke-dasharray]').getAttribute('stroke-dasharray')).toBe('72 100');
  expect(screen.getByRole('meter', { name: 'Checklist' }).getAttribute('aria-valuemax')).toBe('5');
});

it('renders final formatted numbers immediately under reduced motion', () => {
  const { rerender } = render(<NumberTicker value={12} />);
  expect(screen.getByText('12').textContent).toBe('12');
  rerender(<NumberTicker value={72} format={(number) => number + '%'} />);
  expect(screen.getByText('72%').textContent).toBe('72%');
});

it('passes final progress to a reduced-motion scroll scene without a sticky wrapper', () => {
  const { container } = render(<ScrollScene>{(progress) => <p>{progress.get()}</p>}</ScrollScene>);
  expect(screen.getByText('1').textContent).toBe('1');
  expect(container.querySelector('[style]')).toBeNull();
});

it('reduces reveals, layout transitions, collapse and swaps to usable end states', () => {
  function Fixture({ open, state }) {
    return (
      <MotionProvider>
        <PageTransition>
          <Reveal><p>Details</p></Reveal>
          <Stagger><Stagger.Item>Evidence</Stagger.Item></Stagger>
          <Collapse open={open}><p>Open details</p></Collapse>
          <SwapIcon value={state}>{state}</SwapIcon>
        </PageTransition>
      </MotionProvider>
    );
  }
  const { container, rerender } = render(<Fixture open state="Copy" />);
  expect(screen.getByText('Open details')).not.toBeNull();
  expect(container.querySelector('[style*="transform"]')).toBeNull();
  act(() => rerender(<Fixture open={false} state="Copied" />));
  expect(screen.queryByText('Open details')).toBeNull();
  expect(screen.queryByText('Copy')).toBeNull();
  expect(screen.getByText('Copied')).not.toBeNull();
});

it('enforces the m namespace in the shared motion provider', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  expect(() => render(<MotionProvider><StrictViolation /></MotionProvider>)).toThrow(/strict/i);
});
