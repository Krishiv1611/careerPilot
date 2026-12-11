import { History } from 'lucide-react';
import { Button, DropdownMenu } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';

export function VersionMenu({ versions, active, onSelect }) {
  if (!versions.length) return null;
  const position = versions.findIndex(({ id }) => id === active?.id);
  return (
    <DropdownMenu
      trigger={<Button variant="ghost" leadingIcon={History}>{position >= 0 ? `Version ${versions.length - position}` : 'Versions'}</Button>}
      items={versions.map((version, index) => ({
        id: version.id,
        label: [`Version ${versions.length - index}`, formatDate(version.created_at), version.approval_status === 'approved' ? 'Approved' : 'Draft'].filter(Boolean).join(' · '),
        onSelect: () => onSelect(version),
      }))}
    />
  );
}
