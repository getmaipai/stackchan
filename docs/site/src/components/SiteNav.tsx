import Link from 'next/link';
import { GithubMark, SiteLink, ThemeToggle, repoUrl, withBase } from '@maipai/docs-kit';
import { demo, site } from '@/lib/site';

// The kit's Nav plus one "demo" link next to Docs. The kit has no slot for it yet, so this copy
// carries it; once the kit has a generic demo link this file goes back to the kit's Nav.
export function SiteNav() {
  return (
    <nav aria-label="Main">
      <div className="wrap">
        <Link className="brand" href="/" aria-label={site.name}>
          <img className="l-light" src={withBase(site.logo.light)} alt={site.name} />
          <img className="l-dark" src={withBase(site.logo.dark)} alt="" />
        </Link>
        <div className="links">
          <SiteLink href={site.docsHref}>Docs</SiteLink>
          <a href={withBase(demo.href)}>{demo.label}</a>
          <a href={site.sponsorHref}>Sponsor</a>
        </div>
        <span className="sp" />
        <a className="btn" href={repoUrl(site)} title="View the code on GitHub" aria-label="View on GitHub">
          <GithubMark />
          <span className="gh-text">View on GitHub</span>
        </a>
        <ThemeToggle />
        <SiteLink className="btn pri" href={site.getStartedHref}>Get started</SiteLink>
      </div>
    </nav>
  );
}
