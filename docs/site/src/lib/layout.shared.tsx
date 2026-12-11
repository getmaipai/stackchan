import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';
import { withBase } from '@maipai/docs-kit';
import { site } from './site';

// Docs nav: the same links as the landing nav. One Docs link, Sponsor, and View on GitHub.
export function baseOptions(): BaseLayoutProps {
  return {
    themeSwitch: { enabled: true },
    githubUrl: `https://github.com/${site.repo.user}/${site.repo.repo}`,
    links: [
      { text: 'Docs', url: site.docsHref },
      { text: 'Sponsor', url: site.sponsorHref, external: true },
      { text: 'View on GitHub', url: `https://github.com/${site.repo.user}/${site.repo.repo}`, external: true },
    ],
    nav: {
      url: '/',
      title: (
        <>
          <img src={withBase(site.logo.light)} alt={site.name} className="h-11 w-auto dark:hidden" />
          <img src={withBase(site.logo.dark)} alt={site.name} className="hidden h-11 w-auto dark:block" />
        </>
      ),
    },
  };
}
