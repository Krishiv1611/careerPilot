import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { AuthContext } from '../../context/auth-context.js';
import { downloadBlob } from '../../lib/download.js';
import { deleteAccount, getWorkspaceArchive } from '../../services/api.js';
import { AccountSection } from './AccountSection.jsx';
import { AppearanceSection } from './AppearanceSection.jsx';
import { DataSection } from './DataSection.jsx';
import { connectorError } from './connector-errors.js';

vi.mock('../../services/api.js', () => ({ deleteAccount: vi.fn(), sendVerificationEmail: vi.fn(), getWorkspaceArchive: vi.fn() }));
vi.mock('../../lib/download.js', () => ({ downloadBlob: vi.fn() }));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

beforeEach(() => {
  const values = new Map();
  vi.stubGlobal('localStorage', {
    getItem: (key) => values.get(key),
    setItem: (key, value) => values.set(key, value),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

function mount(children) {
  return render(
    <AuthContext.Provider value={{ user: { email: 'asha@example.com' }, logout: vi.fn() }}>
      <MotionProvider>{children}</MotionProvider>
    </AuthContext.Provider>,
  );
}

it('preserves the provider retry guidance', () => {
  expect(connectorError({ response: { status: 429, headers: { 'retry-after': '75' } } }, 'GitHub')).toMatch(/try again in 2 min/i);
  expect(connectorError({ response: { status: 502 } }, 'LeetCode')).toMatch(/unavailable/i);
});

it('requires the email before enabling account deletion', async () => {
  const user = userEvent.setup();
  mount(<AccountSection />);
  await user.click(screen.getByRole('button', { name: 'Delete account' }));
  const confirm = screen.getByRole('button', { name: 'Permanently delete account' });
  expect(confirm.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Confirm email'), { target: { value: 'asha@example.com' } });
  expect(confirm.disabled).toBe(false);
  expect(deleteAccount).not.toHaveBeenCalled();
  await user.click(confirm);
  expect(deleteAccount).toHaveBeenCalledWith('asha@example.com');
});

it('passes the server filename to the workspace download helper', async () => {
  const user = userEvent.setup();
  const blob = new Blob(['archive']);
  const disposition = 'attachment; filename=careerpilot-export.zip';
  getWorkspaceArchive.mockResolvedValue({ blob, disposition });
  mount(<DataSection />);
  await user.click(screen.getByRole('button', { name: 'Export workspace' }));
  expect(downloadBlob).toHaveBeenCalledWith(blob, 'careerpilot-export.zip', disposition);
});

it('persists the theme selection', async () => {
  const user = userEvent.setup();
  mount(<AppearanceSection />);
  await user.click(screen.getByRole('tab', { name: 'Dark' }));
  expect(window.localStorage.getItem('cp-theme')).toBe('dark');
});
