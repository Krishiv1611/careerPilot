import { useSyncExternalStore } from 'react';
import { getThemePreference, setThemePreference, subscribeThemePreference } from '../../app/theme.js';
import { LayoutTabs, Section } from '../../components/ui/index.js';

const choices = [{ value: 'system', label: 'System' }, { value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }];

export function AppearanceSection() {
  const theme = useSyncExternalStore(subscribeThemePreference, getThemePreference, () => 'system');
  return (
    <Section title="Appearance">
      <LayoutTabs aria-label="Theme" items={choices} value={theme} onValueChange={setThemePreference} variant="segmented" />
    </Section>
  );
}
