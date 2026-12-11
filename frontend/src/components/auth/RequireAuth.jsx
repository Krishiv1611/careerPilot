import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/auth-context';
import { buildLoginRedirect } from '../../app/auth-redirect.js';
import { InlineNotice, Skeleton } from '../ui/index.js';

const RequireAuth = ({ children }) => {
    const { user, loading, bootError } = useAuth();
    const location = useLocation();

    if (loading) {
        return (
            <main aria-label="Loading workspace" role="status" className="mx-auto grid max-w-page gap-4 p-6">
                <Skeleton variant="text" className="w-40" />
                <Skeleton />
                <Skeleton />
            </main>
        );
    }

    if (bootError) {
        return <main className="mx-auto max-w-page p-6"><InlineNotice tone="danger">{bootError}</InlineNotice></main>;
    }

    if (!user) {
        return <Navigate to={buildLoginRedirect(location.pathname, location.search)} replace />;
    }

    return children;
};

export default RequireAuth;
