import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { MotionProvider } from '../../motion/index.js';
import { getNotifications, markNotificationRead } from '../../services/api.js';
import { NotificationsMenu } from './NotificationsMenu.jsx';

vi.mock('../../services/api.js', () => ({
  getNotifications: vi.fn(), markNotificationRead: vi.fn(), markAllNotificationsRead: vi.fn(),
}));
vi.mock('framer-motion', async (importOriginal) => ({ ...await importOriginal(), useReducedMotion: () => true }));

afterEach(cleanup);

it('shows the unread count and marks an opened notification read', async () => {
  const user = userEvent.setup();
  getNotifications.mockResolvedValueOnce({
    unread_count: 1,
    items: [{ id: 'alert', title: 'New matches for Backend Intern', body: 'One new posting', link: '/jobs', read_at: null }],
  }).mockResolvedValue({ unread_count: 0, items: [] });
  markNotificationRead.mockResolvedValue({ id: 'alert' });
  render(<MemoryRouter><MotionProvider><NotificationsMenu /></MotionProvider></MemoryRouter>);
  await user.click(await screen.findByRole('button', { name: 'Notifications, 1 unread' }));
  await user.click(await screen.findByRole('menuitem', { name: /New matches for Backend Intern/ }));
  expect(markNotificationRead).toHaveBeenCalledWith('alert');
  expect(await screen.findByRole('button', { name: 'Notifications' })).not.toBeNull();
});
