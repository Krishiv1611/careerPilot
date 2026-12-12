import { useEffect, useRef, useState } from 'react';
import { FileText } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, EmptyState, FileDrop, InlineNotice, PageHeader, Section, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { GrowthSection } from '../growth/GrowthSection.jsx';
import { deleteResume, getAllResumes, getCandidateProfile, updateCandidateProfile, uploadResume } from '../../services/api.js';
import { ResumeList } from './ResumeList.jsx';
import { SkillsList } from './SkillsList.jsx';
import { TargetsForm } from './TargetsForm.jsx';

export function ProfilePage() {
  const resumes = useResource(getAllResumes);
  const profile = useResource(getCandidateProfile);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState(null);
  const { hash } = useLocation();
  const scrolled = useRef(false);
  const settled = !resumes.loading && !profile.loading;

  // Sections above Growth change height as they load, so jump to #growth only once they have.
  useEffect(() => {
    if (hash !== '#growth' || !settled || scrolled.current) return;
    scrolled.current = true;
    document.getElementById('growth')?.scrollIntoView?.({ block: 'start' });
  }, [hash, settled]);

  async function upload(file) {
    setUploading(true);
    setNotice(null);
    try {
      await uploadResume(file);
      setNotice({ text: 'Resume uploaded.' });
      resumes.reload();
      profile.reload();
    } catch (error) {
      setNotice({ tone: 'danger', text: apiErrorMessage(error, 'Could not upload the resume.') });
    } finally {
      setUploading(false);
    }
  }

  async function remove(id) {
    await deleteResume(id);
    resumes.reload();
    profile.reload();
  }

  return (
    <div className="mx-auto grid max-w-reading gap-12">
      <PageHeader
        title="Profile & Proof"
        actions={<Button asChild><Link to="/profile/tailor">Tailor for a job</Link></Button>}
      />
      <Section title="Resumes">
        <FileDrop accept=".pdf,.docx" maxSize={5 * 1024 * 1024} label={uploading ? 'Uploading resume…' : 'Upload a resume'}
          hint="PDF or DOCX, up to 5 MB. Your original file is never changed." onFile={upload} disabled={uploading} />
        {notice && <InlineNotice tone={notice.tone}>{notice.text}</InlineNotice>}
        {resumes.loading && <div role="status" aria-label="Loading resumes"><Skeleton /></div>}
        {resumes.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={resumes.reload}>Retry</Button>}>Could not load your resumes.</InlineNotice>}
        {resumes.data?.length ? <ResumeList resumes={resumes.data} onDelete={remove} /> : resumes.data && <EmptyState icon={FileText} title="No resumes yet" />}
      </Section>
      <Section title="Detected skills">
        {profile.loading && <Skeleton />}
        {profile.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={profile.reload}>Retry</Button>}>Could not load your profile.</InlineNotice>}
        {profile.data && <SkillsList resumes={resumes.data ?? []} profile={profile.data} />}
      </Section>
      <Section title="Job preferences">
        {profile.loading && <Skeleton />}
        {profile.data && <TargetsForm profile={profile.data} onSave={updateCandidateProfile} />}
      </Section>
      <GrowthSection />
    </div>
  );
}
