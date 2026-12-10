import { useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowUpRight,
  Bookmark,
  BriefcaseBusiness,
  ChevronLeft,
  ChevronRight,
  Loader2,
  MapPin,
  Plus,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import { ApplicationPackModal } from './Applications';
import {
  addCustomJob,
  analyzeJobMatch,
  createApplication,
  discoverJobs,
  dismissJob,
  getAllJobs,
  getCandidateProfile,
  getSavedJobs,
  saveJob,
  unsaveJob,
} from '../services/api';
import { apiErrorMessage } from '../app/api-errors';
import { applyJobState, applySavedJobState, filterJobsByChecklist } from '../app/job-workspace';
import { StudioButton, StudioCard, StudioMotionDrawer } from '../components/studio/StudioPrimitives';
import { cn } from '../lib/utils';

const MotionDiv = motion.div;

const EMPTY_CUSTOM_JOB = { title: '', company: '', location: '', url: '', description: '' };

function PostingSource({ status }) {
  const label = {
    verified_ats: 'Employer job board',
    verified: 'Link checked',
    candidate: 'Search result',
    user_entered: 'Added manually',
  }[status];

  return label ? (
    <span className="inline-flex rounded-full border border-border px-2.5 py-1 text-xs font-semibold text-foreground">
      {label}
    </span>
  ) : null;
}

function PostingChecklist({ health }) {
  const checks = health.checks ?? [];
  const cautions = checks.filter(({ status }) => status !== 'ok');
  const details = checks.filter(({ status }) => status === 'ok');

  return (
    <section className="rounded-2xl border border-border bg-muted p-5">
      <h3 className="text-sm font-bold text-foreground">Posting checklist</h3>
      <p className="mt-1 text-sm leading-6 text-muted-foreground">
        Based on the listing text. Confirm the opening and any flagged details with the employer.
      </p>
      <dl className="mt-4 space-y-4 border-t border-border pt-4 text-sm leading-6">
        <div>
          <dt className="font-semibold text-foreground">Details to clarify</dt>
          <dd className="mt-1 text-foreground">
            {cautions.length > 0 ? (
              <ul className="list-disc space-y-1 pl-5">
                {cautions.map(({ id, label, evidence }) => (
                  <li key={id}>{evidence ? <><q>{evidence}</q>{' '}</> : null}{label}</li>
                ))}
              </ul>
            ) : 'No checklist items were flagged in the available text.'}
          </dd>
        </div>
        {details.length > 0 && (
          <div>
            <dt className="font-semibold text-foreground">Details mentioned</dt>
            <dd className="mt-1">
              <ul className="list-disc space-y-1 pl-5 text-foreground">
                {details.map(({ id, label }) => <li key={id}>{label}</li>)}
              </ul>
            </dd>
          </div>
        )}
      </dl>
    </section>
  );
}

const MatchSummary = ({ match, jobId }) => (
  <div className="mt-4 border-t border-border pt-4 text-foreground">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="text-2xl font-bold text-primary">{Math.round(match.coverage_percent)}%</p>
        <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
          Detected requirement coverage
        </p>
      </div>
      <span
        className={cn(
          'rounded-full px-2.5 py-1 text-xs font-bold',
          match.eligibility_status === 'eligible'
            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
            : match.eligibility_status === 'not_eligible'
            ? 'bg-rose-50 text-rose-700 border border-rose-200'
            : 'bg-amber-50 text-amber-700 border border-amber-200'
        )}
      >
        {{
          eligible: 'No blockers detected',
          not_eligible: 'Review possible gaps',
          needs_review: 'Needs review',
        }[match.eligibility_status] || 'Needs review'}
      </span>
    </div>
    <ul className="mt-3 space-y-1 text-xs leading-5 text-foreground">
      {match.eligibility_reasons.map((reason) => (
        <li key={reason} className="flex items-start gap-2">
          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
          <span>{reason}</span>
        </li>
      ))}
    </ul>
    <div className="mt-3 flex flex-wrap gap-2">
      {match.matched_skills.map((skill) => (
        <span
          key={skill}
          className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[11px] font-bold text-emerald-700"
        >
          Evidence: {skill}
        </span>
      ))}
      {match.missing_skills.map((skill) => (
        <span
          key={skill}
          className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-1 text-[11px] font-bold text-amber-700"
        >
          Gap: {skill}
        </span>
      ))}
    </div>
    <Link
      to={`/profile/tailor?job=${jobId}`}
      className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-xs font-bold text-primary-foreground shadow-md  hover:brightness-105 transition"
    >
      <Sparkles className="h-3.5 w-3.5" />
      <span>Tailor resume for this job</span>
    </Link>
  </div>
);

const EmptySearchState = () => (
  <div className="rounded-2xl border border-dashed border-border bg-card px-6 py-16 text-center text-foreground">
    <BriefcaseBusiness className="mx-auto h-10 w-10 text-primary" />
    <h2 className="mt-4 text-lg font-bold text-foreground">Search for your first role</h2>
    <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-muted-foreground">
      Try a clear role such as &quot;Python backend developer&quot;, choose India or a city, and select full-time or internship.
    </p>
  </div>
);

const EmptySavedState = ({ onBrowse }) => (
  <div className="rounded-2xl border border-dashed border-border bg-card px-6 py-16 text-center text-foreground">
    <Bookmark className="mx-auto h-10 w-10 text-primary" />
    <h2 className="mt-4 text-lg font-bold text-foreground">No saved jobs yet</h2>
    <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-muted-foreground">
      Save a search result or add a listing to review it later.
    </p>
    <button
      type="button"
      onClick={onBrowse}
      className="mt-5 inline-flex items-center gap-2 rounded-xl bg-muted border border-border px-4 py-2.5 text-sm font-bold text-foreground hover:border-blue-200 hover:text-foreground transition-colors cursor-pointer"
    >
      <Search className="h-4 w-4 text-primary" /> Browse search results
    </button>
  </div>
);

const JobCard = ({ job, active, onSelect, onToggleSave, onOpenPack, updatingState }) => {
  const shouldReduceMotion = useReducedMotion();
  const isSaved = job.user_state === 'saved';
  const checklistItems = job.job_health?.checks?.filter(({ status }) => status === 'flag').length ?? 0;

  return (
    <StudioCard
      interactive
      hoverLift={!shouldReduceMotion}
      onClick={onSelect}
      className={cn(
        'p-5 transition-all duration-200',
        active
          ? 'border-blue-200 bg-muted '
          : 'bg-card border border-border hover:border-blue-200'
      )}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <PostingSource status={job.verification_status} />
            {isSaved && (
              <span className="inline-flex items-center gap-1 rounded-full bg-accent border border-blue-200 px-2 py-0.5 text-[10px] font-bold text-primary">
                <Bookmark className="h-3 w-3 fill-cyan-400 text-primary" /> Saved
              </span>
            )}
          </div>

          <h3 className="mt-2.5 text-base font-bold text-foreground truncate">{job.title}</h3>
          <p className="mt-0.5 text-sm font-medium text-muted-foreground">{job.company}</p>
        </div>

        <div className="flex items-center gap-1.5 shrink-0" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={() => onToggleSave(job)}
            disabled={updatingState}
            className={cn(
              'rounded-xl p-2 transition-colors cursor-pointer border',
              isSaved
                ? 'bg-accent border-blue-200 text-primary hover:bg-accent'
                : 'border-border bg-muted text-muted-foreground hover:text-foreground hover:border-border'
            )}
            title={isSaved ? 'Unsave job' : 'Save job'}
            aria-label={isSaved ? 'Unsave job' : 'Save job'}
          >
            <Bookmark className={cn('h-4 w-4', isSaved && 'fill-cyan-400 text-primary')} />
          </button>
        </div>
      </div>

      {checklistItems > 0 && (
        <p className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-amber-700">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
          {checklistItems} {checklistItems === 1 ? 'detail' : 'details'} to clarify
        </p>
      )}

      <div className="mt-3.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted-foreground border-t border-border pt-3">
        <span className="flex items-center gap-1">
          <MapPin className="h-3.5 w-3.5 text-muted-foreground" />
          {job.location || 'Location not specified'}
        </span>
        {job.employment_type && (
          <span className="flex items-center gap-1">
            <BriefcaseBusiness className="h-3.5 w-3.5 text-muted-foreground" />
            {job.employment_type}
          </span>
        )}
      </div>

      <div
        className="mt-4 flex items-center justify-between gap-2 pt-1"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onSelect}
          className="inline-flex items-center gap-1.5 rounded-xl bg-muted border border-border px-3 py-1.5 text-xs font-semibold text-primary hover:border-blue-200 hover:bg-accent transition-colors cursor-pointer"
        >
          <span>View job details</span>
        </button>

        <button
          type="button"
          onClick={() => onOpenPack(job)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-muted px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted hover:border-slate-500 transition-colors cursor-pointer"
          title="1-Click Complete Application Pack"
        >
          <span>📦 Pack</span>
        </button>
      </div>
    </StudioCard>
  );
};

const JobInspectorContent = ({
  job,
  match,
  saving,
  updatingState,
  matching,
  onSave,
  onToggleSave,
  onDismissJob,
  onCheckMatch,
  onOpenPack,
  onClose,
  onPrev,
  onNext,
  hasPrev,
  hasNext,
}) => {
  if (!job) return null;

  const isSaved = job.user_state === 'saved';

  return (
    <article className="space-y-6 text-foreground">
      <div className="flex items-center justify-between border-b border-border pb-4">
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <button
            type="button"
            onClick={onPrev}
            disabled={!hasPrev}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted px-2.5 py-1 text-foreground hover:border-border disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Prev
          </button>
          <button
            type="button"
            onClick={onNext}
            disabled={!hasNext}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted px-2.5 py-1 text-foreground hover:border-border disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            Next <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <button
          type="button"
          onClick={onClose}
          className="rounded-xl border border-border bg-muted p-2 text-muted-foreground hover:text-foreground hover:border-border transition-colors cursor-pointer"
          aria-label="Close inspector drawer"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex flex-col justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <PostingSource status={job.verification_status} />
            {isSaved && (
              <span className="inline-flex items-center gap-1 rounded-full bg-accent border border-blue-200 px-2.5 py-0.5 text-xs font-bold text-primary">
                <Bookmark className="h-3 w-3 fill-cyan-400 text-primary" /> Saved jobs
              </span>
            )}
            {job.source && job.verification_status !== 'user_entered' && <span className="text-xs text-muted-foreground">via {job.source}</span>}
          </div>

          <h2 className="mt-3 text-2xl font-bold tracking-tight text-foreground">{job.title}</h2>
          <p className="mt-1 text-base font-semibold text-foreground">{job.company}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <StudioButton
            variant="primary"
            size="sm"
            onClick={() => onOpenPack(job)}
            title="1-Click Complete Application Pack (ATS Resume, Cover Letter, Multi-Channel Outreach Toolkit)"
            aria-label="Open 1-Click Complete Application Pack"
          >
            📦 Application Pack
          </StudioButton>

          {job.id && (
            <button
              type="button"
              onClick={() => onToggleSave(job)}
              disabled={updatingState}
              className={cn(
                'inline-flex items-center justify-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer',
                isSaved
                  ? 'border-blue-200 bg-accent text-primary hover:bg-accent'
                  : 'border-border bg-muted text-foreground hover:border-border'
              )}
              aria-label={isSaved ? 'Unsave job' : 'Save job'}
            >
              <Bookmark className={cn('h-3.5 w-3.5', isSaved && 'fill-cyan-400 text-primary')} />
              <span>{isSaved ? 'Saved' : 'Save job'}</span>
            </button>
          )}

          {job.id && (
            <button
              type="button"
              onClick={() => onDismissJob(job)}
              disabled={updatingState}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-muted px-3.5 py-2 text-xs font-semibold text-muted-foreground hover:text-foreground hover:border-border transition-colors cursor-pointer"
              aria-label="Dismiss job"
            >
              <X className="h-3.5 w-3.5" />
              <span>Dismiss</span>
            </button>
          )}

          {job.id && (
            <button
              type="button"
              onClick={() => onSave(job)}
              disabled={saving}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-primary px-3.5 py-2 text-xs font-bold text-primary-foreground shadow-md  hover:brightness-105 disabled:opacity-50 cursor-pointer"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              <span>{saving ? 'Saving…' : 'Save to applications'}</span>
            </button>
          )}

          {job.url && (
            <a
              href={job.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-muted px-3.5 py-2 text-xs font-semibold text-foreground hover:border-blue-200 hover:text-foreground transition-colors"
            >
              <span>View listing</span>
              <ArrowUpRight className="h-3.5 w-3.5 text-primary" />
            </a>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-2 text-xs font-semibold text-foreground">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-muted px-3 py-1.5">
          <MapPin className="h-3.5 w-3.5 text-primary" /> {job.location || 'Not specified'}
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-muted px-3 py-1.5">
          <BriefcaseBusiness className="h-3.5 w-3.5 text-emerald-700" /> {job.employment_type || 'Type not specified'}
        </span>
      </div>

      {job.job_health && <PostingChecklist health={job.job_health} />}

      <div className="rounded-2xl border border-border bg-muted p-5 shadow-sm">
        <h3 className="text-sm font-bold text-foreground">Job description</h3>
        <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-foreground">
          {job.description ||
            'The provider did not return a full description. Review the original listing before applying.'}
        </p>
      </div>

      <div className="rounded-2xl border border-border bg-muted p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-bold text-foreground">Explainable resume match</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Uses your latest resume and shows the evidence behind the result.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onCheckMatch(job)}
            disabled={!job.id || matching}
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-3.5 py-2 text-xs font-bold text-primary-foreground shadow-md  hover:brightness-105 disabled:opacity-50 cursor-pointer"
          >
            {matching && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>{matching ? 'Checking…' : 'Check my match'}</span>
          </button>
        </div>
        {match && <MatchSummary match={match} jobId={job.id} />}
      </div>
    </article>
  );
};

const SearchJobs = () => {
  const shouldReduceMotion = useReducedMotion();
  const [form, setForm] = useState({ query: '', location: 'India', employment_type: 'full-time' });
  const [searchResults, setSearchResults] = useState([]);
  const [savedJobs, setSavedJobs] = useState([]);
  const [activeTab, setActiveTab] = useState('search'); // 'search' | 'saved'
  const [checklistFilter, setChecklistFilter] = useState('all');
  const [selectedJob, setSelectedJob] = useState(null);
  const [isInspectorOpen, setIsInspectorOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [message, setMessage] = useState('');
  const [warnings, setWarnings] = useState([]);
  const [savingJobId, setSavingJobId] = useState(null);
  const [updatingJobId, setUpdatingJobId] = useState(null);
  const [matchingJobId, setMatchingJobId] = useState(null);
  const [matchesByJob, setMatchesByJob] = useState({});
  const [packTarget, setPackTarget] = useState(null);
  const [isPasteModalOpen, setIsPasteModalOpen] = useState(false);
  const [isSubmittingCustomJob, setIsSubmittingCustomJob] = useState(false);
  const [customJobForm, setCustomJobForm] = useState(EMPTY_CUSTOM_JOB);
  const [customJobError, setCustomJobError] = useState('');
  const customJobComplete = ['title', 'company', 'description'].every((key) => customJobForm[key].trim());

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && isPasteModalOpen && !isSubmittingCustomJob) {
        setIsPasteModalOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isPasteModalOpen, isSubmittingCustomJob]);

  useEffect(() => {
    let active = true;

    const loadInitialData = async () => {
      try {
        const [feedJobs, persistentSaved, profile] = await Promise.all([
          getAllJobs(),
          getSavedJobs(),
          getCandidateProfile(),
        ]);
        if (!active) return;
        setSearchResults(feedJobs);
        setSavedJobs(persistentSaved);
        setSelectedJob(feedJobs[0] || persistentSaved[0] || null);
        setForm({
          query: profile.target_roles?.[0] || '',
          location: profile.preferred_locations?.[0] || 'India',
          employment_type: profile.employment_types?.[0] || 'full-time',
        });
      } catch {
        if (active) setMessage('Workspace jobs could not be loaded. You can still try a new search.');
      } finally {
        if (active) setLoading(false);
      }
    };

    loadInitialData();
    return () => {
      active = false;
    };
  }, []);

  const updateForm = (event) => {
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleSearch = async (event) => {
    event.preventDefault();
    if (!form.query.trim()) return;

    setSearching(true);
    setMessage('');
    setWarnings([]);

    try {
      const result = await discoverJobs(form);
      setSearchResults(result.jobs);
      setActiveTab('search');
      const filtered = filterJobsByChecklist(result.jobs, checklistFilter);
      setSelectedJob(filtered[0] || null);
      setWarnings(result.warnings || []);

      if (result.jobs.length === 0) {
        setMessage('No current fresher job pages matched this search. Try a broader role or location.');
      }
    } catch (error) {
      setMessage(apiErrorMessage(error, 'Job search failed. Please try again.'));
    } finally {
      setSearching(false);
    }
  };

  const handlePasteJobSubmit = async (event) => {
    event.preventDefault();
    if (!customJobComplete || isSubmittingCustomJob) return;

    setIsSubmittingCustomJob(true);
    setCustomJobError('');
    try {
      const createdJob = await addCustomJob({
        title: customJobForm.title.trim(),
        company: customJobForm.company.trim(),
        location: customJobForm.location.trim() || null,
        url: customJobForm.url.trim() || null,
        description: customJobForm.description.trim(),
      });

      setSearchResults((prev) => [createdJob, ...prev]);
      setSavedJobs((prev) => applySavedJobState(prev, createdJob));
      setActiveTab('saved');
      setChecklistFilter('all');
      setSelectedJob(createdJob);
      setIsInspectorOpen(true);
      setIsPasteModalOpen(false);
      setCustomJobForm(EMPTY_CUSTOM_JOB);
      setMessage(`${createdJob.title} added to Saved jobs.`);
    } catch (error) {
      setCustomJobError(apiErrorMessage(error, 'Unable to save the job. Your entries are still here.'));
    } finally {
      setIsSubmittingCustomJob(false);
    }
  };

  const handleTabChange = (tab) => {
    setActiveTab(tab);
    const targetBase = tab === 'saved' ? savedJobs : searchResults;
    const targetList = filterJobsByChecklist(targetBase, checklistFilter);
    setSelectedJob(targetList[0] || null);
  };

  const handleChecklistFilterChange = (filter) => {
    setChecklistFilter(filter);
    const targetBase = activeTab === 'saved' ? savedJobs : searchResults;
    const targetList = filterJobsByChecklist(targetBase, filter);
    if (!targetList.some((j) => (j.id || j.url) === (selectedJob?.id || selectedJob?.url))) {
      setSelectedJob(targetList[0] || null);
    }
  };

  const addToApplications = async (job) => {
    setSavingJobId(job.id);
    setMessage('');
    try {
      await createApplication(job.id);
      setMessage(`${job.title} was added to Applications as Saved.`);
    } catch (error) {
      setMessage(apiErrorMessage(error, 'This job could not be added to Applications.'));
    } finally {
      setSavingJobId(null);
    }
  };

  const checkMatch = async (job) => {
    setMatchingJobId(job.id);
    setMessage('');
    try {
      const result = await analyzeJobMatch(job.id);
      setMatchesByJob((current) => ({ ...current, [job.id]: result }));
    } catch (matchError) {
      setMessage(apiErrorMessage(matchError, 'This match could not be analyzed.'));
    } finally {
      setMatchingJobId(null);
    }
  };

  const handleToggleSave = async (job) => {
    setUpdatingJobId(job.id);
    setMessage('');
    const isSaved = job.user_state === 'saved';

    try {
      const updated = isSaved ? await unsaveJob(job.id) : await saveJob(job.id);

      const nextSearch = applyJobState(searchResults, updated);
      const nextSaved = applySavedJobState(savedJobs, updated);

      setSearchResults(nextSearch);
      setSavedJobs(nextSaved);

      if (activeTab === 'saved' && isSaved) {
        const nextBase = nextSaved;
        const nextFiltered = filterJobsByChecklist(nextBase, checklistFilter);
        setSelectedJob(nextFiltered[0] || null);
      } else {
        setSelectedJob(updated);
      }

      setMessage(
        isSaved
          ? `${job.title} removed from Saved jobs.`
          : `${job.title} saved for later.`
      );
    } catch (stateError) {
      setMessage(apiErrorMessage(stateError, 'The job state could not be updated.'));
    } finally {
      setUpdatingJobId(null);
    }
  };

  const handleDismissJob = async (job) => {
    setUpdatingJobId(job.id);
    setMessage('');
    try {
      const updated = await dismissJob(job.id);

      const nextSearch = applyJobState(searchResults, updated);
      const nextSaved = applySavedJobState(savedJobs, updated);

      setSearchResults(nextSearch);
      setSavedJobs(nextSaved);

      const currentBase = activeTab === 'saved' ? nextSaved : nextSearch;
      const currentList = filterJobsByChecklist(currentBase, checklistFilter);
      setSelectedJob(currentList[0] || null);

      setMessage(`${job.title} was removed from this workspace.`);
    } catch (stateError) {
      setMessage(apiErrorMessage(stateError, 'The job workspace could not be updated.'));
    } finally {
      setUpdatingJobId(null);
    }
  };

  const baseJobs = activeTab === 'saved' ? savedJobs : searchResults;
  const allCount = baseJobs.length;
  const cautionCount = filterJobsByChecklist(baseJobs, 'caution').length;
  const displayedJobs = filterJobsByChecklist(baseJobs, checklistFilter);

  const selectedIndex = displayedJobs.findIndex(
    (j) => (j.id || j.url) === (selectedJob?.id || selectedJob?.url)
  );
  const hasPrev = selectedIndex > 0;
  const hasNext = selectedIndex >= 0 && selectedIndex < displayedJobs.length - 1;

  const handleSelectJob = (job) => {
    setSelectedJob(job);
    setIsInspectorOpen(true);
  };

  const handlePrev = () => {
    if (hasPrev) setSelectedJob(displayedJobs[selectedIndex - 1]);
  };

  const handleNext = () => {
    if (hasNext) setSelectedJob(displayedJobs[selectedIndex + 1]);
  };

  const checklistFilterOptions = useMemo(
    () => [
      { id: 'all', label: 'All', count: allCount },
      { id: 'caution', label: 'Details to clarify', count: cautionCount, icon: AlertTriangle },
    ],
    [allCount, cautionCount]
  );

  return (
    <div className="space-y-8 text-foreground">
      <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="mt-2.5 text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            Find jobs worth applying to
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
            Search for early-career roles or save a posting you found elsewhere. Compare its requirements with your resume before you apply.
          </p>
        </div>

        <StudioButton
          variant="primary"
          size="md"
          icon={Plus}
          onClick={() => {
            setCustomJobError('');
            setIsPasteModalOpen(true);
          }}
          className="shrink-0"
        >
          Add a job
        </StudioButton>
      </header>

      {/* Dark Studio Search Bar with luminescent query focus */}
      <form
        onSubmit={handleSearch}
        className="rounded-2xl border border-border bg-card p-4 sm:p-5 shadow-sm"
      >
        <div className="grid gap-3.5 lg:grid-cols-[1.5fr_0.8fr_0.65fr_auto]">
          <label className="space-y-1.5">
            <span className="text-xs font-bold text-foreground">Role or skills</span>
            <div className="relative">
              <Search className="absolute left-3.5 top-3.5 h-4 w-4 text-muted-foreground" />
              <input
                name="query"
                value={form.query}
                onChange={updateForm}
                placeholder="Python backend developer"
                className="h-11 w-full rounded-xl border border-border bg-muted pl-10 pr-3.5 text-sm text-foreground text-muted-foreground outline-none transition-all duration-200 focus:border-primary focus:ring-2 focus:ring-cyan-500/20 "
              />
            </div>
          </label>

          <label className="space-y-1.5">
            <span className="text-xs font-bold text-foreground">Location</span>
            <div className="relative">
              <MapPin className="absolute left-3.5 top-3.5 h-4 w-4 text-muted-foreground" />
              <input
                name="location"
                value={form.location}
                onChange={updateForm}
                placeholder="Bengaluru or India"
                className="h-11 w-full rounded-xl border border-border bg-muted pl-10 pr-3.5 text-sm text-foreground text-muted-foreground outline-none transition-all duration-200 focus:border-primary focus:ring-2 focus:ring-cyan-500/20 "
              />
            </div>
          </label>

          <label className="space-y-1.5">
            <span className="text-xs font-bold text-foreground">Type</span>
            <select
              name="employment_type"
              value={form.employment_type}
              onChange={updateForm}
              className="h-11 w-full rounded-xl border border-border bg-muted px-3.5 text-sm text-foreground outline-none transition-all duration-200 focus:border-primary focus:ring-2 focus:ring-cyan-500/20  cursor-pointer"
            >
              <option value="full-time" className="bg-muted text-foreground">Full-time</option>
              <option value="internship" className="bg-muted text-foreground">Internship</option>
              <option value="contract" className="bg-muted text-foreground">Contract</option>
            </select>
          </label>

          <button
            type="submit"
            disabled={!form.query.trim() || searching}
            className="mt-auto inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-primary px-6 text-sm font-bold text-primary-foreground shadow-sm  hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-40 transition cursor-pointer"
          >
            {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            <span>{searching ? 'Filtering…' : 'Search jobs'}</span>
          </button>
        </div>
      </form>

      {warnings.map((warning) => (
        <div
          key={warning}
          className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700 "
        >
          {warning}
        </div>
      ))}

      {message && (
        <div className="rounded-xl border border-border bg-muted px-4 py-3 text-sm text-foreground shadow-md">
          {message}
        </div>
      )}

      {/* Dedicated Workspace Navigation Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleTabChange('search')}
            className={cn(
              'flex items-center gap-2.5 rounded-xl px-4 py-2.5 text-sm font-bold transition-all cursor-pointer',
              activeTab === 'search'
                ? 'bg-accent text-primary border border-blue-200 '
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            )}
          >
            <Search className="h-4 w-4" />
            <span>Search results</span>
            {searchResults.length > 0 && (
              <span className="rounded-full bg-accent border border-blue-200 px-2 py-0.5 text-xs font-semibold text-primary">
                {searchResults.length}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => handleTabChange('saved')}
            className={cn(
              'flex items-center gap-2.5 rounded-xl px-4 py-2.5 text-sm font-bold transition-all cursor-pointer',
              activeTab === 'saved'
                ? 'bg-accent text-primary border border-blue-200 '
                : 'text-muted-foreground hover:text-foreground hover:bg-muted'
            )}
          >
            <Bookmark className="h-4 w-4" />
            <span>Saved jobs</span>
            <span className="rounded-full bg-accent border border-blue-200 px-2 py-0.5 text-xs font-semibold text-primary">
              {savedJobs.length}
            </span>
          </button>
        </div>

        {/* Animated Health Filter Tabs (layoutId="job-checklist-filter-pill") */}
        <div
          role="tablist"
          aria-label="Posting checklist filter"
          className="flex items-center gap-1.5 rounded-2xl border border-border bg-card p-1 shadow-inner"
        >
          {checklistFilterOptions.map((filter) => {
            const isSelected = checklistFilter === filter.id;
            const FilterIcon = filter.icon;
            return (
              <button
                key={filter.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => handleChecklistFilterChange(filter.id)}
                className={cn(
                  'relative flex items-center gap-2 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition-colors duration-200 outline-none select-none cursor-pointer',
                  isSelected ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {isSelected && (
                  <MotionDiv
                    layoutId="job-checklist-filter-pill"
                    className={cn(
                      'absolute inset-0 rounded-xl border shadow-sm',
                      filter.id === 'caution'
                        ? 'bg-amber-50 border-amber-200 '
                        : 'bg-accent border-blue-200 '
                    )}
                    transition={
                      shouldReduceMotion
                        ? { duration: 0 }
                        : { type: 'spring', stiffness: 380, damping: 28 }
                    }
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  {FilterIcon && <FilterIcon className="h-3.5 w-3.5" />}
                  <span>{filter.label}</span>
                  <span
                    className={cn(
                      'rounded-md px-1.5 py-0.2 text-[10px] font-bold',
                      isSelected ? 'bg-muted text-foreground' : 'bg-accent text-muted-foreground'
                    )}
                  >
                    {filter.count}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {loading ? (
        <div className="grid min-h-72 place-items-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      ) : baseJobs.length === 0 ? (
        activeTab === 'saved' ? (
          <EmptySavedState onBrowse={() => handleTabChange('search')} />
        ) : (
          <EmptySearchState />
        )
      ) : displayedJobs.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border bg-card p-10 text-center text-sm text-muted-foreground">
          No postings have checklist items to clarify.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {displayedJobs.map((job) => (
            <JobCard
              key={job.id || job.url}
              job={job}
              active={(selectedJob?.id || selectedJob?.url) === (job.id || job.url)}
              onSelect={() => handleSelectJob(job)}
              onToggleSave={handleToggleSave}
              onOpenPack={(j) => setPackTarget(j)}
              updatingState={updatingJobId === job.id}
            />
          ))}
        </div>
      )}

      {/* Slide-out Job Details Inspector Drawer wrapped in AnimatePresence */}
      <StudioMotionDrawer
        isOpen={isInspectorOpen && Boolean(selectedJob)}
        onClose={() => setIsInspectorOpen(false)}
        size="xl"
        className="sm:max-w-2xl lg:max-w-3xl"
        showClose={false}
      >
        {selectedJob && (
          <JobInspectorContent
            job={selectedJob}
            match={matchesByJob[selectedJob.id]}
            saving={savingJobId === selectedJob.id}
            updatingState={updatingJobId === selectedJob.id}
            matching={matchingJobId === selectedJob.id}
            onSave={addToApplications}
            onToggleSave={handleToggleSave}
            onDismissJob={handleDismissJob}
            onCheckMatch={checkMatch}
            onOpenPack={(j) => setPackTarget(j)}
            onClose={() => setIsInspectorOpen(false)}
            onPrev={handlePrev}
            onNext={handleNext}
            hasPrev={hasPrev}
            hasNext={hasNext}
          />
        )}
      </StudioMotionDrawer>

      {/* Application Pack Modal wrapped in AnimatePresence */}
      <AnimatePresence>
        {packTarget && (
          <MotionDiv
            key="application-pack-modal-wrapper"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <ApplicationPackModal
              job={packTarget}
              onClose={() => setPackTarget(null)}
            />
          </MotionDiv>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {isPasteModalOpen && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="paste-job-modal-title"
          >
            {/* Backdrop */}
            <MotionDiv
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 bg-black/35 backdrop-blur-sm"
              onClick={() => !isSubmittingCustomJob && setIsPasteModalOpen(false)}
              aria-hidden="true"
            />

            {/* Modal Dialog */}
            <MotionDiv
              initial={
                shouldReduceMotion ? { opacity: 0 } : { opacity: 0, scale: 0.95, y: 10 }
              }
              animate={
                shouldReduceMotion ? { opacity: 1 } : { opacity: 1, scale: 1, y: 0 }
              }
              exit={
                shouldReduceMotion ? { opacity: 0 } : { opacity: 0, scale: 0.95, y: 10 }
              }
              transition={{ type: 'spring', damping: 25, stiffness: 350 }}
              className="relative z-10 max-h-[calc(100dvh-2rem)] w-full max-w-xl overflow-y-auto rounded-2xl border border-border bg-card p-6 text-foreground shadow-sm sm:p-7"
            >
              <div className="flex items-start justify-between border-b border-border pb-4">
                <div>
                  <h2 id="paste-job-modal-title" className="text-lg font-bold text-foreground">
                    Add a job
                  </h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Save a role you found outside CareerPilot. Add the original posting link if you have it.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setIsPasteModalOpen(false)}
                  disabled={isSubmittingCustomJob}
                  className="rounded-xl p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground transition-colors cursor-pointer"
                  aria-label="Close dialog"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <form onSubmit={handlePasteJobSubmit} className="mt-5 space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block space-y-1.5">
                    <span className="text-xs font-bold text-foreground">Job title</span>
                    <input
                      type="text"
                      required
                      autoFocus
                      maxLength={200}
                      value={customJobForm.title}
                      onChange={(e) =>
                        setCustomJobForm({ ...customJobForm, title: e.target.value })
                      }
                      placeholder="e.g. Junior Backend Engineer"
                      className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-sm text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-2 focus:ring-cyan-500/20"
                    />
                  </label>

                  <label className="block space-y-1.5">
                    <span className="text-xs font-bold text-foreground">Company</span>
                    <input
                      type="text"
                      required
                      maxLength={200}
                      value={customJobForm.company}
                      onChange={(e) =>
                        setCustomJobForm({ ...customJobForm, company: e.target.value })
                      }
                      placeholder="e.g. Acme Health"
                      className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-sm text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-2 focus:ring-cyan-500/20"
                    />
                  </label>
                </div>

                <label className="block space-y-1.5">
                  <span className="text-xs font-bold text-foreground">Location (optional)</span>
                  <input
                    type="text"
                    maxLength={200}
                    value={customJobForm.location}
                    onChange={(e) =>
                      setCustomJobForm({ ...customJobForm, location: e.target.value })
                    }
                    placeholder="e.g. Remote or Bengaluru"
                    className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-sm text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-2 focus:ring-cyan-500/20"
                  />
                </label>

                <label className="block space-y-1.5">
                  <span className="text-xs font-bold text-foreground">Posting URL (optional)</span>
                  <input
                    type="url"
                    maxLength={2083}
                    value={customJobForm.url}
                    onChange={(event) => setCustomJobForm({ ...customJobForm, url: event.target.value })}
                    placeholder="https://"
                    className="h-10 w-full rounded-xl border border-border bg-muted px-3 text-sm text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-2 focus:ring-cyan-500/20"
                  />
                </label>

                <label className="block space-y-1.5">
                  <span className="text-xs font-bold text-foreground">Job description</span>
                  <textarea
                    rows={4}
                    required
                    maxLength={50000}
                    value={customJobForm.description}
                    onChange={(e) =>
                      setCustomJobForm({ ...customJobForm, description: e.target.value })
                    }
                    placeholder="Paste the responsibilities and requirements"
                    className="w-full rounded-xl border border-border bg-muted p-3 text-sm text-foreground text-muted-foreground outline-none focus:border-primary focus:ring-2 focus:ring-cyan-500/20"
                  />
                </label>

                {customJobError && <p className="text-sm text-rose-700" role="alert">{customJobError}</p>}

                <div className="flex items-center justify-end gap-3 border-t border-border pt-3">
                  <button
                    type="button"
                    onClick={() => setIsPasteModalOpen(false)}
                    disabled={isSubmittingCustomJob}
                    className="rounded-xl border border-border px-4 py-2.5 text-sm font-semibold text-muted-foreground hover:bg-muted hover:text-foreground transition-colors cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={!customJobComplete || isSubmittingCustomJob}
                    className="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-primary-foreground shadow-sm  hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-40 transition cursor-pointer"
                  >
                    {isSubmittingCustomJob ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Plus className="h-4 w-4" />
                    )}
                    <span>{isSubmittingCustomJob ? 'Saving…' : 'Save job'}</span>
                  </button>
                </div>
              </form>
            </MotionDiv>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default SearchJobs;
