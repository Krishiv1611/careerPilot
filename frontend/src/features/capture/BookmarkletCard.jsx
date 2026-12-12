import { Link } from 'react-router-dom';
import { Button, CopyButton, Section } from '../../components/ui/index.js';

function buildBookmarklet(origin) {
  const target = JSON.stringify(origin);
  return "javascript:(()=>{"
    + "const app=" + target + ";"
    + "const nonce=crypto.randomUUID();"
    + "const url=new URL('/capture',app);"
    + "url.searchParams.set('url',location.href);url.searchParams.set('nonce',nonce);"
    + "const popup=window.open(url.href,'careerpilotCapture','popup,width=480,height=640');"
    + "if(!popup)return;"
    + "const receive=e=>{if(e.origin!==app||e.source!==popup||e.data?.type!=='careerpilot:request-text'||e.data?.nonce!==nonce)return;"
    + "popup.postMessage({type:'careerpilot:page-text',nonce,text:document.body.innerText.slice(0,50000)},app);"
    + "window.removeEventListener('message',receive);};"
    + "window.addEventListener('message',receive);setTimeout(()=>window.removeEventListener('message',receive),300000);"
    + "})()";
}

export function BookmarkletCard() {
  const bookmarklet = buildBookmarklet(window.location.origin);
  return (
    <Section title="Capture from any site" description="Drag the bookmarklet to your bookmarks bar, then click it on a job posting.">
      <div className="flex flex-wrap gap-2">
        <Button asChild variant="secondary">
          <a draggable ref={(element) => element?.setAttribute('href', bookmarklet)}>Capture with CareerPilot</a>
        </Button>
        <CopyButton value={bookmarklet} label="Copy bookmarklet" />
        <Button asChild variant="link"><Link to="/capture">Paste a posting URL</Link></Button>
      </div>
    </Section>
  );
}
