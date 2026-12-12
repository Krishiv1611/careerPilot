import axios from 'axios';
import { resolveApiBase } from '../app/api-base.js';
import { buildLoginRedirect, shouldRedirectOn401 } from '../app/auth-redirect.js';

const API_URL = resolveApiBase(import.meta.env);

const api = axios.create({
    baseURL: API_URL,
    withCredentials: true,
    headers: {
        'Content-Type': 'application/json',
    },
});

// A 401 on any app call means the session ended (expired, logged out elsewhere,
// or password reset): send the user to sign in and bring them back afterwards.
api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (
            error?.response?.status === 401
            && typeof window !== 'undefined'
            && shouldRedirectOn401(error.config?.url, window.location.pathname, error.config?.method)
        ) {
            window.location.assign(buildLoginRedirect(window.location.pathname, window.location.search));
        }
        return Promise.reject(error);
    },
);

export const uploadResume = async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post('/resume/upload', formData, {
        headers: {
            'Content-Type': 'multipart/form-data',
        },
    });
    return response.data;
};

export const getAllResumes = async () => {
    const response = await api.get('/resume/all');
    return response.data;
};

export const deleteResume = async (resumeId) => {
    const response = await api.delete(`/resume/${resumeId}`);
    return response.data;
};

export const getAllJobs = async () => {
    const response = await api.get('/jobs/all');
    return response.data;
};

export const saveJob = async (jobId) => {
    const response = await api.post(`/jobs/${jobId}/save`);
    return response.data;
};

export const addCustomJob = async (jobPayload) => {
    const response = await api.post('/jobs/custom', jobPayload);
    return response.data;
};

export const captureJob = async (payload) => (await api.post('/jobs/capture', payload)).data;

export const dismissJob = async (jobId) => {
    const response = await api.post(`/jobs/${jobId}/dismiss`);
    return response.data;
};

export const discoverJobs = async (search, signal) => {
    const response = await api.post('/discovery/search', search, { signal });
    return response.data;
};

export const getFeed = async (days = 7) => (await api.get('/feed', { params: { days } })).data;
export const getSavedSearches = async () => (await api.get('/saved-searches')).data;
export const saveSearch = async (query, alert = true) => (await api.post('/saved-searches', { query, alert })).data;
export const removeSavedSearch = async (id) => api.delete(`/saved-searches/${encodeURIComponent(id)}`);
export const getNotifications = async () => (await api.get('/notifications')).data;
export const markNotificationRead = async (id) => (await api.post(`/notifications/${encodeURIComponent(id)}/read`)).data;
export const markAllNotificationsRead = async () => (await api.post('/notifications/read-all')).data;
export const getPreferences = async () => (await api.get('/preferences')).data;
export const updatePreferences = async (preferences) => (await api.patch('/preferences', preferences)).data;
export const rotateCalendar = async () => (await api.post('/calendar/rotate')).data;
export const completeFollowUp = async (id, snoozeDays = 7) =>
    (await api.post('/applications/' + encodeURIComponent(id) + '/follow-up/complete', { snooze_days: snoozeDays })).data;

export function calendarSubscriptionUrl(path) {
    const base = new URL(API_URL, window.location.origin);
    return base.origin + base.pathname.replace(/\/$/, '') + path;
}

export const getAllApplications = async () => {
    const response = await api.get('/applications/all');
    return response.data;
};

export const getApplicationTransitions = async () => {
    const response = await api.get('/applications/transitions');
    return response.data;
};

export const getApplicationEvents = async (id) => (await api.get(`/applications/${encodeURIComponent(id)}/events`)).data;

export const getToday = async () => {
    const response = await api.get('/today');
    return response.data;
};

export const getWeeklyReview = async (week) => (await api.get('/review', { params: week ? { week } : {} })).data;

export const saveOnboardingStep = async (step) => (await api.put('/auth/me/onboarding', { step })).data;
export const markOnboarded = async () => (await api.post('/auth/me/onboarded')).data;

export const getWorkspaceUsage = async () => (await api.get('/auth/me/usage')).data;

export const getWorkspaceArchive = async () => {
    const response = await api.get('/auth/me/export', { responseType: 'blob' });
    return { blob: response.data, disposition: response.headers['content-disposition'] };
};

export const deleteAccount = async (email) => api.delete('/auth/me', { data: { confirm_email: email } });
export const sendVerificationEmail = async () => api.post('/auth/verify/send');
export const requestPasswordReset = async (email) => api.post('/auth/password/forgot', { email });
export const resetPassword = async (token, password) => api.post('/auth/password/reset', { token, new_password: password });
export const verifyEmail = async (token) => api.post('/auth/verify', { token });

export const createApplication = async (jobId, resumeId = null, resumeVersionId = null) => {
    const response = await api.post('/applications', {
        job_id: jobId,
        resume_id: resumeId,
        resume_version_id: resumeVersionId,
        confirmed: true,
    });
    return response.data;
};

export const linkApplicationResume = async (applicationId, resumeVersionId) => {
    const response = await api.patch(`/applications/${applicationId}/resume`, { resume_version_id: resumeVersionId });
    return response.data;
};

export const updateApplicationStatus = async (applicationId, update) => {
    const response = await api.patch(`/applications/${applicationId}/status`, update);
    return response.data;
};

export const updateApplicationDetails = async (applicationId, update) => {
    const response = await api.patch(`/applications/${applicationId}`, update);
    return response.data;
};

