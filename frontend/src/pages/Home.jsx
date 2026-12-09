import { useEffect, useState } from 'react';
import { ArrowRight, BriefcaseBusiness, CalendarDays, ChartNoAxesColumnIncreasing, ChevronRight, Download, FileText, Search } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getToday } from '../services/api';
import { makeApplicationCalendar } from '../app/application-calendar';

const sections = [
  { label: 'Resume & Profile', count: 'resumes', path: '/profile', icon: FileText },
  { label: 'Applications', count: 'applications', path: '/applications', icon: BriefcaseBusiness },
  { label: 'Find Jobs', count: 'jobs', path: '/jobs', icon: Search },
  { label: 'Growth', path: '/growth', icon: ChartNoAxesColumnIncreasing },
];
const dateLabel = new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
const shortDate = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', timeZone: 'UTC' });

export default function Home() {
  const [today, setToday] = useState(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    getToday().then(
      (result) => { if (active) setToday(result); },
      () => { if (active) setError(true); },
    );
    return () => { active = false; };
  }, [retry]);

  const action = today?.action;
  const schedule = today?.schedule || [];

  function exportCalendar() {
    const url = URL.createObjectURL(new Blob([makeApplicationCalendar(schedule)], { type: 'text/calendar;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'careerpilot-application-dates.ics';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <div>
      <header>
        <p className="today-date">{dateLabel.format(new Date())}</p>
        <h1 className="today-title">Today</h1>
        <p className="today-summary">See what needs your attention and keep your applications moving.</p>
      </header>
      {error && (
        <div className="today-panel today-results flex flex-wrap items-center justify-between gap-3" role="alert">
          <p>CareerPilot couldn’t load your workspace.</p>
          <button type="button" className="apple-button apple-button-secondary" onClick={() => { setError(false); setRetry((value) => value + 1); }}>Try again</button>
        </div>
      )}
      {!today && !error && <p className="today-panel today-results" role="status">Loading your workspace…</p>}
      {action && (
        <section className="today-feature" aria-labelledby="next-action">
          <span className="today-feature-icon" aria-hidden="true">{action.path.startsWith('/applications') ? <CalendarDays size={24} /> : <FileText size={24} />}</span>
          <div className="min-w-0 flex-1 wrap-break-word">
            <h2 id="next-action">{action.title}</h2>
            <p>{action.description}</p>
          </div>
          <Link to={action.path} className="apple-button apple-button-secondary">{action.action} <ArrowRight size={16} aria-hidden="true" /></Link>
        </section>
      )}
      {today && (
        <div className="today-grid">
          <section className="today-panel" aria-labelledby="upcoming">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="upcoming">Application dates</h2>
              {schedule.length > 0 && (
                <button type="button" className="apple-button apple-button-secondary" onClick={exportCalendar}><Download size={15} aria-hidden="true" /> Download calendar</button>
              )}
            </div>
            {schedule.length ? (
              <ul className="today-list">
                {schedule.map((entry) => (
                  <li key={entry.id}>
                    <Link to={entry.path} className="today-row">
                      <CalendarDays size={18} aria-hidden="true" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-semibold">{entry.title}</span>
                        <span className="block truncate text-xs text-muted-foreground">{entry.label}</span>
                      </span>
                      <time className="today-row-date" dateTime={entry.date}>{shortDate.format(new Date(entry.date + 'T00:00:00Z'))}</time>
                      <ChevronRight size={15} aria-hidden="true" />
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="today-empty">
                <CalendarDays size={30} aria-hidden="true" />
                <p>No application dates yet.</p>
                <Link to="/applications" className="text-sm font-semibold text-primary">Manage applications</Link>
              </div>
            )}
          </section>
          <section className="today-panel" aria-labelledby="workspace-title">
            <h2 id="workspace-title">Workspace</h2>
            <ul className="today-list">
              {sections.map(({ label, count, path, icon: Icon }) => (
                <li key={path}>
                  <Link to={path} className="today-row">
                    <Icon size={18} aria-hidden="true" />
                    <span className="flex-1">{label}</span>
                    {count && <span className="today-row-date">{today.counts[count]}</span>}
                    <ChevronRight size={15} aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
