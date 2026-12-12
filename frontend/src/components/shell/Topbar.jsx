import { useState } from 'react';
import { useMotionValueEvent, useScroll } from 'framer-motion';
import { LogOut, Search, Settings } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/auth-context.js';
import { NotificationsMenu } from '../../features/notifications/NotificationsMenu.jsx';
import { openCommandPalette } from '../../features/palette/palette-events.js';
import { cn } from '../../lib/utils.js';
import { Avatar, Button, DropdownMenu, IconButton, Kbd } from '../ui/index.js';
import { Wordmark } from './Wordmark.jsx';

export function StickyHeader({ className, children }) {
  const { scrollY } = useScroll();
  const [raised, setRaised] = useState(() => typeof window !== 'undefined' && window.scrollY > 4);
  useMotionValueEvent(scrollY, 'change', (position) => setRaised(position > 4));
  return (
    <header className={cn(
      'sticky top-0 z-20 border-b bg-canvas/85 transition-colors',
      raised ? 'border-line' : 'border-transparent', className,
    )}>
      {children}
    </header>
  );
}

const isApple = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform ?? '');

export function Topbar() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const name = user?.full_name || user?.email || 'Account';
  return (
    <StickyHeader>
      <div className="flex h-14 items-center justify-between px-4 md:px-6 lg:px-8">
        <div className="md:hidden"><Wordmark to="/dashboard" /></div>
        <div className="ml-auto flex items-center gap-2">
          <Button variant="secondary" size="sm" leadingIcon={Search} onClick={openCommandPalette}
            aria-keyshortcuts={isApple ? 'Meta+K' : 'Control+K'} className="hidden md:inline-flex">
            Search<Kbd className="ml-2">{isApple ? '⌘K' : 'Ctrl K'}</Kbd>
          </Button>
          <div className="md:hidden"><IconButton label="Search" icon={Search} onClick={openCommandPalette} /></div>
          <NotificationsMenu />
          <div className="md:hidden"><DropdownMenu
          label="Account"
          trigger={<Button variant="ghost" className="size-11 p-0" aria-label="Account menu"><Avatar name={name} /></Button>}
          items={[
            { label: 'Settings', icon: Settings, onSelect: () => navigate('/settings') },
            { label: 'Sign out', icon: LogOut, onSelect: logout },
          ]}
          /></div>
        </div>
      </div>
    </StickyHeader>
  );
}
