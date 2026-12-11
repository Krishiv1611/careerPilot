import { useCallback, useEffect, useRef, useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { deleteApplication, getAllApplications, getApplicationTransitions, updateApplicationStatus } from '../../services/api.js';
import { canDrop } from './pipeline.js';

export function useApplications() {
  const [applications, setApplications] = useState([]);
  const [configuration, setConfiguration] = useState({ statuses: [], transitions: {} });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [announcement, setAnnouncement] = useState('');
  const [revision, setRevision] = useState(0);
  const moving = useRef(new Set());

  useEffect(() => {
    let current = true;
    Promise.all([getAllApplications(), getApplicationTransitions()]).then(
      ([rows, rules]) => {
        if (!current) return;
        setApplications(rows);
        setConfiguration(rules);
        setLoading(false);
      },
      (cause) => {
        if (!current) return;
        setLoadError(apiErrorMessage(cause, 'Could not load applications.'));
        setLoading(false);
      },
    );
    return () => { current = false; };
  }, [revision]);

  const replace = useCallback((next) => setApplications((rows) => rows.map((row) => row.id === next.id ? { ...row, ...next } : row)), []);

  async function move(application, status) {
    if (!canDrop(application.status, status, configuration.transitions) || moving.current.has(application.id)) return;
    moving.current.add(application.id);
    setError('');
    setAnnouncement('');
    replace({ id: application.id, status });

    try {
      replace(await updateApplicationStatus(application.id, { status }));
      const title = application.job?.title || 'application';
      const company = application.job?.company ? ` at ${application.job.company}` : '';
      setAnnouncement(`Moved ${title}${company} to ${status}.`);
    } catch (cause) {
      replace({ id: application.id, status: application.status });
      setError(apiErrorMessage(cause, 'Could not move the application.'));
    } finally {
      moving.current.delete(application.id);
    }
  }

  function retry() {
    setLoading(true);
    setLoadError('');
    setRevision((previous) => previous + 1);
  }

  async function remove(application) {
    await deleteApplication(application.id);
    setApplications((rows) => rows.filter(({ id }) => id !== application.id));
    setAnnouncement('Application deleted.');
  }

  return { applications, ...configuration, loading, loadError, error, announcement, move, remove, replace, retry };
}
