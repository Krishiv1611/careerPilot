import { Outlet, useLocation } from 'react-router-dom';
import { CommandPalette } from '../../features/palette/CommandPalette.jsx';
import { PageTransition } from '../../motion/PageTransition.jsx';
import { MobileTabBar } from './MobileTabBar.jsx';
import { Sidebar } from './Sidebar.jsx';
import { SkipLink } from './SkipLink.jsx';
import { Topbar } from './Topbar.jsx';

export function AppShell({ children }) {
  const { pathname } = useLocation();
  return (
    <div className="flex min-h-dvh bg-canvas text-fg">
      <SkipLink />
      <Sidebar />
      <div className="min-w-0 flex-1">
        <Topbar />
        <main id="main" tabIndex={-1} className="mx-auto max-w-page px-4 pt-6 pb-24 md:px-6 md:pb-12 lg:px-8 lg:pt-8">
          <PageTransition key={pathname}>{children ?? <Outlet />}</PageTransition>
        </main>
      </div>
      <MobileTabBar />
      <CommandPalette />
    </div>
  );
}
