import { m, useReducedMotion } from 'framer-motion';
import { ArrowDownToLine, Ellipsis, FileText, Mail, MessageSquare, ScanText, Trash2 } from 'lucide-react';
import { daysFromToday, formatDate } from '../../lib/dates.js';
import { spring } from '../../motion/tokens.js';
import { Badge, Card, DropdownMenu, IconButton } from '../../components/ui/index.js';

const MotionItem = m.li;

export function PipelineCard({ application, statuses, transitions, onAction, onDrag, displayOnly }) {
  const reduced = useReducedMotion();
  const { id, job, status, next_action: next, deadline } = application;
  const title = job?.title || 'Application';
  const company = job?.company;
  const remaining = daysFromToday(deadline);
  const allowed = transitions[status] ?? [];
  const index = statuses.indexOf(status);
  const current = index < 0 ? 0 : index;
  const controls = [
    { label: 'Open application', onSelect: () => onAction('details', application) },
    ...allowed.map((stage) => ({ label: `Move to ${stage}`, onSelect: () => onAction('move', application, stage) })),
    { label: 'Application pack', icon: FileText, onSelect: () => onAction('pack', application), disabled: !job },
    { label: 'Outreach drafts', icon: Mail, onSelect: () => onAction('outreach', application), disabled: !job },
    { label: 'Interview practice', icon: MessageSquare, onSelect: () => onAction('practice', application) },
    { label: 'Review', icon: ScanText, onSelect: () => onAction('review', application) },
    { label: 'Download submitted resume', icon: ArrowDownToLine, onSelect: () => onAction('download', application), disabled: !application.resume_version_id },
    { label: 'Delete application', icon: Trash2, onSelect: () => onAction('delete', application) },
  ];

  function moveWithKeyboard(event) {
    if (!event.altKey || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const choices = event.key === 'ArrowLeft' ? statuses.slice(0, current).reverse() : statuses.slice(current + 1);
    const stage = choices.find((choice) => allowed.includes(choice));
    if (stage) onAction('move', application, stage, 'keyboard');
  }

  return (
    <MotionItem
      layout={!displayOnly && !reduced}
      layoutId={displayOnly || reduced ? undefined : id}
      transition={spring.smooth}
      draggable={!displayOnly}
      onDragStart={displayOnly ? undefined : (event) => {
        event.dataTransfer.setData('text/plain', id);
        event.dataTransfer.effectAllowed = 'move';
        onDrag(id);
      }}
      onDragEnd={displayOnly ? undefined : () => onDrag(null)}
    >
      <Card className="relative grid gap-2 p-4 transition-colors hover:border-line-strong">
        {displayOnly ? <p className="text-callout font-medium text-fg">{title}</p> : (
          <button type="button" data-application-id={id} className="line-clamp-2 rounded-xs pr-8 text-left text-callout font-medium text-fg" onClick={() => onAction('details', application)} onKeyDown={moveWithKeyboard}>
            {title}
          </button>
        )}
        {company && <p className="text-footnote text-fg-tertiary">{company}</p>}
        {next && <p className="truncate text-footnote text-fg-secondary">{next}</p>}
        {remaining !== null && remaining <= 7 && <Badge tone={remaining < 0 ? 'warning' : 'neutral'}>{remaining < 0 ? 'Overdue' : formatDate(deadline)}</Badge>}
        {!displayOnly && (
          <div className="absolute top-2 right-2">
            <DropdownMenu
              trigger={<IconButton label={`More actions for ${title}`} icon={Ellipsis} size="sm" />}
              items={controls}
            />
          </div>
        )}
      </Card>
    </MotionItem>
  );
}
