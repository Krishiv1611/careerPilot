export { canDrop } from '../../app/application-pipeline.js';

export const primaryStages = ['Saved', 'Preparing', 'Applied', 'Interview', 'Offer', 'Rejected'];
const closed = new Set(['Accepted', 'Declined', 'Rejected', 'Ghosted', 'Withdrawn']);

export function isClosedApplication(status) {
  return closed.has(status);
}

export function groupApplicationsByStatus(applications = [], statuses = []) {
  const grouped = new Map(statuses.map((status) => [status, []]));
  for (const application of applications) {
    if (!grouped.has(application.status)) grouped.set(application.status, []);
    grouped.get(application.status).push(application);
  }
  return Object.fromEntries(grouped);
}

export function visibleStages(applications, statuses) {
  const used = new Set(applications.map(({ status }) => status));
  return [...new Set([...statuses, ...primaryStages, ...used])].filter((stage) => primaryStages.includes(stage) || used.has(stage));
}
