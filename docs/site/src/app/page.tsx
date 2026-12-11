import Link from 'next/link';
import { Footer, InfoCards, Kit, Section, Sponsors, withBase } from '@maipai/docs-kit';
import { SiteNav } from '@/components/SiteNav';
import { demo, features, release, site } from '@/lib/site';

export const metadata = { title: site.name, description: features.hero.lead };

// The landing page is built from data: features.json (hero and feature cards) and
// content/release.json (the newest CHANGELOG section, written by scripts/sync-docs.ts).
export default function Page() {
  const h = features.hero;
  return (
    <Kit product={site.product}>
      <SiteNav />
      <div className="herobg">
        <div className="wrap h2c" style={{ gridTemplateColumns: '1fr' }}>
          <div>
            <div className="eyebrow">{h.eyebrow}</div>
            <h1>{h.title.before}<span className="hl">{h.title.hl}</span>{h.title.after}</h1>
            <p className="lead">{h.lead}</p>
            <p className="small">{h.small}</p>
            <div className="cta">
              <Link className="btn pri" href={features.cta.href}>{features.cta.label}</Link>
              <a className="btn" href={withBase(demo.href)}>{demo.label}</a>
              <a className="btn" href={`https://github.com/${site.repo.user}/${site.repo.repo}/releases`}>Releases</a>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`${process.env.NEXT_PUBLIC_BASE_PATH || ''}/docs-images/hero-robot.gif`}
              alt="The StackChan robot talking, dancing, showing rain and opening its games page."
              width={480}
              style={{ maxWidth: '100%', height: 'auto', marginTop: 24, borderRadius: 12 }}
            />
          </div>
        </div>
      </div>
      <Section alt eyebrow="What it does" title={`What ${site.name} takes care of.`}>
        <InfoCards items={features.areas.map((a) => ({ title: a.name, text: a.card, tag: '' }))} />
      </Section>
      <Section eyebrow="No robot yet?" title="Try the virtual playground.">
        <p className="lead">A StackChan in your browser (a virtual renderer, not a real unit). Tap its screen, turn its 3D body and run its games and dances. Nothing is installed and nothing leaves the page; physics mode is not included.</p>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={`${process.env.NEXT_PUBLIC_BASE_PATH || ''}/docs-images/hero-playground.gif`}
          alt="The virtual StackChan playground: a 3D robot, its screen and the tool panel, drawn by the virtual renderer."
          width={720}
          style={{ maxWidth: '100%', height: 'auto', borderRadius: 12, margin: '16px 0' }}
        />
        <div className="cta">
          <a className="btn pri" href={withBase(demo.href)}>{demo.label}</a>
          <Link className="btn" href={demo.guide}>How it works</Link>
        </div>
      </Section>
      {release.bullets.length > 0 && (
        <Section eyebrow={`Latest release ${release.version}`} title="What is new." sub={release.date}>
          <ul className="sq">
            {release.bullets.map((b) => <li key={b}><span>{b}</span></li>)}
          </ul>
        </Section>
      )}
      <Sponsors />
      <Footer site={site} />
    </Kit>
  );
}
