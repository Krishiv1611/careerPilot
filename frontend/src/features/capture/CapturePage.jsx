import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input, PageHeader, Textarea } from '../../components/ui/index.js';
import { captureJob } from '../../services/api.js';

function originOf(url) {
  try {
    const parsed = new URL(url);
    return ['http:', 'https:'].includes(parsed.protocol) ? parsed.origin : null;
  } catch {
    return null;
  }
}

export function CapturePage() {
  const [query] = useSearchParams();
  const [url, setUrl] = useState(query.get('url') ?? '');
  const [description, setDescription] = useState('');
  const [title, setTitle] = useState('');
  const [company, setCompany] = useState('');
  const [manual, setManual] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [saved, setSaved] = useState(null);
  const awaiting = useRef(false);
  const nonce = query.get('nonce');
  const sourceOrigin = originOf(query.get('url'));

  useEffect(() => {
    function receive(event) {
      if (!awaiting.current || event.source !== window.opener || event.origin !== sourceOrigin) return;
      const data = event.data;
      if (data?.type !== 'careerpilot:page-text' || data.nonce !== nonce || typeof data.text !== 'string') return;
      awaiting.current = false;
      setDescription(data.text.slice(0, 50000));
      setNotice({ text: 'Review the captured text before saving.' });
    }
    window.addEventListener('message', receive);
    return () => window.removeEventListener('message', receive);
  }, [nonce, sourceOrigin]);

  function requestText() {
    if (!nonce || !sourceOrigin || !window.opener) return;
    awaiting.current = true;
    window.opener.postMessage({ type: 'careerpilot:request-text', nonce }, sourceOrigin);
    setNotice({ text: 'If the posting text does not appear, paste it below.' });
  }

  async function submit(event) {
    event.preventDefault();
    if (!originOf(url) || busy) return;
    setBusy(true);
    setNotice(null);
    try {
      const input = { url: url.trim() };
      if (manual) Object.assign(input, { title: title.trim(), company: company.trim(), page_text: description.trim() });
      setSaved(await captureJob(input));
    } catch (cause) {
      const detail = cause?.response?.data?.detail;
      if (detail?.code === 'capture_miss' && detail.reason !== 'blocked') {
        setManual(true);
        setNotice({ text: 'This site did not expose a job posting. Enter the role and company and add the posting text.' });
      } else {
        setNotice({ tone: 'danger', text: detail?.reason === 'blocked' ? 'Enter a public posting URL.' : apiErrorMessage(cause, 'Could not save this posting.') });
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto grid max-w-reading gap-6">
      <PageHeader title="Capture a posting" />
      {saved ? (
        <InlineNotice action={<Button asChild variant="link"><Link to="/jobs?view=saved">View saved jobs</Link></Button>}>
          {saved.title} at {saved.company} saved.
        </InlineNotice>
      ) : (
        <form className="grid gap-4" onSubmit={submit}>
          <Field label="Posting URL" required>
            <Input type="url" maxLength={4000} value={url} onChange={(event) => {
              setUrl(event.target.value); setManual(false); setNotice(null);
            }} />
          </Field>
          {notice && <InlineNotice tone={notice.tone}>{notice.text}</InlineNotice>}
          {manual && (
            <>
              <Field label="Job title" required><Input maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} /></Field>
              <Field label="Company" required><Input maxLength={200} value={company} onChange={(event) => setCompany(event.target.value)} /></Field>
              {nonce && sourceOrigin && window.opener && <Button variant="secondary" className="justify-self-start" onClick={requestText}>Use page text</Button>}
              <Field label="Posting text" required><Textarea rows={8} maxLength={50000} value={description} onChange={(event) => setDescription(event.target.value)} /></Field>
            </>
          )}
          <Button type="submit" loading={busy} disabled={busy || !originOf(url)} className="justify-self-start">Save posting</Button>
        </form>
      )}
    </section>
  );
}
