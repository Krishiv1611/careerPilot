import { Link } from 'react-router-dom';
import { useAuth } from '../../context/auth-context';
import Brand from './Brand';

export default function Navbar() {
  const { user } = useAuth();
  return (
    <header className="public-nav">
      <div className="public-container public-nav-inner">
        <Brand />
        <nav aria-label="Account" className="flex items-center gap-3 sm:gap-6">
          {user ? (
            <Link to="/dashboard" className="apple-button apple-button-primary">Open workspace</Link>
          ) : (
            <>
              <Link to="/login" className="public-signin">Sign in</Link>
              <Link to="/signup" className="apple-button apple-button-primary">Create workspace</Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
