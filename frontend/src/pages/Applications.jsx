import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  BriefcaseBusiness,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Columns3,
  Copy,
  Download,
  ExternalLink,
  FileText,
  GraduationCap,
  List,
  Loader2,
  Mail,
  Send,
  Shield,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';

import {
  deleteApplication,
  downloadResumeVersion,
  generateOutreach,
  getAllApplications,
  getAllResumes,
  getApplicationPack,
  getApplicationTransitions,
  getCandidateProfile,
  getResumeVersions,
  linkApplicationResume,
  updateApplicationDetails,
  updateApplicationStatus,
} from '../services/api';
import {
  canDrop,
  groupApplicationsByStatus,
  isClosedApplication,
} from '../app/application-pipeline';
import {
  StudioBadge,
  StudioButton,
  StudioCard,
} from '../components/studio/StudioPrimitives';
import { ApplicationGapReview, ApplicationInterviewPractice } from '../components/studio/ApplicationReviewDrawers';
import { cn } from '../lib/utils';
import { apiErrorMessage } from '../app/api-errors';

const MotionDiv = motion.div;

const resumeFileExtension = (blob) => blob.type.includes('wordprocessingml.document') ? 'docx' : 'pdf';

// Stage color metadata for Studio Kanban columns
const STAGE_THEMES = {
  Saved: {
    accent: 'slate',
    dotClass: 'bg-slate-400',
    borderGlow: 'hover:border-slate-500/40',
    dropHighlight: 'border-slate-400/60 bg-muted',
    description: 'Bookmarked for tailored application',
  },
  Preparing: {
    accent: 'amber',
    dotClass: 'bg-amber-400',
    borderGlow: 'hover:border-amber-200',
    dropHighlight: 'border-amber-200 bg-amber-50',
    description: 'Tailoring resume & verifying evidence',
  },
  Applied: {
    accent: 'cyan',
    dotClass: 'bg-primary',
    borderGlow: 'hover:border-blue-200',
    dropHighlight: 'border-blue-200 bg-accent',
    description: 'Application submitted',
  },
  Interview: {
    accent: 'purple',
    dotClass: 'bg-purple-400',
    borderGlow: 'hover:border-purple-200',
    dropHighlight: 'border-purple-200 bg-purple-50',
    description: 'Technical screens & loops active',
  },
  Offer: {
    accent: 'emerald',
    dotClass: 'bg-emerald-400',
    borderGlow: 'hover:border-emerald-200',
    dropHighlight: 'border-emerald-200 bg-emerald-50',
    description: 'Offer received',
  },
  Rejected: {
    accent: 'rose',
    dotClass: 'bg-rose-400',
    borderGlow: 'hover:border-rose-200',
    dropHighlight: 'border-rose-200 bg-rose-50',
    description: 'Application closed',
  },
};

