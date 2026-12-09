import { ArrowRight, ChevronRight, ClipboardCheck, FileText, Search } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/auth-context';

const workflow = [
  { title: 'Find a role', detailTitle: 'Find relevant roles', description: 'Search available job sources or add a posting you found yourself.', icon: Search, path: '/jobs', id: 'find-roles' },
  { title: 'Prepare your resume', detailTitle: 'Apply with evidence', description: 'Compare your resume with job requirements and review edits before exporting.', icon: FileText, path: '/profile', id: 'prepare-resume' },
  { title: 'Track the application', detailTitle: 'Keep track of every step', description: 'Record applications, deadlines, and follow-ups in one place.', icon: ClipboardCheck, path: '/applications', id: 'track-applications' },
];

export default function LandingPage() {
  const { user } = useAuth();
  return (
    <>
      <section className="landing-hero">
        <div className="public-container landing-hero-grid">
          <div>
            <h1>A clearer path to your next role.</h1>
            <p className="landing-lead">Find roles, tailor your resume, and keep every application moving in one workspace.</p>
            <div className="landing-actions">
              <Link to={user ? '/dashboard' : '/signup'} className="apple-button apple-button-primary">
                {user ? 'Open workspace' : 'Create workspace'} <ArrowRight size={18} aria-hidden="true" />
              </Link>
              {!user && <Link to="/login" className="public-signin">Sign in</Link>}
            </div>
          </div>
          <nav className="landing-workflow" aria-label="Application workflow">
            {workflow.map(({ title, icon: Icon, path, id }) => {
              const contents = <><span className="landing-step-icon"><Icon size={29} aria-hidden="true" /></span><span>{title}</span><ChevronRight size={22} aria-hidden="true" /></>;
              return user
                ? <Link key={id} to={path}>{contents}</Link>
                : <a key={id} href={'#' + id}>{contents}</a>;
            })}
          </nav>
        </div>
      </section>
      <section aria-label="What you can do" className="landing-features">
        <div className="public-container landing-features-grid">
          {workflow.map(({ detailTitle, description, icon: Icon, id }) => (
            <article id={id} key={id}>
              <span className="landing-feature-icon"><Icon size={28} aria-hidden="true" /></span>
              <h2>{detailTitle}</h2>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}
