import { useEffect } from 'react';
import { Bell } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Badge, Button, DropdownMenu, toast } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getNotifications, markAllNotificationsRead, markNotificationRead } from '../../services/api.js';

export function NotificationsMenu() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useResource(getNotifications);
  const unread = data?.unread_count ?? 0;
  useEffect(() => {
    window.addEventListener('focus', reload);
    return () => window.removeEventListener('focus', reload);
  }, [reload]);

  async function mark(note) {
    try {
      if (note) {
        if (!note.read_at) await markNotificationRead(note.id);
        if (note.link?.startsWith('/') && !note.link.startsWith('//')) navigate(note.link);
      } else {
        await markAllNotificationsRead();
      }
      reload();
    } catch {
      toast.error('Could not update notifications.');
    }
  }

  const items = (data?.items ?? []).map((note) => ({
    id: note.id,
    label: <span className="grid max-w-64 gap-1">
      <span className={note.read_at ? 'text-fg-secondary' : 'font-medium'}>{note.title}</span>
      {note.body && <span className="text-caption text-fg-secondary">{note.body}</span>}
    </span>,
    onSelect: () => mark(note),
  }));
  if (unread) items.push({ label: 'Mark all as read', onSelect: () => mark() });
  if (error) items.push({ label: 'Retry loading notifications', onSelect: reload });
  if (!items.length) items.push({ label: loading ? 'Loading notifications…' : 'No notifications yet', disabled: true });

  return (
    <DropdownMenu label="Notifications" items={items} trigger={
      <Button variant="ghost" leadingIcon={Bell} aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}>
        {unread > 0 && <Badge>{unread}</Badge>}
      </Button>
    } />
  );
}
