import { NavLink } from 'react-router-dom';
import { primaryNavigation } from '../../app/navigation.js';
import { cn } from '../../lib/utils.js';
import { WorkspaceIcon } from './Sidebar.jsx';

export function MobileTabBar() {
  return (
    <nav aria-label="Mobile workspace" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
      {primaryNavigation.filter(({ id }) => id !== 'settings').map(({ id, label, path }) => (
        <NavLink
          to={path}
          key={id}
          className={({ isActive }) => cn(
            'grid min-h-14 min-w-0 place-content-center justify-items-center gap-1 px-1 text-caption focus-visible:outline-offset-[-2px]',
            isActive ? 'text-ink' : 'text-fg-tertiary',
          )}
        >
          <WorkspaceIcon id={id} size="md" />
          <span className="max-w-full truncate">{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
