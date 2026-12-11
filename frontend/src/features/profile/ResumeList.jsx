import { useState } from 'react';
import { Ellipsis, FileText, Trash2 } from 'lucide-react';
import { AlertDialog, DropdownMenu, Icon, IconButton, List, ListRow } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';

function resumeName(resume) {
  return resume.original_filename || resume.user_name || 'Resume';
}

export function ResumeList({ resumes, onDelete }) {
  const [selected, setSelected] = useState(null);

  return (
    <>
      <List>
        {resumes.map((resume) => (
          <ListRow
            key={resume.id}
            leading={<Icon as={FileText} />}
            title={resumeName(resume)}
            meta={[formatDate(resume.created_at), resume.page_count && `${resume.page_count} pages`].filter(Boolean).join(' · ')}
            trailing={(
              <DropdownMenu
                trigger={<IconButton label={`Actions for ${resumeName(resume)}`} icon={Ellipsis} />}
                items={[{ label: 'Delete resume', icon: Trash2, onSelect: () => setSelected(resume) }]}
              />
            )}
          />
        ))}
      </List>
      {selected && (
        <AlertDialog
          open
          title="Delete resume"
          description={`Delete ${resumeName(selected)} and its derived versions?`}
          confirmLabel="Delete resume"
          onOpenChange={(open) => { if (!open) setSelected(null); }}
          onConfirm={() => onDelete(selected.id)}
        />
      )}
    </>
  );
}
