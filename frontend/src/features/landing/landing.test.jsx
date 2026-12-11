import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { AuthContext } from '../../context/auth-context.js';
import { MotionProvider } from '../../motion/index.js';
import { LandingPage } from './LandingPage.jsx';

vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));
afterEach(cleanup);

function mount() {
  return render(
    <MemoryRouter>
      <AuthContext.Provider value={{ user: null }}>
        <MotionProvider><LandingPage /></MotionProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

it('labels examples and links to real sign-in and signup pages', () => {
  mount();
  expect(screen.getAllByText('Example workspace').length).toBeGreaterThan(0);
  expect(screen.getByRole('heading', { name: 'A clearer path to your next role.' })).not.toBeNull();
  expect(screen.getAllByRole('link', { name: 'Create workspace' }).every((link) => link.getAttribute('href') === '/signup')).toBe(true);
  expect(screen.getByRole('link', { name: 'Sign in' }).getAttribute('href')).toBe('/login');
});

it('displays all steps without animated transforms when motion is reduced', () => {
  const { container } = mount();
  for (const heading of ['Find a role', 'Tailor your resume', 'Track every application']) {
    expect(screen.getByRole('heading', { name: heading })).not.toBeNull();
  }
  expect(container.querySelector('[style*="transform"]')).toBeNull();
  for (const text of container.querySelectorAll('h1, h2, h3, p')) {
    if (!text.closest('figure')) expect(text.textContent).not.toMatch(/\d/);
  }
});
