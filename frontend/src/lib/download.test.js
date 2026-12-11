import assert from 'node:assert/strict';
import test from 'node:test';
import { filenameFromDisposition } from './download.js';

test('uses the filename supplied by the server', () => {
  assert.equal(filenameFromDisposition('attachment; filename="careerpilot-export.zip"'), 'careerpilot-export.zip');
  assert.equal(filenameFromDisposition("attachment; filename=resume.pdf; filename*=UTF-8''CareerPilot%20r%C3%A9sum%C3%A9.pdf"), 'CareerPilot résumé.pdf');
});

test('returns no filename for an invalid name and removes directory segments', () => {
  assert.equal(filenameFromDisposition('attachment'), undefined);
  assert.equal(filenameFromDisposition('attachment; filename="../resume.pdf"'), 'resume.pdf');
});
