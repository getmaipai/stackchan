import features from '../../features.json';
import release from '../../content/release.json';
import type { Area, SiteConfig } from '@maipai/docs-kit/types';

export const site: SiteConfig = {
  product: 'stackchan',
  name: 'MaiPai for StackChan',
  repo: { user: 'getmaipai', repo: 'stackchan' },
  logo: { light: '/brand/logo-light.png', dark: '/brand/logo-dark.png' },
  docsHref: '/docs',
  getStartedHref: '/docs',
  sponsorHref: 'https://github.com/sponsors/JesseWebDotCom',
  legalHref: '/legal',
  aboutHref: '/about',
};

/** The demo link shown next to Docs in the nav and on the landing hero. It is a static page outside the Next app (published by scripts/publish-site.sh), so it is a plain anchor with the base path; `guide` is the how-to page. */
export const demo = { label: 'Try the playground', href: '/playground/', guide: '/docs/user/try-the-virtual-playground' };

export const areas: Area[] = features.areas.map((a) => ({ slug: a.slug, title: a.name, line: a.card, icon: a.icon }));
export const docsAreaBase = '/docs';
export { features, release };
