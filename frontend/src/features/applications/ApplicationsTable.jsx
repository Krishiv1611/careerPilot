import { DataTable } from '../../components/ui/DataTable.jsx';
import { formatDate } from '../../lib/dates.js';

const columns = [
  { key: 'role', label: 'Role', sortable: true, sortValue: (row) => row.job?.title, render: (row) => row.job?.title || 'Application' },
  { key: 'company', label: 'Company', sortable: true, sortValue: (row) => row.job?.company, render: (row) => row.job?.company || '—' },
  { key: 'status', label: 'Stage', sortable: true },
  { key: 'next_action', label: 'Next action', render: (row) => row.next_action || '—' },
  { key: 'deadline', label: 'Due', sortable: true, render: (row) => formatDate(row.deadline) || '—' },
  { key: 'created_at', label: 'Last activity', sortable: true, sortValue: (row) => row.timeline?.at(-1)?.created_at ?? row.created_at, render: (row) => formatDate(row.timeline?.at(-1)?.created_at ?? row.created_at) || '—' },
];

export function ApplicationsTable({ applications, onOpen }) {
  return <DataTable caption="Applications" rows={applications} columns={columns} onRowClick={onOpen} />;
}
