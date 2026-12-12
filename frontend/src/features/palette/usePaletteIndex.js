import { useEffect, useState } from 'react';
import { primaryNavigation } from '../../app/navigation.js';
import { setThemePreference } from '../../app/theme.js';
import { getAllApplications, getSavedJobs } from '../../services/api.js';

const RECENT_LIMIT = 6;

function toggleTheme() {
  const current = typeof document === 'undefined' ? 'light' : document.documentElement.dataset.theme;
  setThemePreference(current === 'dark' ? 'light' : 'dark');
}

const pages = [
  ...primaryNavigation.map(({ id, label, path }) => ({ id: `page-${id}`, label, to: path })),
  { id: 'page-review', label: 'Weekly review', to: '/review' },
  { id: 'page-growth', label: 'Growth plan', to: '/profile#growth', keywords: ['skills', 'gaps'] },
  { id: 'page-tailor', label: 'Tailor resume', to: '/profile/tailor', keywords: ['studio'] },
];

const actions = [
  { id: 'action-add-job', label: 'Add a job', to: '/jobs?add=1', keywords: ['new', 'posting'] },
  { id: 'action-capture', label: 'Capture from URL', to: '/capture', keywords: ['link', 'bookmarklet'] },
  { id: 'action-upload', label: 'Upload resume', to: '/profile', keywords: ['cv', 'pdf'] },
  { id: 'action-theme', label: 'Toggle theme', run: toggleTheme, keywords: ['dark', 'light', 'appearance'] },
];

const jobLabel = (job) => [job?.title, job?.company].filter(Boolean).join(' at ') || 'Untitled job';

// Records load once, the first time the palette opens, and are reused afterwards.
export function usePaletteIndex(open) {
  const [records, setRecords] = useState(null);
  const requested = open || records !== null;

  useEffect(() => {
    if (!requested || records !== null) return undefined;
    let active = true;
    Promise.allSettled([getAllApplications(), getSavedJobs()]).then(([applications, saved]) => {
      if (!active) return;
      setRecords({
        applications: applications.status === 'fulfilled' ? applications.value : [],
        saved: saved.status === 'fulfilled' ? saved.value : [],
        failed: applications.status === 'rejected' || saved.status === 'rejected',
      });
    });
    return () => { active = false; };
  }, [requested, records]);

  const groups = [
    { heading: 'Pages', items: pages },
    { heading: 'Actions', items: actions },
  ];
  if (records?.applications.length) {
    groups.push({
      heading: 'Recent applications',
      items: records.applications.slice(0, RECENT_LIMIT).map((application) => ({
        id: `application-${application.id}`,
        label: jobLabel(application.job),
        hint: application.status,
        to: `/applications?${new URLSearchParams({ application: application.id })}`,
      })),
    });
  }
  if (records?.saved.length) {
    groups.push({
      heading: 'Saved jobs',
      items: records.saved.slice(0, RECENT_LIMIT).map((job) => ({
        id: `saved-${job.id}`,
        label: jobLabel(job),
        to: `/jobs?${new URLSearchParams({ view: 'saved', job: job.id })}`,
      })),
    });
  }
  return { groups, loading: requested && records === null, failed: Boolean(records?.failed) };
}
