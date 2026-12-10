import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, ClipboardList, Loader2, MessageSquareText } from 'lucide-react';

import { apiErrorMessage } from '../../app/api-errors';
import { isClosedApplication } from '../../app/application-pipeline';
import { computeFitReport, getApplicationAutopsy, getFitReport, getResumeDefenseStressTest } from '../../services/api';
import FitReport from './FitReport';
import { StudioMotionDrawer } from './StudioPrimitives';

const resumeSourceLabels = {
  application_version: 'Resume version linked to this application',
  application_resume: 'Original resume linked to this application',
  latest_resume: 'Latest resume in your profile',
};

const jobSourceLabels = {
  application_version: 'Job description saved with the linked resume version',
  job_posting: 'Current job description in CareerPilot',
};

function ApplicationReviewDrawer({ job, applicationId, onClose, title, load, children }) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);

  useEffect(() => {
    let active = true;
    load(applicationId).then(
      (data) => { if (active) setResult({ data }); },
      (error) => {
        if (active) setResult({ error: apiErrorMessage(error, 'Unable to load this application. Try again.') });
      },
    );
    return () => { active = false; };
  }, [applicationId, attempt, load]);

  const description = [job.title, job.company].filter(Boolean).join(' · ');
  return (
    <StudioMotionDrawer isOpen onClose={onClose} title={title} description={description} size="lg">
      {!result && (
        <p role="status" className="flex items-center gap-2 py-3 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin motion-reduce:animate-none" /> Getting your application details…
        </p>
      )}
      {result?.error && (
        <div role="alert" className="rounded-2xl border border-border bg-card p-4 text-sm">
          <p>{result.error}</p>
          <button type="button" className="mt-3 font-semibold text-primary" onClick={() => {
            setResult(null);
            setAttempt((value) => value + 1);
          }}>
            Try again
          </button>
        </div>
      )}
      {result?.data && children(result.data)}
    </StudioMotionDrawer>
  );
}

function Sources({ context }) {
  return (
    <dl className="grid gap-3 rounded-2xl bg-muted p-4 text-sm sm:grid-cols-2">
      <div>
        <dt className="font-semibold">Resume</dt>
        <dd className="mt-1 text-muted-foreground">{resumeSourceLabels[context.resume_source] || 'No resume available'}</dd>
      </div>
      <div>
        <dt className="font-semibold">Job description</dt>
        <dd className="mt-1 text-muted-foreground">{jobSourceLabels[context.job_description_source] || 'No description available'}</dd>
      </div>
    </dl>
  );
}

export function ApplicationGapReview({ job, application, onClose }) {
  const { id: applicationId, job_id: jobId, resume_id: resumeId, resume_version_id: versionId, status } = application;
  const loadReport = useCallback(async () => {
    const reference = versionId ? { job_id: jobId, resume_version_id: versionId } : { job_id: jobId, resume_id: resumeId };
    try {
      return await getFitReport(reference);
    } catch (error) {
      if (error.response?.status !== 404) throw error;
      return computeFitReport(reference);
    }
  }, [jobId, resumeId, versionId]);

  if (!isClosedApplication(status)) {
    return (
      <ApplicationReviewDrawer job={job} applicationId={applicationId} onClose={onClose} title="Resume fit" load={loadReport}>
        {(report) => <FitReport report={report} />}
      </ApplicationReviewDrawer>
    );
  }

  return (
    <ApplicationReviewDrawer job={job} applicationId={applicationId} onClose={onClose} title="Application review" load={getApplicationAutopsy}>
      {(review) => (
        <div className="space-y-6">
          <Sources context={review.context} />
          {review.mode === 'post_mortem' && (
            <section className="rounded-2xl border border-border bg-card p-4">
              <h4 className="text-sm font-semibold">Outcome</h4>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {review.outcome_summary}
              </p>
              {review.application_notes && (
                <div className="mt-3 border-t border-border pt-3">
                  <h5 className="text-sm font-semibold">Your application notes</h5>
                  <p className="mt-1 whitespace-pre-wrap break-words text-sm text-muted-foreground">{review.application_notes}</p>
                </div>
              )}
            </section>
          )}
          {review.fit_report ? <FitReport report={review.fit_report} /> : null}
          <section>
            <h4 className="flex items-center gap-2 font-semibold"><ClipboardList className="size-4 text-primary" /> Evidence to build</h4>
            {review.fit_report ? null : <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{review.summary}</p>}
            {review.gaps.length > 0 && (
              <ul className="mt-4 divide-y divide-border rounded-2xl border border-border bg-card">
                {review.gaps.map((gap) => (
                  <li key={gap.skill} className="space-y-2 px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h5 className="text-sm font-semibold">{gap.skill}</h5>
                      <span className="rounded-full bg-muted px-2.5 py-1 text-xs text-muted-foreground">
                        {gap.required ? 'Listed as required' : 'Mentioned in posting'}
                      </span>
                    </div>
                    {gap.posting_excerpt && <blockquote className="break-words text-sm leading-relaxed text-muted-foreground">{gap.posting_excerpt}</blockquote>}
                    {gap.blueprint && (
                      <Link to={gap.blueprint.url} className="inline-flex items-center gap-1 text-sm font-medium text-primary" onClick={onClose}>
                        {gap.blueprint.title} <ArrowUpRight className="size-3.5" aria-hidden="true" />
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {!review.context.resume_source && <Link className="mt-3 inline-block text-sm font-semibold text-primary" to="/profile" onClick={onClose}>Add a resume</Link>}
          </section>
        </div>
      )}
    </ApplicationReviewDrawer>
  );
}

export function ApplicationInterviewPractice({ job, application, onClose }) {
  return (
    <ApplicationReviewDrawer job={job} applicationId={application.id} onClose={onClose} title="Interview practice" load={getResumeDefenseStressTest}>
      {(practice) => (
        <div className="space-y-6">
          <Sources context={practice.context} />
          <section>
            <h4 className="flex items-center gap-2 font-semibold"><MessageSquareText className="size-4 text-primary" /> Practice questions</h4>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {practice.drill_down_questions.length
                ? 'Answer in your own words using a project you worked on. Open a question for an answer checklist.'
                : 'Add a resume or job description to generate questions for this application.'}
            </p>
            {!practice.context.resume_source && <Link className="mt-3 inline-block text-sm font-semibold text-primary" to="/profile" onClick={onClose}>Add a resume</Link>}
            <div className="mt-4 space-y-3">
              {practice.drill_down_questions.map((item) => (
                <details key={item.topic} className="rounded-2xl border border-border bg-card">
                  <summary className="cursor-pointer break-words px-4 py-3.5 text-sm font-semibold leading-relaxed">{item.question}</summary>
                  <div className="space-y-3 border-t border-border px-4 py-4 text-sm leading-relaxed">
                    {item.resume_excerpt && (
                      <div>
                        <p className="font-semibold">Resume excerpt</p>
                        <blockquote className="mt-1 break-words text-muted-foreground">{item.resume_excerpt}</blockquote>
                      </div>
                    )}
                    {item.job_excerpt && (
                      <div>
                        <p className="font-semibold">Job description excerpt</p>
                        <blockquote className="mt-1 break-words text-muted-foreground">{item.job_excerpt}</blockquote>
                      </div>
                    )}
                    <div>
                      <p className="font-semibold">What to cover</p>
                      <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
                        {item.answer_checklist.map((step) => <li key={step}>{step}</li>)}
                      </ul>
                    </div>
                  </div>
                </details>
              ))}
            </div>
          </section>
        </div>
      )}
    </ApplicationReviewDrawer>
  );
}
