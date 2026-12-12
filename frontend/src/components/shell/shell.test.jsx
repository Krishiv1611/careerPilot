import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { AuthContext } from '../../context/auth-context.js';
import { MotionProvider } from '../../motion/index.js';
import { applyTheme } from '../../app/theme.js';
import { AppShell } from './AppShell.jsx';
import { ErrorBoundary } from './ErrorBoundary.jsx';
import NotFound from '../../pages/NotFound.jsx';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  delete document.documentElement.dataset.theme;
});

function shell(content, path = '/jobs') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthContext.Provider value={{ user: { full_name: 'Asha', email: 'asha@example.com' }, logout: vi.fn() }}>
        <MotionProvider>{content}</MotionProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

it('marks the current sidebar route and keeps Settings reachable', () => {
  shell(<AppShell>Job search</AppShell>);
  const primary = screen.getByRole('navigation', { name: 'Workspace' });
  expect(primary.querySelector('[aria-current="page"]').textContent).toBe('Jobs');
  expect(primary.querySelector('a[href="/settings"]')).not.toBeNull();
});

it('focuses the main content when a keyboard user activates the skip link', async () => {
  const user = userEvent.setup();
  shell(<AppShell>Job search</AppShell>);
  await user.tab();
  expect(document.activeElement.textContent).toBe('Skip to content');
  await user.keyboard('{Enter}');
  expect(document.activeElement.id).toBe('main');
});

it('provides a recovery link for unknown routes', () => {
  shell(<NotFound />, '/unknown');
  expect(screen.getByRole('heading', { name: 'Page not found' })).not.toBeNull();
  expect(screen.getByRole('link', { name: 'Back to Today' }).getAttribute('href')).toBe('/dashboard');
});

it('shows a reload action when a child cannot render', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  function Broken() { throw new Error('test'); }
  shell(<ErrorBoundary><Broken /></ErrorBoundary>);
  expect(screen.getByText('Something went wrong')).not.toBeNull();
  expect(screen.getByRole('button', { name: 'Reload' })).not.toBeNull();
});

it('follows a changing system theme until the subscription is released', () => {
  let listener;
  const media = {
    matches: true,
    addEventListener: (_, callback) => { listener = callback; },
    removeEventListener: vi.fn(),
  };
  const release = applyTheme('system', () => media);
  expect(document.documentElement.dataset.theme).toBe('dark');
  listener({ matches: false });
  expect(document.documentElement.dataset.theme).toBe('light');
  release();
  expect(media.removeEventListener).toHaveBeenCalledWith('change', listener);
});

it('opens the command palette from the topbar search trigger', async () => {
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
  Element.prototype.scrollIntoView ??= function scrollIntoView() {};
  const user = userEvent.setup();
  shell(<AppShell>Job search</AppShell>);
  await user.click(screen.getAllByRole('button', { name: /^Search/ })[0]);
  expect(await screen.findByRole('dialog', { name: 'Command palette' })).not.toBeNull();
});
