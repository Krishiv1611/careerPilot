import { PageHeader } from '../../components/ui/PageHeader.jsx';
import { AccountSection } from './AccountSection.jsx';
import { AppearanceSection } from './AppearanceSection.jsx';
import { ConnectorsSection } from './ConnectorsSection.jsx';
import { DataSection } from './DataSection.jsx';
import { UsageSection } from './UsageSection.jsx';

export function SettingsPage() {
  return (
    <div className="mx-auto grid max-w-reading gap-12">
      <PageHeader title="Settings" />
      <AppearanceSection />
      <ConnectorsSection />
      <UsageSection />
      <DataSection />
      <AccountSection />
    </div>
  );
}
