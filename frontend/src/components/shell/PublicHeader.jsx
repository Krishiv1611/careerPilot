import { Link } from 'react-router-dom';
import { useAuth } from '../../context/auth-context.js';
import { Button } from '../ui/Button.jsx';
import { StickyHeader } from './Topbar.jsx';
import { Wordmark } from './Wordmark.jsx';

export function PublicHeader() {
  const { user } = useAuth();
  return (
    <StickyHeader className="bg-canvas">
      <div className="mx-auto flex min-h-16 max-w-page items-center justify-between gap-2 px-4 md:px-6 lg:px-8">
        <Wordmark />
        <nav aria-label="Account" className="flex items-center gap-1">
          {user ? (
            <Button asChild size="sm"><Link to="/dashboard">Open workspace</Link></Button>
          ) : (
            <>
              <Button asChild variant="ghost" size="sm"><Link to="/login">Sign in</Link></Button>
              <Button asChild size="sm"><Link to="/signup">Create workspace</Link></Button>
            </>
          )}
        </nav>
      </div>
    </StickyHeader>
  );
}
