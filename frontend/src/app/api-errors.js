export const apiErrorMessage = (error, fallback = 'Unable to reach the server. Please try again.') => {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail?.code === 'ai_unavailable') {
    return detail.reason === 'quota'
      ? "You've reached today's AI drafting limit. It resets at midnight UTC."
      : 'AI drafting is unavailable right now. Rule-based edits like "Move projects first" still work.';
  }
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg).filter(Boolean);
    if (messages.length) return messages.join(' ');
  }
  return fallback;
};
