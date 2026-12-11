export function canDrop(fromStatus, toStatus, transitions) {
  return transitions?.[fromStatus]?.includes(toStatus) ?? false;
}
