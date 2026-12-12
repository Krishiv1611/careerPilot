import { useCallback, useEffect, useRef, useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import {
  addCustomJob, discoverJobs, dismissJob, getAllJobs, getSavedJobs, saveJob, unsaveJob,
} from '../../services/api.js';
import { applyJobState, applySavedJobState } from './job-workspace.js';

export function useJobs() {
  const [results, setResults] = useState([]);
  const [saved, setSaved] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [loadedSearch, setLoadedSearch] = useState(false);
  const [error, setError] = useState('');
  const [unavailable, setUnavailable] = useState(false);
  const [revision, setRevision] = useState(0);
  const active = useRef(null);
  const searched = useRef(false);

  useEffect(() => {
    let current = true;
    Promise.allSettled([getAllJobs(), getSavedJobs()]).then(([all, kept]) => {
      if (!current) return;
      if (all.status === 'fulfilled' && !searched.current) setResults(all.value);
      if (kept.status === 'fulfilled') setSaved(kept.value);
      if (all.status === 'rejected' || kept.status === 'rejected') setError('Could not load the job workspace.');
      setLoading(false);
    });
    return () => { current = false; };
  }, [revision]);

  useEffect(() => () => active.current?.abort(), []);

  const search = useCallback(async (query) => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    searched.current = true;
    setSearching(true);
    setError('');
    setUnavailable(false);
    try {
      const response = await discoverJobs(query, controller.signal);
      if (controller.signal.aborted) return;
      setResults(response.jobs ?? []);
      setLoadedSearch(true);
      setUnavailable(Boolean(response.warnings?.length || response.failed_sources?.length));
    } catch (cause) {
      if (!controller.signal.aborted) setError(apiErrorMessage(cause, 'Could not search for jobs.'));
    } finally {
      if (active.current === controller && !controller.signal.aborted) setSearching(false);
    }
  }, []);

  async function update(job, action) {
    const change = { save: saveJob, unsave: unsaveJob, dismiss: dismissJob }[action];
    const changed = await change(job.id);
    setResults((current) => applyJobState(current, changed));
    setSaved((current) => applySavedJobState(current, changed));
  }

  async function add(payload) {
    const job = await addCustomJob(payload);
    setSaved((current) => applySavedJobState(current, job));
    return job;
  }

  function retry() {
    active.current?.abort();
    searched.current = false;
    setLoading(true);
    setSearching(false);
    setLoadedSearch(false);
    setUnavailable(false);
    setError('');
    setRevision((value) => value + 1);
  }

  return { results, saved, loading, searching, loadedSearch, error, unavailable, search, update, add, retry };
}
