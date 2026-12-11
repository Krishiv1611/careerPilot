import { apiErrorMessage } from '../../app/api-errors.js';

export function connectorError(error, provider) {
  const { status, headers } = error?.response ?? {};
  if (status === 429) {
    const retry = headers?.['retry-after'];
    const seconds = /^\d+$/.test(retry ?? '') ? Number(retry) : (Date.parse(retry) - Date.now()) / 1000;
    const when = Number.isFinite(seconds) ? ` in ${Math.max(1, Math.ceil(seconds / 60))} min` : ' later';
    return `${provider} is rate-limited. Try again${when}.`;
  }
  if (status === 502) return `${provider} is unavailable right now.`;
  return apiErrorMessage(error, `Could not update the ${provider} profile.`);
}
