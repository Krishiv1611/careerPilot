const encoder = new TextEncoder();

function escapeText(value) {
  return String(value).replaceAll('\\', '\\\\').replace(/\r\n|\r|\n/g, '\\n').replaceAll(',', '\\,').replaceAll(';', '\\;');
}

function foldLine(line) {
  let result = '';
  let bytes = 0;
  for (const character of line) {
    const size = encoder.encode(character).length;
    if (bytes + size > 75) {
      result += '\r\n ';
      bytes = 1;
    }
    result += character;
    bytes += size;
  }
  return result;
}

export function makeApplicationCalendar(entries, now = new Date()) {
  const timestamp = now.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//CareerPilot//Application dates//EN', 'CALSCALE:GREGORIAN'];
  for (const entry of entries) {
    lines.push(
      'BEGIN:VEVENT',
      'UID:' + escapeText(entry.id) + '@careerpilot',
      'DTSTAMP:' + timestamp,
      'DTSTART;VALUE=DATE:' + entry.date.replaceAll('-', ''),
      'SUMMARY:' + escapeText(entry.label + ' - ' + entry.title),
      'END:VEVENT',
    );
  }
  return [...lines.map(foldLine), 'END:VCALENDAR', ''].join('\r\n');
}
