const CLOSED_STATUSES = new Set(['Accepted', 'Declined', 'Rejected', 'Ghosted', 'Withdrawn']);

export function isClosedApplication(status) {
  return CLOSED_STATUSES.has(status);
}

export function canDrop(fromStatus, toStatus, transitions) {
  return transitions?.[fromStatus]?.includes(toStatus) ?? false;
}

export function groupApplicationsByStatus(applications = [], statuses = []) {
  const displayedStatuses = new Set([...statuses, ...applications.map(({ status }) => status)]);
  const grouped = Object.fromEntries([...displayedStatuses].map((status) => [status, []]));
  for (const application of applications) {
    grouped[application.status].push(application);
  }
  return grouped;
}
