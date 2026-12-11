import { Footer, Kit } from '@maipai/docs-kit';
import { SiteNav } from '@/components/SiteNav';
import { site } from '@/lib/site';

export const metadata = { title: `About ${site.name}`, description: 'How this software was made: what AI did, how it is checked, and who is responsible.' };

// AI transparency page (org standard, user audience). Edit CHECKS to match this repo's docs/VERIFICATION.md.
const CHECKS = [
  'A repository check runs before every change lands: it scans for secrets and personal data, looks for traffic to third-party services, and checks the code and documentation rules.',
  'Firmware builds run a memory check, because the robot has very little free memory.',
  'The host program has automated tests, and a real failure becomes a test first.',
  'Anything shown on the robot is opened and looked at on the robot before it is called done. Pictures marked as placeholders in the docs have not been.',
  'Every documentation page passes the documentation check before it is published.',
];

export default function Page() {
  return (
    <Kit product={site.product}>
      <SiteNav />
      <section>
        <div className="wrap" style={{ maxWidth: 820 }}>
          <div className="eyebrow">About</div>
          <h1 style={{ maxWidth: 'none' }}>How {site.name} was made.</h1>
          <p className="lead">AI helped write the code and the documentation. A person is responsible for what ships, and every change is checked before release.</p>
          <h2>What AI did</h2>
          <p>AI assistants wrote much of the code, the tests and these pages. They worked from written briefs and the project&rsquo;s own rules, and did not decide what the product is for.</p>
          <h2>How the work is checked</h2>
          <ul className="sq">{CHECKS.map((c) => <li key={c}><span>{c}</span></li>)}</ul>
          <h2>Who is responsible</h2>
          <p>Jesse Torres owns {site.name} and is responsible for every release. If something is wrong, <a href={`https://github.com/${site.repo.user}/${site.repo.repo}/issues`} style={{ textDecoration: 'underline' }}>open an issue</a>.</p>
        </div>
      </section>
      <Footer site={site} />
    </Kit>
  );
}
