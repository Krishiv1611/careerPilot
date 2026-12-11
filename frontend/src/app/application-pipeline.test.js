import assert from 'node:assert/strict';
import test from 'node:test';

import { canDrop, groupApplicationsByStatus, isClosedApplication } from '../features/applications/pipeline.js';

test('canDrop uses the transitions supplied by the server', () => {
  const transitions = { Saved: ['Preparing', 'Applied'], Offer: ['Accepted'], Interview: ['Interview'] };
  assert.equal(canDrop('Saved', 'Offer', transitions), false);
  assert.equal(canDrop('Offer', 'Accepted', transitions), true);
  assert.equal(canDrop('Interview', 'Interview', transitions), true);
  assert.equal(canDrop('Unknown', 'Accepted', transitions), false);
});

test('groups each status in its own column, including empty server stages and legacy values', () => {
  const applications = [
    { id: '1', status: 'Saved' },
    { id: '2', status: 'Applied' },
    { id: '3', status: 'Assessment' },
    { id: '4', status: 'Withdrawn' },
    { id: '5', status: 'Legacy' },
  ];
  const grouped = groupApplicationsByStatus(applications, ['Saved', 'Applied', 'Assessment', 'Offer', 'Withdrawn']);
  assert.deepEqual(Object.keys(grouped), ['Saved', 'Applied', 'Assessment', 'Offer', 'Withdrawn', 'Legacy']);
  assert.deepEqual(grouped.Assessment, [applications[2]]);
  assert.deepEqual(grouped.Withdrawn, [applications[3]]);
  assert.deepEqual(grouped.Offer, []);
  assert.deepEqual(grouped.Legacy, [applications[4]]);
});

test('closed decisions and no-response cases use the application outcome view', () => {
  for (const status of ['Accepted', 'Declined', 'Rejected', 'Ghosted', 'Withdrawn']) {
    assert.equal(isClosedApplication(status), true);
  }
  assert.equal(isClosedApplication('Offer'), false);
});
