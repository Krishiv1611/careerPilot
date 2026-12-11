import { ArrowDownToLine, CalendarDays, ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { makeApplicationCalendar } from '../../app/application-calendar.js';
import { Badge, Button, EmptyState, Icon, List, ListRow, Section } from '../../components/ui/index.js';
import { daysFromToday, formatDate } from '../../lib/dates.js';
import { downloadBlob } from '../../lib/download.js';

export function UpcomingDates({ dates }) {
  function exportCalendar() {
    const blob = new Blob([makeApplicationCalendar(dates)], { type: 'text/calendar;charset=utf-8' });
    downloadBlob(blob, 'careerpilot-application-dates.ics');
  }

  return (
    <Section
      title="Upcoming dates"
      actions={dates.length > 0 && <Button size="sm" variant="ghost" leadingIcon={ArrowDownToLine} onClick={exportCalendar}>Add to calendar</Button>}
    >
      {dates.length ? (
        <List>
          {dates.map((entry) => (
            <ListRow
              key={entry.id}
              as={Link}
              to={entry.path}
              title={entry.title}
              meta={entry.label}
              leading={<time className="text-caption tabular-nums" dateTime={entry.date}>{formatDate(entry.date)}</time>}
              trailing={(
                <span className="flex items-center gap-2">
                  {daysFromToday(entry.date) < 0 && <Badge tone="warning">Overdue</Badge>}
                  <Icon as={ChevronRight} />
                </span>
              )}
            />
          ))}
        </List>
      ) : <EmptyState icon={CalendarDays} title="No dates yet" description="Add a deadline or follow-up date in your application plan." />}
    </Section>
  );
}
