import { Toaster as Notifications } from 'sonner';
import { narrowScreen, useMediaQuery } from '../../lib/useMediaQuery.js';

// eslint-disable-next-line react-refresh/only-export-components -- The notification API is a stable library export.
export { toast } from 'sonner';

export function Toaster() {
  const narrow = useMediaQuery(narrowScreen);
  return (
    <Notifications
      position={narrow ? 'bottom-center' : 'bottom-right'}
      toastOptions={{
        unstyled: true,
        classNames: {
          toast: 'flex w-full items-center gap-3 rounded-md bg-ink p-3 text-callout text-on-ink shadow-md',
          title: 'font-medium',
          description: 'text-footnote',
          actionButton: 'rounded-xs border border-current px-2 py-1',
          cancelButton: 'rounded-xs px-2 py-1',
        },
      }}
    />
  );
}
