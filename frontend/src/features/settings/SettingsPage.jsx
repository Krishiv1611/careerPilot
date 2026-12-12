import { PageHeader } from '../../components/ui/PageHeader.jsx';
import { BookmarkletCard } from '../capture/BookmarkletCard.jsx';
import { AccountSection } from './AccountSection.jsx';
import { AppearanceSection } from './AppearanceSection.jsx';
import { ConnectorsSection } from './ConnectorsSection.jsx';
import { DataSection } from './DataSection.jsx';
import { NotificationsSection } from './NotificationsSection.jsx';
import { UsageSection } from './UsageSection.jsx';

export function SettingsPage() {
  return (
    <div className="mx-auto grid max-w-reading gap-12">
      <PageHeader title="Settings" />
      <AppearanceSection />
      <NotificationsSection />
      <ConnectorsSection />
      <BookmarkletCard />
      <UsageSection />
      <DataSection />
      <AccountSection />
    </div>
  );
}
