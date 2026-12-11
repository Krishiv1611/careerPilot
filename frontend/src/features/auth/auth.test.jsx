import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { AuthContext } from '../../context/auth-context.js';
import { requestPasswordReset, resetPassword } from '../../services/api.js';
import { ForgotPasswordPage } from './ForgotPasswordPage.jsx';
import { LoginPage } from './LoginPage.jsx';
import { ResetPasswordPage } from './ResetPasswordPage.jsx';

vi.mock('../../services/api.js', () => ({ requestPasswordReset: vi.fn(), resetPassword: vi.fn() }));
afterEach(cleanup);

function mount(route, element, user = null) {
  render(
    <MemoryRouter initialEntries={[route]}>
      <AuthContext.Provider value={{ user, login: vi.fn(), signup: vi.fn() }}>
        <MotionProvider>{element}</MotionProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

function Path() {
  const { pathname, search } = useLocation();
  return <p>{pathname + search}</p>;
}

function signInRoutes() {
  return <Routes><Route path="/login" element={<LoginPage />} /><Route path="*" element={<Path />} /></Routes>;
}

it('returns a signed-in student to the requested workspace view', async () => {
  mount('/login?next=%2Fjobs%3Fview%3Dsaved', signInRoutes(), { email: 'asha@example.com' });
  expect(await screen.findByText('/jobs?view=saved')).not.toBeNull();
});

it('keeps a supplied external next destination inside the workspace', async () => {
  mount('/login?next=https%3A%2F%2Fexternal.example', signInRoutes(), { email: 'asha@example.com' });
  expect(await screen.findByText('/dashboard')).not.toBeNull();
});

it('shows the same forgot-password confirmation for any email', async () => {
  const user = userEvent.setup();
  requestPasswordReset.mockResolvedValue({});
  mount('/forgot-password', <ForgotPasswordPage />);
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'asha@example.com' } });
  await user.click(screen.getByRole('button', { name: 'Send reset link' }));
  expect(await screen.findByText('If an account uses that email, a reset link will be sent.')).not.toBeNull();
});

it('offers another link when a reset token expires', async () => {
  const user = userEvent.setup();
  resetPassword.mockRejectedValue({ response: { status: 400, data: { detail: 'This link is invalid or has expired.' } } });
  mount('/reset-password?token=expired-local-test-token-001', <ResetPasswordPage />);
  fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'new-local-password' } });
  await user.click(screen.getByRole('button', { name: 'Reset password' }));
  expect((await screen.findByRole('alert')).textContent).toMatch(/expired/);
  expect(screen.getByRole('link', { name: 'Request a new reset link' }).getAttribute('href')).toBe('/forgot-password');
});
