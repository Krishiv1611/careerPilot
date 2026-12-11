import { Link } from 'react-router-dom';
import { Button } from '../../components/ui/Button.jsx';

export function Hero({ signedIn }) {
  return (
    <section className="mx-auto grid max-w-page justify-items-center gap-5 px-4 pt-16 pb-10 text-center sm:px-6 lg:pt-24">
      <h1 className="max-w-3xl text-display-xl text-fg">A clearer path to your next role.</h1>
      <p className="max-w-xl text-body-lg text-fg-secondary">Find roles, tailor your resume from your own evidence, and keep every application in view.</p>
      <div className="flex flex-wrap justify-center gap-2">
        <Button size="lg" asChild><Link to={signedIn ? '/dashboard' : '/signup'}>{signedIn ? 'Open workspace' : 'Create workspace'}</Link></Button>
        {!signedIn && <Button size="lg" variant="ghost" asChild><Link to="/login">Sign in</Link></Button>}
      </div>
    </section>
  );
}
