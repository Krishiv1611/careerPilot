import { Link, useLocation } from 'react-router-dom';
import { Settings } from 'lucide-react';
import { useAuth } from '../../context/auth-context';
import AppSidebar from './AppSidebar';
import Brand from './Brand';
import MobileNavigation from './MobileNavigation';
import Navbar from './Navbar';

const publicPaths = new Set(['/', '/login', '/signup']);
const routeTitles = {
  '/dashboard': 'Today',
  '/jobs': 'Find Jobs',
  '/profile': 'Resume & Profile',
  '/profile/tailor': 'Resume Studio',
  '/applications': 'Applications',
  '/growth': 'Growth',
  '/settings': 'Settings',
};

export default function Layout({ children }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  if (!user || publicPaths.has(pathname)) {
    return (
      <div className="public-shell">
        <Navbar />
        <main id="main-content">{children}</main>
      </div>
    );
  }

  return (
    <div className="product-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <AppSidebar />
      <div className="workspace-body">
        <header className="workspace-topbar">
          <div className="hidden items-center gap-3 md:flex">
            <span className="text-muted-foreground">Workspace</span>
            <span aria-hidden="true" className="text-muted-foreground">/</span>
            <span className="font-semibold">{routeTitles[pathname] || 'CareerPilot'}</span>
          </div>
          <div className="flex w-full items-center justify-between md:hidden">
            <Brand to="/dashboard" />
            <Link to="/settings" className="workspace-icon-button" aria-label="Settings"><Settings size={20} /></Link>
          </div>
        </header>
        <main id="main-content" className="workspace-main" key={pathname}>{children}</main>
      </div>
      <MobileNavigation />
    </div>
  );
}