const Applications = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [applications, setApplications] = useState([]);
  const [pipeline, setPipeline] = useState({ statuses: [], transitions: {} });
  const [preferredView, setPreferredView] = useState('pipeline');
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState('');
  const [pendingDeleteId, setPendingDeleteId] = useState(null);
  const [dragOverColumn, setDragOverColumn] = useState(null);
  const draggingStatus = useRef(null);
  const [toastMessage, setToastMessage] = useState(null);

  // Modals & Drawers
  const [packTarget, setPackTarget] = useState(null);
  const [outreachTarget, setOutreachTarget] = useState(null);
  const [stressTestTarget, setStressTestTarget] = useState(null);
  const [autopsyTarget, setAutopsyTarget] = useState(null);

  const shouldReduceMotion = useReducedMotion();

  const triggerToast = useCallback((msg) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage((cur) => (cur === msg ? null : cur));
    }, 2400);
  }, []);

  useEffect(() => {
    let active = true;

    const loadApplications = async () => {
      try {
        const [applicationData, transitions] = await Promise.all([
          getAllApplications(),
          getApplicationTransitions(),
        ]);
        if (!active) return;

        setApplications(applicationData);
        setPipeline(transitions);
      } catch {
        if (active) setError('Applications could not be loaded.');
      } finally {
        if (active) setLoading(false);
      }
    };

    loadApplications();
    return () => {
      active = false;
    };
  }, []);

  const linkedId = searchParams.get('application');
  const viewMode = linkedId ? 'list' : preferredView;
  const selectedApplication = linkedId
    ? applications.find((application) => application.id === linkedId)
    : applications[0];

  const selectApplication = (applicationId, replace = false) => {
    const next = new URLSearchParams(searchParams);
    if (applicationId) next.set('application', applicationId);
    else next.delete('application');
    setSearchParams(next, { replace });
  };

  const changeView = (view) => {
    setPreferredView(view);
    if (view === 'pipeline' && linkedId) selectApplication(null);
  };

  const changeApplicationStatus = async (applicationId, status) => {
    const application = applications.find(({ id }) => id === applicationId);
    if (!canDrop(application?.status, status, pipeline.transitions)) return;
    setUpdating(true);
    setError('');

    try {
      const updated = await updateApplicationStatus(applicationId, { status });
      setApplications((current) => current.map((app) => (
        app.id === updated.id ? updated : app
      )));
      triggerToast(application.status === status ? 'Interview round recorded' : `Moved application to ${status}`);
    } catch (updateError) {
      setError(apiErrorMessage(updateError, 'The application status could not be updated.'));
    } finally {
      setUpdating(false);
    }
  };

  const linkResume = async (applicationId, versionId) => {
    const updated = await linkApplicationResume(applicationId, versionId);
    setApplications((current) => current.map((application) => application.id === updated.id ? updated : application));
    triggerToast('Resume version linked');
  };

  const removeApplication = async (applicationId) => {
    setError('');
    try {
      await deleteApplication(applicationId);
      const remaining = applications.filter((application) => application.id !== applicationId);
      setApplications(remaining);
      if (linkedId === applicationId) {
        setPreferredView('list');
        selectApplication(null, true);
      }
      setPendingDeleteId(null);
      triggerToast('Application removed');
    } catch {
      setError('The application could not be deleted.');
    }
  };

  const saveApplicationPlan = async (details) => {
    if (!selectedApplication) return;
    setUpdating(true);
    setError('');
    try {
      const updated = await updateApplicationDetails(selectedApplication.id, details);
      setApplications((current) => current.map((application) => (
        application.id === updated.id ? updated : application
      )));
      triggerToast('Application action plan updated');
    } catch {
      setError('The next action and notes could not be saved.');
    } finally {
      setUpdating(false);
    }
  };

  const handleDownloadSubmittedResume = async (versionId) => {
    try {
      const blob = await downloadResumeVersion(versionId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `submitted-tailored-resume.${resumeFileExtension(blob)}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      triggerToast('Downloading submitted resume');
    } catch {
      setError('Could not download the submitted resume.');
    }
  };

  const handleDragStart = (e, application) => {
    draggingStatus.current = application.status;
    e.dataTransfer.setData('text/plain', application.id);
    e.dataTransfer.effectAllowed = 'move';
  };

  const clearDrag = () => {
    draggingStatus.current = null;
    setDragOverColumn(null);
  };

  const handleDragOver = (e, status) => {
    if (updating || !canDrop(draggingStatus.current, status, pipeline.transitions)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    if (dragOverColumn !== status) {
      setDragOverColumn(status);
    }
  };

  const handleDragLeave = (e, status) => {
    if (dragOverColumn === status) {
      setDragOverColumn(null);
    }
  };

  const handleDrop = (e, targetStatus) => {
    e.preventDefault();
    clearDrag();
    const appId = e.dataTransfer.getData('text/plain');
    if (!appId) return;

    const app = applications.find((a) => a.id === appId);
    if (!updating && canDrop(app?.status, targetStatus, pipeline.transitions)) {
      changeApplicationStatus(appId, targetStatus);
    }
  };

  if (loading) {
    return (
      <div className="grid min-h-[55vh] place-items-center">
        <div className="flex flex-col items-center gap-3 text-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-xs font-mono font-semibold uppercase tracking-wider text-muted-foreground">
            Loading applications…
          </p>
        </div>
      </div>
    );
  }

  const grouped = groupApplicationsByStatus(applications, pipeline.statuses);
  const interviewCount = (grouped.Interview || []).length;
  const offerCount = (grouped.Offer || []).length;
  const activePipelines = applications.length;

  return (
    <div className="space-y-6">
      {/* Studio Mission Deck Header */}
      <header className="flex flex-col justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-2 w-2 rounded-full bg-primary animate-pulse" />
            <p className="text-xs font-mono font-bold uppercase tracking-[0.2em] text-primary">
              Hero 2 &amp; 4 Mission Deck
            </p>
          </div>
          <h1 className="mt-2 text-3xl font-bold tracking-[-0.04em] text-foreground sm:text-4xl flex items-center gap-3">
            Applications Studio
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            Track applications, plan follow-ups, and prepare for interviews.
          </p>
        </div>

        {/* Telemetry pill & View Switcher */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="hidden lg:flex items-center gap-3 rounded-2xl bg-card border border-border px-4 py-2 text-xs font-mono">
            <span className="text-muted-foreground">Pipeline:</span>
            <span className="font-bold text-foreground">{activePipelines} Total</span>
            <span className="text-muted-foreground">·</span>
            <span className="font-bold text-purple-700">{interviewCount} Interviewing</span>
            <span className="text-muted-foreground">·</span>
            <span className="font-bold text-emerald-700">{offerCount} Offers</span>
          </div>

          <div className="inline-flex rounded-xl border border-border bg-card p-1">
            <button
              type="button"
              onClick={() => changeView('pipeline')}
              className={`relative inline-flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
                viewMode === 'pipeline' ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              {viewMode === 'pipeline' && (
                <MotionDiv
                  layoutId="application-view-pill"
                  className="absolute inset-0 rounded-lg bg-accent border border-blue-200"
                  transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                />
              )}
              <span className="relative z-10 flex items-center gap-2">
                <Columns3 className="h-3.5 w-3.5" /> Pipeline Board
              </span>
            </button>
            <button
              type="button"
              onClick={() => changeView('list')}
              className={`relative inline-flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
                viewMode === 'list' ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              {viewMode === 'list' && (
                <MotionDiv
                  layoutId="application-view-pill"
                  className="absolute inset-0 rounded-lg bg-accent border border-blue-200"
                  transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                />
              )}
              <span className="relative z-10 flex items-center gap-2">
                <List className="h-3.5 w-3.5" /> Detail View
              </span>
            </button>
          </div>
        </div>
      </header>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-700" />
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError('')}
            className="ml-auto text-xs text-rose-700 hover:text-rose-700"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Board View: Pipeline Kanban or Detail List */}
      {applications.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border bg-card px-6 py-20 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-muted border border-border text-muted-foreground">
            <BriefcaseBusiness className="h-7 w-7" />
          </div>
          <h2 className="mt-4 text-base font-bold text-foreground">No applications saved to your mission deck yet</h2>
          <p className="mx-auto mt-2 max-w-md text-xs leading-relaxed text-muted-foreground">
            Find a role or add a job description to start tracking an application.
          </p>
          <div className="mt-6">
            <Link
              to="/search-jobs"
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-xs font-bold text-primary-foreground hover:brightness-110 shadow-sm  transition"
            >
              Explore Live Tech Jobs <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      ) : viewMode === 'pipeline' ? (
        /* Studio Kanban Board */
        <div className="grid grid-cols-1 gap-4 overflow-x-auto pb-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 items-start">
          {Object.keys(grouped).map((status) => {
            const columnApps = grouped[status] || [];
            const theme = STAGE_THEMES[status] || STAGE_THEMES.Saved;
            const isTarget = dragOverColumn === status;

            return (
              <div
                key={status}
                onDragOver={(e) => handleDragOver(e, status)}
                onDragLeave={(e) => handleDragLeave(e, status)}
                onDrop={(e) => handleDrop(e, status)}
                className={cn(
                  'flex min-w-[260px] flex-col rounded-2xl border transition-all duration-200 p-3 min-h-[560px] backdrop-blur-md',
                  'bg-card border-border',
                  isTarget && cn('ring-2 ring-cyan-500/40', theme.dropHighlight)
                )}
              >
                {/* Stage Header */}
                <div className="flex items-center justify-between px-2 py-1.5 border-b border-border pb-2.5">
                  <div className="flex items-center gap-2">
                    <span className={cn('h-2 w-2 rounded-full', theme.dotClass)} />
                    <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                      {status}
                    </h3>
                  </div>
                  <span className="rounded-full bg-muted border border-border px-2 py-0.5 text-[11px] font-mono font-bold text-foreground">
                    {columnApps.length}
                  </span>
                </div>

                {/* Cards Container */}
                <div className="mt-3 flex-1 space-y-3">
                  {columnApps.map((app) => {
                    const job = app.job || {};
                    const allowedNext = pipeline.transitions[app.status] || [];

                    return (
                      <MotionDiv
                        key={app.id}
                        draggable={!updating && allowedNext.length > 0}
                        onDragStart={(e) => handleDragStart(e, app)}
                        onDragEnd={clearDrag}
                        whileHover={
                          shouldReduceMotion
                            ? undefined
                            : { y: -2.5, transition: { type: 'spring', stiffness: 450, damping: 25 } }
                        }
                        className={cn(
                          'group relative rounded-xl border bg-muted border-border p-3.5 shadow-md transition-colors cursor-grab active:cursor-grabbing',
                          'hover:border-blue-200 '
                        )}
                      >
                        {/* Title & Company */}
                        <div className="flex items-start justify-between gap-2">
                          <p className="font-bold text-sm text-foreground leading-snug line-clamp-2">
                            {job.title || 'Saved Engineering Role'}
                          </p>
                        </div>
                        <p className="mt-1 text-xs font-medium text-muted-foreground flex items-center gap-1.5">
                          <span>{job.company || 'Company'}</span>
                          {job.location && (
                            <>
                              <span className="text-muted-foreground">·</span>
                              <span className="text-[11px] text-muted-foreground">{job.location}</span>
                            </>
                          )}
                        </p>

                        {/* Next Action Pill */}
                        {app.next_action && (
                          <div className="mt-2.5 rounded-lg bg-muted p-2 text-[11px] text-foreground border border-border leading-relaxed">
                            <span className="font-bold text-primary">Next: </span>
                            {app.next_action}
                          </div>
                        )}

                        {/* Studio Action Toolkit */}
                        <div className="mt-3 flex flex-wrap items-center gap-1.5 pt-2.5 border-t border-border">
                          {/* Application Pack */}
                          <button
                            type="button"
                            onClick={() => setPackTarget({ job, application: app })}
                            className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted hover:bg-muted px-2 py-1 text-[11px] font-bold text-foreground transition cursor-pointer"
                            title="1-Click Complete Application Pack (Cover Letter + Resume + Outreach)"
                          >
                            📦 Pack
                          </button>

                          {/* Recruiter Outreach */}
                          <button
                            type="button"
                            onClick={() => setOutreachTarget({ job, application: app })}
                            className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-accent hover:bg-accent px-2 py-1 text-[11px] font-bold text-primary transition cursor-pointer"
                            title="Multi-Channel Outreach Kit (<300 LinkedIn, <200 Alumni, Cold Email)"
                          >
                            <Send className="h-3 w-3 text-primary" /> Outreach
                          </button>

                          {/* Interview practice */}
                          <button
                            type="button"
                            onClick={() => setStressTestTarget({ job, application: app })}
                            className="inline-flex items-center gap-1 rounded-lg border border-purple-200 bg-purple-50 hover:bg-purple-50 px-2 py-1 text-[11px] font-bold text-purple-700 transition cursor-pointer"
                            title="Practice interview questions for this application"
                          >
                            <Shield className="h-3 w-3 text-purple-700" /> Practice
                          </button>

                          {/* Application review */}
                          <button
                            type="button"
                            onClick={() => setAutopsyTarget({ job, application: app })}
                            className={cn(
                              'inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold transition cursor-pointer border',
                              app.status === 'Rejected'
                                ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-50'
                                : 'border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-50'
                            )}
                            title="Compare the resume and job description"
                          >
                            Review
                          </button>

                          {/* Submitted Resume PDF */}
                          {app.resume_version_id && (
                            <button
                              type="button"
                              onClick={() => handleDownloadSubmittedResume(app.resume_version_id)}
                              className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted px-2 py-1 text-[11px] font-bold text-foreground hover:bg-muted transition cursor-pointer"
                              title="Download linked resume PDF"
                            >
                              <Download className="h-3 w-3 text-muted-foreground" /> PDF
                            </button>
                          )}
                        </div>

                        {/* Quick Status Advance Arrows */}
                        {allowedNext.length > 0 && (
                          <div className="mt-2.5 flex flex-wrap items-center gap-1 pt-2 border-t border-border">
                            <span className="text-[10px] font-mono text-muted-foreground mr-0.5">Move:</span>
                            {allowedNext.map((nextSt) => (
                              <button
                                key={nextSt}
                                type="button"
                                disabled={updating}
                                onClick={() => changeApplicationStatus(app.id, nextSt)}
                                className="rounded bg-muted border border-border px-1.5 py-0.5 text-[10px] font-mono font-medium text-muted-foreground hover:text-primary hover:border-blue-200 transition disabled:opacity-50 cursor-pointer"
                              >
                                &rarr; {nextSt}
                              </button>
                            ))}
                          </div>
                        )}
                      </MotionDiv>
                    );
                  })}

                  {/* Empty Stage Placeholder */}
                  {columnApps.length === 0 && (
                    <div className="rounded-xl border border-dashed border-border p-5 text-center text-xs text-muted-foreground">
                      <p className="font-mono">No jobs in {status.toLowerCase()}</p>
                      <p className="mt-1 text-[11px] text-muted-foreground">{theme.description}</p>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        /* Studio Detail View */
        <div className="grid min-h-[38rem] overflow-hidden rounded-2xl border border-border bg-card lg:grid-cols-[0.72fr_1.28fr]">
          <section className="border-b border-border lg:border-b-0 lg:border-r">
            <div className="border-b border-border px-5 py-4 flex items-center justify-between">
              <p className="text-sm font-bold text-foreground">
                {applications.length} Saved {applications.length === 1 ? 'Application' : 'Applications'}
              </p>
              <span className="text-xs font-mono text-muted-foreground">Select to inspect</span>
            </div>
            <div className="p-2 space-y-1 overflow-y-auto max-h-[70vh]">
              {applications.map((application) => {
                const job = application.job || {};
                const active = selectedApplication?.id === application.id;
                return (
                  <button
                    key={application.id}
                    type="button"
                    onClick={() => selectApplication(application.id)}
                    aria-current={active ? 'true' : undefined}
                    className={cn(
                      'w-full rounded-xl border p-4 text-left transition-all cursor-pointer',
                      active
                        ? 'border-blue-200 bg-muted shadow-sm '
                        : 'border-transparent bg-transparent hover:bg-muted'
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-bold text-sm text-foreground">{job.title || 'Saved Role'}</p>
                        <p className="mt-1 text-xs text-muted-foreground">{job.company || 'Company unavailable'}</p>
                      </div>
                      <StatusBadge status={application.status} />
                    </div>
                    <p className="mt-2 text-[11px] font-mono text-muted-foreground">
                      Added {new Date(application.created_at).toLocaleDateString('en-IN')}
                    </p>
                  </button>
                );
              })}
            </div>
          </section>

          {linkedId && !selectedApplication ? (
            <p className="p-6 text-sm text-muted-foreground" role="status">This application is unavailable. Select another application from the list.</p>
          ) : <ApplicationDetail
            application={selectedApplication}
            job={selectedApplication?.job || {}}
            transitions={pipeline.transitions}
            updating={updating}
            pendingDelete={pendingDeleteId === selectedApplication?.id}
            onChangeStatus={(st) => changeApplicationStatus(selectedApplication.id, st)}
            onRequestDelete={setPendingDeleteId}
            onDelete={removeApplication}
            onSavePlan={saveApplicationPlan}
            onOpenPack={(job, app) => setPackTarget({ job, application: app })}
            onOpenOutreach={(job, app) => setOutreachTarget({ job, application: app })}
            onOpenStressTest={(job, app) => setStressTestTarget({ job, application: app })}
            onOpenAutopsy={(job, app) => setAutopsyTarget({ job, application: app })}
            onDownloadResume={handleDownloadSubmittedResume}
            onLinkResume={linkResume}
          />}
        </div>
      )}

      {/* Floating Toast Notification */}
      <AnimatePresence>
        {toastMessage && (
          <MotionDiv
            initial={{ opacity: 0, y: 16, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.95 }}
            transition={{ type: 'spring', stiffness: 450, damping: 25 }}
            className="fixed bottom-6 right-6 z-50 flex items-center gap-2 rounded-xl border border-emerald-200 bg-card px-4 py-2.5 text-xs font-semibold text-emerald-700 shadow-sm  backdrop-blur-md"
          >
            <Check className="h-4 w-4 text-emerald-700 shrink-0" />
            <span>{toastMessage}</span>
          </MotionDiv>
        )}
      </AnimatePresence>

      {/* Hero Modals & Drawers */}
      {packTarget && (
        <ApplicationPackModal
          job={packTarget.job}
          application={packTarget.application}
          onClose={() => setPackTarget(null)}
          onToast={triggerToast}
        />
      )}

      {outreachTarget && (
        <OutreachModal
          job={outreachTarget.job}
          application={outreachTarget.application}
          onClose={() => setOutreachTarget(null)}
          onToast={triggerToast}
        />
      )}

      {stressTestTarget && (
        <ApplicationInterviewPractice
          job={stressTestTarget.job}
          application={stressTestTarget.application}
          onClose={() => setStressTestTarget(null)}
        />
      )}

      {autopsyTarget && (
        <ApplicationGapReview
          job={autopsyTarget.job}
          application={autopsyTarget.application}
          onClose={() => setAutopsyTarget(null)}
        />
      )}
    </div>
  );
};

/* Application Detail Pane for List View */
const ApplicationDetail = ({
  application,
  job,
  transitions,
  updating,
  pendingDelete,
  onChangeStatus,
  onRequestDelete,
  onDelete,
  onSavePlan,
  onOpenPack,
  onOpenOutreach,
  onOpenStressTest,
  onOpenAutopsy,
  onDownloadResume,
  onLinkResume,
}) => {
  if (!application) return null;

  const availableStatuses = transitions[application.status] || [];

  return (
    <article className="p-5 sm:p-7 lg:p-9 space-y-7">
      <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-start border-b border-border pb-6">
        <div>
          <StatusBadge status={application.status} />
          <h2 className="mt-3 text-2xl font-bold tracking-[-0.03em] text-foreground">
            {job.title || 'Saved Engineering Position'}
          </h2>
          <p className="mt-1 font-semibold text-muted-foreground">
            {job.company || 'Company unavailable'}
          </p>
        </div>

        {/* Action Toolkit */}
        <div className="flex flex-wrap items-center gap-2">
          <StudioButton
            variant="primary"
            size="sm"
            onClick={() => onOpenPack(job, application)}
            title="1-Click Complete Application Pack"
          >
            📦 Application Pack
          </StudioButton>

          <StudioButton
            variant="secondary"
            size="sm"
            icon={Send}
            onClick={() => onOpenOutreach(job, application)}
          >
            Outreach
          </StudioButton>

          <StudioButton
            variant="secondary"
            size="sm"
            icon={Shield}
            onClick={() => onOpenStressTest(job, application)}
            title="Practice interview questions for this application"
          >
            Interview practice
          </StudioButton>

          <button
            type="button"
            onClick={() => onOpenAutopsy(job, application)}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition cursor-pointer border',
              application.status === 'Rejected'
                ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-50'
                : 'border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-50'
            )}
          >
            {isClosedApplication(application.status) ? 'Application review' : 'Fit Report'}
          </button>

          {application.resume_version_id && (
            <button
              type="button"
              onClick={() => onDownloadResume(application.resume_version_id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
            >
              <Download className="h-3.5 w-3.5 text-muted-foreground" /> Submitted Resume
            </button>
          )}

          {job.url && (
            <a
              href={job.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition"
            >
              Job URL <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          )}

          {pendingDelete ? (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => onRequestDelete(null)}
                className="rounded-xl px-3 py-1.5 text-xs font-bold text-muted-foreground hover:bg-muted cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => onDelete(application.id)}
                className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-bold text-foreground hover:bg-rose-500 cursor-pointer"
              >
                Confirm Delete
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => onRequestDelete(application.id)}
              className="rounded-xl border border-border p-2 text-muted-foreground hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 transition cursor-pointer"
              aria-label="Delete application"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Stage Advance Panel */}
      <section className="rounded-xl border border-border bg-muted p-5">
        <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-muted-foreground">
          Advance Application Milestone
        </h3>
        {availableStatuses.length > 0 ? (
          <div className="mt-3 flex flex-wrap gap-2">
            {availableStatuses.map((status) => (
              <button
                key={status}
                type="button"
                onClick={() => onChangeStatus(status)}
                disabled={updating}
                className="rounded-lg border border-border bg-card px-3 py-2 text-xs font-semibold text-foreground hover:border-blue-200 hover:text-primary disabled:opacity-50 transition cursor-pointer"
              >
                {status === application.status ? 'Record another interview round' : `Move to ${status}`}
              </button>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-xs text-muted-foreground">No status changes are available.</p>
        )}
      </section>

      <ResumeVersionLink key={application.id} application={application} onLink={onLinkResume} />

      {/* Application Plan & Notes */}
      <ApplicationPlan
        key={application.id}
        application={application}
        saving={updating}
        onSave={onSavePlan}
      />

      {/* Timeline */}
      <section className="pt-2">
        <div className="flex items-center gap-2">
          <CalendarDays className="h-4 w-4 text-primary" />
          <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-muted-foreground">
            Pipeline History Timeline
          </h3>
        </div>
        <div className="mt-4 space-y-4 border-l border-border pl-5">
          {(application.timeline || []).slice().reverse().map((event, index) => (
            <div key={`${event.created_at}-${index}`} className="relative">
              <span className="absolute -left-[1.45rem] top-1.5 h-2 w-2 rounded-full bg-primary ring-4 ring-cyan-500/20" />
              <p className="text-sm font-bold text-foreground">
                {{ resume_linked: 'Resume version linked', interview_round: 'Interview round recorded' }[event.event] || event.status}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground font-mono">
                Changed by {event.source === 'user' ? 'you' : event.source} · {new Date(event.created_at).toLocaleString('en-IN')}
              </p>
            </div>
          ))}
        </div>
      </section>
    </article>
  );
};

function ResumeVersionLink({ application, onLink }) {
  const [showPicker, setShowPicker] = useState(false);
  const [versions, setVersions] = useState(null);
  const [versionId, setVersionId] = useState(application.resume_version_id || '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const openPicker = async () => {
    setShowPicker(true);
    setVersions(null);
    setError('');
    try {
      const available = await getResumeVersions();
      setVersions(available.filter((version) => version.approval_status === 'approved'
        && (!version.job_id || version.job_id === application.job_id)));
    } catch (loadError) {
      setVersions([]);
      setError(apiErrorMessage(loadError, 'Approved resume versions could not be loaded.'));
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!versionId) return;
    setSaving(true);
    setError('');
    try {
      await onLink(application.id, versionId);
      setShowPicker(false);
    } catch (linkError) {
      setError(apiErrorMessage(linkError, 'This resume version could not be linked.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="rounded-xl border border-border bg-muted p-5">
      <h3 className="text-sm font-semibold">Resume version</h3>
      {showPicker ? (
        <form className="mt-3 space-y-3" onSubmit={submit}>
          {versions === null ? <p role="status" className="text-sm text-muted-foreground">Loading approved versions…</p> : null}
          {versions?.length ? (
            <label className="block space-y-1 text-sm">
              <span>Choose an approved version</span>
              <select value={versionId} onChange={(event) => setVersionId(event.target.value)} className="block w-full rounded-lg border border-border bg-card p-2">
                <option value="">Select a resume version</option>
                {versions.map((version) => (
                  <option key={version.id} value={version.id}>
                    {new Date(version.approved_at || version.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
                    {version.id === application.resume_version_id ? ' · Linked' : ''}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {!error && versions?.length === 0 ? (
            <Link to="/profile/tailor" className="block text-sm text-primary">Approve a version in Resume Studio</Link>
          ) : null}
          {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
          <div className="flex flex-wrap gap-3">
            <button type="submit" disabled={saving || !versions?.some(({ id }) => id === versionId) || versionId === application.resume_version_id}
              className="rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50">
              {saving ? 'Linking…' : 'Link version'}
            </button>
            <button type="button" onClick={() => setShowPicker(false)} disabled={saving} className="text-xs font-semibold">
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <button type="button" className="mt-2 text-sm font-semibold text-primary" onClick={openPicker}>
          {application.resume_version_id ? 'Change linked resume' : 'Link an approved resume'}
        </button>
      )}
    </section>
  );
}

/* Application Action Plan Form */
const ApplicationPlan = ({ application, saving, onSave }) => {
  const [nextAction, setNextAction] = useState(application.next_action || '');
  const [notes, setNotes] = useState(application.notes || '');
  const [deadline, setDeadline] = useState(toDateInput(application.deadline));
  const [editedFollowUp, setFollowUp] = useState(null);
  const followUp = editedFollowUp ?? toDateInput(application.follow_up_at);

  const save = () => {
    onSave({
      next_action: nextAction || null,
      notes: notes || null,
      deadline: deadline ? `${deadline}T12:00:00` : null,
      follow_up_at: followUp ? `${followUp}T12:00:00` : null,
    });
  };

  return (
    <section className="border-t border-border pt-7">
      <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-muted-foreground">
        Execution Plan &amp; Recruiter Notes
      </h3>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="space-y-1.5 sm:col-span-2">
          <span className="text-xs font-semibold text-foreground">Next Action Item</span>
          <input
            value={nextAction}
            onChange={(event) => setNextAction(event.target.value)}
            placeholder="e.g. Verify GitHub repo proof, complete technical take-home, send alumni follow-up..."
            className="h-10 w-full rounded-xl border border-border bg-canvas px-3 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
          />
        </label>
        <label className="space-y-1.5">
          <span className="text-xs font-semibold text-foreground">Submission / Milestone Deadline</span>
          <input
            type="date"
            value={deadline}
            onChange={(event) => setDeadline(event.target.value)}
            className="h-10 w-full rounded-xl border border-border bg-canvas px-3 text-xs text-foreground focus:border-primary focus:outline-none"
          />
        </label>
        <label className="space-y-1.5">
          <span className="text-xs font-semibold text-foreground">Outreach Follow-up Target</span>
          <input
            type="date"
            value={followUp}
            onChange={(event) => setFollowUp(event.target.value)}
            className="h-10 w-full rounded-xl border border-border bg-canvas px-3 text-xs text-foreground focus:border-primary focus:outline-none"
          />
        </label>
        <label className="space-y-1.5 sm:col-span-2">
          <span className="text-xs font-semibold text-foreground">Recruiter Context &amp; Interview Questions</span>
          <textarea
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            rows={3}
            placeholder="Recruiter name, referral source, interviewer topics, salary range discussions..."
            className="w-full rounded-xl border border-border bg-canvas p-3 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
          />
        </label>
      </div>
      <button
        type="button"
        onClick={save}
        disabled={saving}
        className="mt-3.5 inline-flex items-center gap-2 rounded-xl bg-primary hover:bg-primary/90 px-4 py-2 text-xs font-bold text-primary-foreground transition cursor-pointer disabled:opacity-50"
      >
        {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
        {saving ? 'Saving...' : 'Save Milestone Details'}
      </button>
    </section>
  );
};

/* =========================================================================
   MULTI-CHANNEL OUTREACH PACK MODAL
   ========================================================================= */
const OutreachModal = ({ job, onClose, onToast }) => {
  const [recruiterName, setRecruiterName] = useState('');
  const [loading, setLoading] = useState(true);
  const [packageData, setPackageData] = useState(null);
  const [copiedKey, setCopiedKey] = useState(null);
  const [activeTab, setActiveTab] = useState('linkedin');

  const shouldReduceMotion = useReducedMotion();

  const [error, setError] = useState('');
  const [submittedName, setSubmittedName] = useState('');
  const [requestId, setRequestId] = useState(0);

  useEffect(() => {
    let active = true;
    generateOutreach({
      job_title: job.title || '',
      company_name: job.company || '',
      recruiter_name: submittedName || null,
    }).then((data) => {
      if (active) setPackageData(data);
    }).catch(() => {
      if (active) setError('Could not load outreach drafts. Try again.');
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [job.title, job.company, submittedName, requestId]);

  const fetchOutreach = () => {
    setLoading(true);
    setError('');
    setSubmittedName(recruiterName.trim());
    setRequestId((value) => value + 1);
  };

  const copyToClipboard = (text, key, label) => {
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text);
    }
    setCopiedKey(key);
    onToast?.(label || 'Copied to clipboard');
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const linkedinLength = (packageData?.linkedin_note || '').length;
  const alumniLength = (packageData?.alumni_note || '').length;
  const emailFullText = packageData
    ? `Subject: ${packageData.cold_email.subject}\n\n${packageData.cold_email.body}`
    : '';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 backdrop-blur-md p-4">
      <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-card border border-border p-6 shadow-sm text-foreground">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-accent border border-blue-200 text-lg">
              ✉️
            </span>
            <div>
              <h2 className="text-lg font-bold text-foreground">Multi-Channel Outreach Pack</h2>
              <p className="text-xs text-muted-foreground font-medium">
                {job.title} · {job.company}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Recruiter Name Personalization Form */}
        <div className="mt-4 flex gap-2">
          <input
            type="text"
            placeholder="Recruiter's Name (optional, e.g. Sarah Connor)"
            value={recruiterName}
            onChange={(e) => setRecruiterName(e.target.value)}
            className="flex-1 rounded-xl border border-border bg-canvas px-3.5 py-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
          />
          <button
            type="button"
            onClick={fetchOutreach}
            disabled={loading}
            className="rounded-xl bg-primary hover:bg-primary/90 px-4 py-2 text-xs font-bold text-primary-foreground disabled:opacity-50 transition cursor-pointer"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Personalize'}
          </button>
        </div>

        {error && <p className="mt-3 text-sm text-rose-700" role="alert">{error}</p>}
        {packageData && (
          <div className="mt-5 space-y-5">
            {/* Studio Tab Switcher with layoutId Indicator */}
            <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-canvas border border-border p-1">
              <button
                type="button"
                onClick={() => setActiveTab('linkedin')}
                className={cn(
                  'relative px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                  activeTab === 'linkedin' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {activeTab === 'linkedin' && (
                  <MotionDiv
                    layoutId="outreach-channel-tab"
                    className="absolute inset-0 rounded-lg bg-emerald-50 border border-emerald-200"
                    transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  <span>💼</span> LinkedIn Note (&lt;300)
                </span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('alumni')}
                className={cn(
                  'relative px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                  activeTab === 'alumni' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {activeTab === 'alumni' && (
                  <MotionDiv
                    layoutId="outreach-channel-tab"
                    className="absolute inset-0 rounded-lg bg-indigo-50 border border-indigo-200"
                    transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  <GraduationCap className="h-3.5 w-3.5" /> Alumni Chat (&lt;200)
                </span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('cold_email')}
                className={cn(
                  'relative px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                  activeTab === 'cold_email' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {activeTab === 'cold_email' && (
                  <MotionDiv
                    layoutId="outreach-channel-tab"
                    className="absolute inset-0 rounded-lg bg-accent border border-blue-200"
                    transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  <Mail className="h-3.5 w-3.5" /> Cold Email Pitch
                </span>
              </button>
            </div>

            {/* TAB 1: LinkedIn Note */}
            {activeTab === 'linkedin' && (
              <div className="rounded-xl border border-border bg-muted p-4.5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                    LinkedIn Connection Request
                  </span>
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        'rounded-full px-2.5 py-0.5 text-xs font-mono font-bold border',
                        linkedinLength <= 300
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : 'bg-rose-50 text-rose-700 border-rose-200'
                      )}
                    >
                      {linkedinLength} / 300 chars
                    </span>
                    <span className="text-[11px] font-mono text-muted-foreground">
                      {300 - linkedinLength >= 0 ? `${300 - linkedinLength} left` : `${linkedinLength - 300} over limit`}
                    </span>
                  </div>
                </div>

                <p className="text-xs leading-relaxed text-foreground bg-muted p-3.5 rounded-xl border border-border font-mono">
                  {packageData.linkedin_note}
                </p>

                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => copyToClipboard(packageData.linkedin_note, 'linkedin', 'Copied LinkedIn note to clipboard!')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3.5 py-2 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                  >
                    {copiedKey === 'linkedin' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5 text-muted-foreground" />}
                    {copiedKey === 'linkedin' ? 'Copied to Clipboard' : 'Copy LinkedIn Note'}
                  </button>
                </div>
              </div>
            )}

            {/* TAB 2: Alumni Note */}
            {activeTab === 'alumni' && (
              <div className="rounded-xl border border-border bg-muted p-4.5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                    Alumni &amp; Peer Warm Opener
                  </span>
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        'rounded-full px-2.5 py-0.5 text-xs font-mono font-bold border',
                        alumniLength <= 200
                          ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                          : 'bg-rose-50 text-rose-700 border-rose-200'
                      )}
                    >
                      {alumniLength} / 200 chars
                    </span>
                    <span className="text-[11px] font-mono text-muted-foreground">
                      {200 - alumniLength >= 0 ? `${200 - alumniLength} left` : `${alumniLength - 200} over limit`}
                    </span>
                  </div>
                </div>

                <p className="text-xs leading-relaxed text-foreground bg-muted p-3.5 rounded-xl border border-border font-mono">
                  {packageData.alumni_note}
                </p>

                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => copyToClipboard(packageData.alumni_note, 'alumni', 'Copied Alumni note to clipboard!')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3.5 py-2 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                  >
                    {copiedKey === 'alumni' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5 text-muted-foreground" />}
                    {copiedKey === 'alumni' ? 'Copied to Clipboard' : 'Copy Alumni Opener'}
                  </button>
                </div>
              </div>
            )}

            {/* TAB 3: Cold Email Pitch */}
            {activeTab === 'cold_email' && (
              <div className="rounded-xl border border-border bg-muted p-4.5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono font-bold uppercase tracking-wider text-foreground">
                    Cold Email / InMail Pitch
                  </span>
                  <button
                    type="button"
                    onClick={() => copyToClipboard(emailFullText, 'email_full', 'Copied full email pitch!')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-accent px-3 py-1.5 text-xs font-bold text-primary hover:bg-accent transition cursor-pointer"
                  >
                    {copiedKey === 'email_full' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedKey === 'email_full' ? 'Copied Full Email' : 'Copy Full Email'}
                  </button>
                </div>

                <div className="rounded-lg bg-muted border border-border p-3 text-xs space-y-1">
                  <p className="text-muted-foreground font-mono">
                    <span className="text-muted-foreground font-bold uppercase">Subject:</span>{' '}
                    <span className="text-foreground">{packageData.cold_email.subject}</span>
                  </p>
                </div>

                <pre className="whitespace-pre-wrap rounded-xl border border-border bg-muted p-3.5 font-sans text-xs leading-relaxed text-foreground">
                  {packageData.cold_email.body}
                </pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

/* =========================================================================
   APPLICATION PACK MODAL (EXPORTED FOR SearchJobs.jsx)
   ========================================================================= */
export const ApplicationPackModal = ({ job, application, onClose, onToast }) => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [packData, setPackData] = useState(null);
  const [resumeText, setResumeText] = useState('');
  const [candidateName, setCandidateName] = useState('Candidate');
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [copiedKey, setCopiedKey] = useState(null);
  const [screeningDrawerOpen, setScreeningDrawerOpen] = useState(true);
  const [outreachTab, setOutreachTab] = useState('linkedin');

  const shouldReduceMotion = useReducedMotion();

  useEffect(() => {
    let active = true;

    const loadPack = async () => {
      setLoading(true);
      setError('');
      try {
        const [profile, resumes, versions] = await Promise.all([
          getCandidateProfile().catch(() => ({})),
          getAllResumes(),
          application?.resume_version_id ? getResumeVersions(application.resume_id) : [],
        ]);

        if (!active) return;

        const targetResumeId = application?.resume_id;
        const matchedResume = targetResumeId
          ? resumes.find((r) => r.id === targetResumeId)
          : resumes[0];
        const linkedVersion = versions.find((version) => version.id === application?.resume_version_id);
        if (application?.resume_version_id && !linkedVersion?.content) {
          throw new Error('The linked resume version is unavailable.');
        }
        const effectiveResume = linkedVersion?.content || matchedResume?.raw_text || '';
        const name = (profile?.full_name || '').trim() ||
          (effectiveResume ? effectiveResume.trim().split('\n')[0].replace(/[^a-zA-Z\s.-]/g, '').trim() : '') ||
          'Candidate';

        setResumeText(effectiveResume);
        setCandidateName(name);

        const pack = await getApplicationPack({
          candidate_name: name,
          resume_text: effectiveResume,
          job_title: job?.title || 'Software Engineer',
          company: job?.company || 'Company',
          job_description: job?.description || '',
        });

        if (active) {
          setPackData(pack);
        }
      } catch (err) {
        if (active) {
          setError(apiErrorMessage(err, err.message || 'Failed to assemble application pack.'));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    loadPack();

    return () => {
      active = false;
    };
  }, [job, application?.resume_id, application?.resume_version_id]);

  const copyToClipboard = (text, key, label) => {
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text);
    }
    setCopiedKey(key);
    onToast?.(label || 'Copied to clipboard');
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleDownloadPdf = async () => {
    if (!application?.resume_version_id) {
      setError('Link an approved resume version to this application to download it.');
      return;
    }
    setDownloadingPdf(true);
    try {
      const fileBlob = await downloadResumeVersion(application.resume_version_id);

      const url = window.URL.createObjectURL(fileBlob);
      const link = document.createElement('a');
      const safeName = candidateName.replace(/[^a-zA-Z0-9_-]/g, '_').replace(/^_+|_+$/g, '') || 'Candidate';
      link.href = url;
      link.download = `${safeName}_submitted_resume.${resumeFileExtension(fileBlob)}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      onToast?.('Resume downloaded');
    } catch {
      setError('Could not download the submitted resume.');
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handleDownloadCoverLetter = () => {
    if (!packData?.cover_letter_text) return;
    const blob = new Blob([packData.cover_letter_text], { type: 'text/plain;charset=utf-8' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const safeCompany = (job?.company || 'Company').replace(/[^a-zA-Z0-9_-]/g, '_');
    link.download = `${safeCompany}_Tailored_Cover_Letter.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
    onToast?.('Tailored Cover Letter saved');
  };

  const linkedinLength = (packData?.outreach_note_300 || '').length;
  const alumniLength = (packData?.alumni_casual_note || '').length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 backdrop-blur-md p-4">
      <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-card border border-border p-6 shadow-sm text-foreground">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-border pb-4">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-accent border border-blue-200 text-lg">
              📦
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-bold text-foreground">Application drafts</h2>
                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-mono font-bold text-emerald-700">
                  Review before sharing
                </span>
              </div>
              <p className="text-xs text-muted-foreground font-medium">
                {job?.title || 'Engineering Role'} · {job?.company || 'Target Company'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {loading ? (
          <div className="grid min-h-[40vh] place-items-center">
            <div className="text-center">
              <Loader2 className="mx-auto h-8 w-8 animate-spin text-primary" />
              <p className="mt-3 text-xs font-mono font-bold uppercase tracking-wider text-muted-foreground">
                Generating truth-guarded cover letter, outreach &amp; screening prompts...
              </p>
            </div>
          </div>
        ) : error ? (
          <div className="mt-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
            {error}
          </div>
        ) : packData && (
          <div className="mt-5 space-y-6">
            {/* Top Bar: 1-Click Harvard ATS PDF */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 rounded-xl border border-border bg-muted p-4">
              <div>
                <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                  <FileText className="h-4 w-4 text-primary" />
                  Harvard ATS-Formatted Resume
                </h3>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Single-column standard ATS template optimized for screening software.
                </p>
              </div>
              <button
                type="button"
                onClick={handleDownloadPdf}
                disabled={downloadingPdf || !resumeText.trim()}
                className="inline-flex items-center gap-2 rounded-xl bg-primary hover:bg-primary/90 px-4 py-2.5 text-xs font-bold text-primary-foreground transition disabled:opacity-50 shrink-0 cursor-pointer"
              >
                {downloadingPdf ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                {downloadingPdf ? 'Generating PDF...' : 'Download Harvard ATS PDF'}
              </button>
            </div>

            {/* Tailored Cover Letter */}
            <div className="rounded-xl border border-border bg-muted p-5 shadow-xs">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border pb-3">
                <div>
                  <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-primary" />
                    Truth-Guarded Tailored Cover Letter
                  </h3>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    3-paragraph letter grounded exclusively in your verified technical skills.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => copyToClipboard(packData.cover_letter_text, 'cover_letter', 'Copied cover letter')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                  >
                    {copiedKey === 'cover_letter' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5 text-muted-foreground" />}
                    {copiedKey === 'cover_letter' ? 'Copied Letter' : 'Copy Letter'}
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadCoverLetter}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                  >
                    <Download className="h-3.5 w-3.5 text-muted-foreground" />
                    Download .txt
                  </button>
                </div>
              </div>
              <pre className="mt-4 whitespace-pre-wrap rounded-xl border border-border bg-muted p-4 font-sans text-xs leading-relaxed text-foreground">
                {packData.cover_letter_text}
              </pre>
            </div>

            {/* Multi-Channel Outreach Toolkit */}
            <div className="rounded-xl border border-border bg-muted p-5 shadow-xs space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border pb-3">
                <div>
                  <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                    <Send className="h-4 w-4 text-primary" />
                    Multi-Channel Outreach Toolkit
                  </h3>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    High-conversion outreach tailored for each networking and recruiting channel.
                  </p>
                </div>

                {/* Tab Switcher */}
                <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-canvas border border-border p-1">
                  <button
                    type="button"
                    onClick={() => setOutreachTab('linkedin')}
                    className={cn(
                      'relative px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                      outreachTab === 'linkedin' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {outreachTab === 'linkedin' && (
                      <MotionDiv
                        layoutId="pack-outreach-tab"
                        className="absolute inset-0 rounded-lg bg-emerald-50 border border-emerald-200"
                        transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                      />
                    )}
                    <span className="relative z-10 flex items-center gap-1.5">
                      <span>💼</span> LinkedIn (&lt;300)
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setOutreachTab('alumni')}
                    className={cn(
                      'relative px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                      outreachTab === 'alumni' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {outreachTab === 'alumni' && (
                      <MotionDiv
                        layoutId="pack-outreach-tab"
                        className="absolute inset-0 rounded-lg bg-indigo-50 border border-indigo-200"
                        transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                      />
                    )}
                    <span className="relative z-10 flex items-center gap-1.5">
                      <span>🎓</span> Alumni (&lt;200)
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setOutreachTab('cold_email')}
                    className={cn(
                      'relative px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors',
                      outreachTab === 'cold_email' ? 'text-foreground font-bold' : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {outreachTab === 'cold_email' && (
                      <MotionDiv
                        layoutId="pack-outreach-tab"
                        className="absolute inset-0 rounded-lg bg-accent border border-blue-200"
                        transition={shouldReduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 28 }}
                      />
                    )}
                    <span className="relative z-10 flex items-center gap-1.5">
                      <span>✉️</span> Cold Email
                    </span>
                  </button>
                </div>
              </div>

              {/* Tab 1: LinkedIn Note */}
              {outreachTab === 'linkedin' && (
                <div className="space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <span className="text-xs font-mono text-muted-foreground">
                      Standard LinkedIn connection invitation limit
                    </span>
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'rounded-full px-2.5 py-0.5 text-xs font-mono font-bold border',
                          linkedinLength <= 300
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-rose-50 text-rose-700 border-rose-200'
                        )}
                      >
                        {linkedinLength} / 300 chars
                      </span>
                      <button
                        type="button"
                        onClick={() => copyToClipboard(packData.outreach_note_300, 'pack-linkedin', 'Copied LinkedIn note')}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                      >
                        {copiedKey === 'pack-linkedin' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5 text-muted-foreground" />}
                        {copiedKey === 'pack-linkedin' ? 'Copied Note' : 'Copy Note'}
                      </button>
                    </div>
                  </div>
                  <p className="rounded-xl border border-border bg-muted p-3.5 font-mono text-xs leading-relaxed text-foreground">
                    {packData.outreach_note_300}
                  </p>
                </div>
              )}

              {/* Tab 2: Alumni Chat */}
              {outreachTab === 'alumni' && (
                <div className="space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <span className="text-xs font-mono text-muted-foreground">
                      Low-friction mutual alumni or peer conversation starter
                    </span>
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'rounded-full px-2.5 py-0.5 text-xs font-mono font-bold border',
                          alumniLength <= 200
                            ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                            : 'bg-rose-50 text-rose-700 border-rose-200'
                        )}
                      >
                        {alumniLength} / 200 chars
                      </span>
                      <button
                        type="button"
                        onClick={() => copyToClipboard(packData.alumni_casual_note, 'pack-alumni', 'Copied Alumni note')}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs font-bold text-foreground hover:bg-muted transition cursor-pointer"
                      >
                        {copiedKey === 'pack-alumni' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5 text-muted-foreground" />}
                        {copiedKey === 'pack-alumni' ? 'Copied Note' : 'Copy Note'}
                      </button>
                    </div>
                  </div>
                  <p className="rounded-xl border border-border bg-muted p-3.5 font-mono text-xs leading-relaxed text-foreground">
                    {packData.alumni_casual_note}
                  </p>
                </div>
              )}

              {/* Tab 3: Cold Email Pitch */}
              {outreachTab === 'cold_email' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-muted-foreground">
                      Full pitch with subject line and 2 focused paragraphs
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        const full = `Subject: ${packData.cold_email_pitch?.subject || ''}\n\n${packData.cold_email_pitch?.body || ''}`;
                        copyToClipboard(full, 'pack-cold_email_full', 'Copied full email pitch');
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-accent px-3 py-1.5 text-xs font-bold text-primary hover:bg-accent transition cursor-pointer"
                    >
                      {copiedKey === 'pack-cold_email_full' ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5" />}
                      {copiedKey === 'pack-cold_email_full' ? 'Copied Full Email' : 'Copy Full Email'}
                    </button>
                  </div>

                  {/* Subject Line */}
                  <div className="rounded-xl border border-border bg-muted p-3">
                    <p className="text-[11px] font-mono text-muted-foreground mb-1">Subject Line:</p>
                    <p className="font-mono text-xs font-semibold text-foreground">
                      {packData.cold_email_pitch?.subject}
                    </p>
                  </div>

                  {/* Body */}
                  <pre className="whitespace-pre-wrap rounded-xl border border-border bg-muted p-3.5 font-sans text-xs leading-relaxed text-foreground">
                    {packData.cold_email_pitch?.body}
                  </pre>
                </div>
              )}
            </div>

            {/* Screening Prompts Drawer */}
            <div className="rounded-xl border border-border bg-muted p-5 shadow-xs">
              <button
                type="button"
                onClick={() => setScreeningDrawerOpen(!screeningDrawerOpen)}
                className="flex w-full items-center justify-between text-left cursor-pointer"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-foreground">
                      High-Frequency ATS Screening Questions &amp; Answers
                    </h3>
                    <span className="rounded-full bg-muted border border-border px-2.5 py-0.5 text-xs font-mono font-bold text-foreground">
                      {packData.screening_answers?.length || 0} Questions
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    Grounded answers tailored to your tech stack for 1-click ATS application form pasting.
                  </p>
                </div>
                {screeningDrawerOpen ? (
                  <ChevronUp className="h-5 w-5 text-muted-foreground" />
                ) : (
                  <ChevronDown className="h-5 w-5 text-muted-foreground" />
                )}
              </button>

              {screeningDrawerOpen && (
                <div className="mt-4 space-y-3 pt-3 border-t border-border">
                  {(packData.screening_answers || []).map((item, index) => (
                    <div key={index} className="rounded-xl border border-border bg-muted p-3.5 space-y-2">
                      <div className="flex items-start justify-between gap-3">
                        <p className="text-xs font-bold text-foreground">
                          {item.question}
                        </p>
                        <button
                          type="button"
                          onClick={() => copyToClipboard(item.answer, `screen-${index}`, 'Copied screening prompt')}
                          className="inline-flex items-center gap-1 rounded-md border border-border bg-muted px-2 py-1 text-[11px] font-bold text-foreground hover:bg-muted transition shrink-0 cursor-pointer"
                        >
                          {copiedKey === `screen-${index}` ? (
                            <>
                              <Check className="h-3 w-3 text-emerald-700" /> Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3 text-muted-foreground" /> Copy Answer
                            </>
                          )}
                        </button>
                      </div>
                      <p className="text-xs leading-relaxed text-foreground bg-card p-2.5 rounded-lg border border-border">
                        {item.answer}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

const toDateInput = (value) => (value ? new Date(value).toISOString().slice(0, 10) : '');

const StatusBadge = ({ status }) => {
  const theme = STAGE_THEMES[status] || STAGE_THEMES.Saved;
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-mono font-bold select-none',
        'bg-muted border-border text-foreground'
      )}
    >
      <span className={cn('h-1.5 w-1.5 rounded-full', theme.dotClass)} />
      {status || 'Saved'}
    </span>
  );
};

export default Applications;