export const deleteApplication = async (appId) => {
    const response = await api.delete(`/applications/${appId}`);
    return response.data;
};

export const getApplicationPracticeTopics = async (applicationId) => {
    const response = await api.post(`/applications/${applicationId}/stress-test`);
    return response.data;
};

export const getApplicationAutopsy = async (applicationId) => {
    const response = await api.post(`/applications/${applicationId}/autopsy`);
    return response.data;
};

export const analyzeResumeForJob = async (payload) => {
    const response = await api.post('/resume-studio/analyze', payload);
    return response.data;
};

// Evidence-cited per-line tailoring. Throws a 503 {code: 'ai_unavailable'} when AI is off.
export const tailorResume = async ({ resume_id, job_id, instruction }) => {
    const response = await api.post('/resume-studio/tailor', { resume_id, job_id, instruction });
    return response.data;
};

export const getResumeVersions = async (resumeId) => {
    const response = await api.get('/resume-studio/versions', {
        params: resumeId ? { resume_id: resumeId } : {},
    });
    return response.data;
};

export const saveResumeDraft = async (versionId, content) => {
    const response = await api.post(`/resume-studio/versions/${versionId}/draft`, { content });
    return response.data;
};

export const promptResumeVersion = async (versionId, instruction) => {
    const response = await api.post(`/resume-studio/versions/${versionId}/prompt`, {
        instruction,
    });
    return response.data;
};

export const reviewResumeVersion = async (versionId, payload) => {
    const response = await api.post(`/resume-studio/versions/${versionId}/review`, payload);
    return response.data;
};

export const downloadResumeVersion = async (versionId) => {
    const response = await api.get(`/resume-studio/versions/${versionId}/download`, {
        responseType: 'blob',
    });
    return response.data;
};

const applicationPackPath = (id) => `/applications/${encodeURIComponent(id)}/pack`;
export const getApplicationPack = async (id) => (await api.get(applicationPackPath(id))).data;
export const draftApplicationPack = async (id, questions) =>
    (await api.post(applicationPackPath(id), { screening_questions: questions })).data;
export const saveApplicationPack = async (id, draft) => (await api.put(applicationPackPath(id), draft)).data;
export const exportApplicationPack = async (id, format) => {
    const response = await api.get(applicationPackPath(id) + '/export', { params: { format }, responseType: 'blob' });
    return { blob: response.data, disposition: response.headers['content-disposition'] };
};

export const getGitHubStatus = async () => {
    const response = await api.get('/github/status');
    return response.data;
};

export const connectGitHub = async () => {
    const response = await api.post('/github/connect');
    return response.data;
};

export const getGitHubRepositories = async () => {
    const response = await api.get('/github/repositories');
    return response.data;
};

export const findGitHubEvidence = async (resumeVersionId, repositories) => {
    const response = await api.post('/github/evidence', {
        resume_version_id: resumeVersionId,
        repositories,
    });
    return response.data;
};

export const approveGitHubEvidence = async (evidenceId, payload) => {
    const response = await api.post(`/github/evidence/${evidenceId}/approve`, payload);
    return response.data;
};

export const disconnectGitHub = async () => {
    const response = await api.delete('/github/connection');
    return response.data;
};

export const getGrowthPlan = async () => {
    const response = await api.get('/growth/plan');
    return response.data;
};

export const refreshGrowthPlan = async () => {
    const response = await api.post('/growth/plan/refresh');
    return response.data;
};

export const completeGrowthPriority = async (priorityId, completion) => {
    const response = await api.post(`/growth/priorities/${priorityId}/complete`, completion);
    return response.data;
};

export const getFitReport = async (reference, signal) => {
    const response = await api.get('/matches/fit-report', { params: reference, signal });
    return response.data;
};

export const computeFitReport = async (reference, signal) => {
    const response = await api.post('/matches/fit-report', reference, { signal });
    return response.data;
};

export const getCandidateProfile = async () => {
    const response = await api.get('/profile');
    return response.data;
};

export const updateCandidateProfile = async (profile) => {
    const response = await api.patch('/profile', profile);
    return response.data;
};


export const getSavedJobs = async () => {
    const response = await api.get('/jobs/saved');
    return response.data;
};

export const unsaveJob = async (jobId) => {
    const response = await api.post(`/jobs/${jobId}/unsave`);
    return response.data;
};


export const getPlatformAccounts = async (signal) => {
    const response = await api.get('/connectors', { signal });
    return response.data;
};

export const savePlatformAccount = async (provider, handle) => {
    const response = await api.put(`/connectors/${provider}`, { handle });
    return response.data;
};

export const refreshPlatformAccount = async (provider) => {
    const response = await api.post(`/connectors/${provider}/refresh`);
    return response.data;
};

export const removePlatformAccount = async (provider) => {
    await api.delete(`/connectors/${provider}`);
};

export const importLinkedInProfile = async (text) => {
    const response = await api.post('/connectors/linkedin', { text });
    return response.data;
};


export const getSkillBlueprint = async (skill) => {
    const response = await api.get(`/growth/blueprints/${encodeURIComponent(skill)}`);
    return response.data;
};

export const verifyGitHubRepo = async (repoUrl, skill) => {
    const response = await api.post('/growth/verify-repo', {
        repo_url: repoUrl,
        skill,
    });
    return response.data;
};

export default api;
