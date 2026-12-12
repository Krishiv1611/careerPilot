const dateOnly = /^\d{4}-\d{2}-\d{2}$/;
const short = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
const relative = new Intl.RelativeTimeFormat('en-IN', { numeric: 'auto' });

export function parseDate(value) {
  if (!value) return null;
  const date = new Date(dateOnly.test(value) ? `${value}T00:00:00` : value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function dateInputValue(value, timeZone) {
  if (timeZone && value && !dateOnly.test(value)) {
    const instant = parseDate(/[Zz]|[+-]\d\d:\d\d$/.test(value) ? value : value + 'Z');
    if (instant) {
      const parts = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instant);
      return ['year', 'month', 'day'].map((type) => parts.find((part) => part.type === type).value).join('-');
    }
  }
  const date = parseDate(value);
  if (!date) return '';
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((part) => String(part).padStart(2, '0')).join('-');
}

export function formatDate(value) {
  const date = parseDate(value);
  return date ? short.format(date) : '';
}

export function daysFromToday(value, now = new Date()) {
  const date = parseDate(value);
  if (!date) return null;
  const calendarDay = (d) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  return Math.round((calendarDay(date) - calendarDay(now)) / 86_400_000);
}

export function relativeDate(value, now) {
  const days = daysFromToday(value, now);
  return days === null ? '' : relative.format(days, 'day');
}
