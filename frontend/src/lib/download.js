function leafName(value) {
  const filename = value?.trim().split(/[/\\]/).at(-1)?.replace(/\p{Cc}/gu, '');
  return filename && filename !== '.' && filename !== '..' ? filename : undefined;
}

export function filenameFromDisposition(disposition) {
  const header = disposition ?? '';
  const extended = header.match(/(?:^|;)\s*filename\*\s*=\s*UTF-8'[^']*'([^;]+)/i);
  if (extended) {
    try {
      const decoded = leafName(decodeURIComponent(extended[1]));
      if (decoded) return decoded;
    } catch {
      // An invalid extended value can still have a usable ASCII filename.
    }
  }
  const ordinary = header.match(/(?:^|;)\s*filename\s*=\s*(?:"([^"]*)"|([^;]*))/i);
  return leafName(ordinary?.[1] ?? ordinary?.[2]);
}

export function downloadBlob(blob, fallbackName, contentDisposition) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filenameFromDisposition(contentDisposition) ?? leafName(fallbackName) ?? 'download';
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
