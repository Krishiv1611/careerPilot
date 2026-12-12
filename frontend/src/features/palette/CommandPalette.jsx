import { Command } from 'cmdk';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Dialog } from '../../components/ui/index.js';
import { OPEN_PALETTE_EVENT } from './palette-events.js';
import { usePaletteIndex } from './usePaletteIndex.js';

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const { groups, loading, failed } = usePaletteIndex(open);

  useEffect(() => {
    function onKey(event) {
      if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setOpen((current) => !current);
      }
    }
    const show = () => setOpen(true);
    document.addEventListener('keydown', onKey);
    window.addEventListener(OPEN_PALETTE_EVENT, show);
    return () => {
      document.removeEventListener('keydown', onKey);
      window.removeEventListener(OPEN_PALETTE_EVENT, show);
    };
  }, []);

  function select(item) {
    setOpen(false);
    if (item.run) item.run();
    else navigate(item.to);
  }

  return (
    <Dialog open={open} onOpenChange={setOpen} title="Command palette" size="md" closeButton={false} className="p-0">
      <Command label="Command palette" loop className="grid min-h-0">
        <Command.Input autoFocus placeholder="Search pages, actions, applications…"
          className="h-12 w-full border-b border-line bg-transparent px-4 text-body text-fg outline-none focus-visible:border-ink placeholder:text-fg-tertiary" />
        <Command.List className="max-h-[min(60dvh,24rem)] overflow-y-auto p-2">
          <Command.Empty className="px-3 py-6 text-center text-callout text-fg-secondary">No matches.</Command.Empty>
          {groups.map(({ heading, items }) => (
            <Command.Group key={heading} heading={heading}
              className="[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-3 [&_[cmdk-group-heading]]:text-caption [&_[cmdk-group-heading]]:text-fg-tertiary">
              {items.map((item) => (
                <Command.Item key={item.id} value={`${item.label} ${item.id}`} keywords={item.keywords} onSelect={() => select(item)}
                  className="flex min-h-10 cursor-pointer items-center justify-between gap-3 rounded-md px-3 text-callout text-fg data-[selected=true]:bg-surface-sunken">
                  <span className="truncate">{item.label}</span>
                  {item.hint && <span className="shrink-0 text-caption text-fg-tertiary">{item.hint}</span>}
                </Command.Item>
              ))}
            </Command.Group>
          ))}
          {loading && <Command.Loading><p className="px-3 py-2 text-caption text-fg-tertiary">Loading your records…</p></Command.Loading>}
          {failed && <p className="px-3 py-2 text-caption text-fg-tertiary">Some records could not be loaded.</p>}
        </Command.List>
      </Command>
    </Dialog>
  );
}
