import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// Addresses the earlier site used (/en/..., /he/...), so links people already have keep working.
// Each forwards to where that page lives now: home at /, every project at /<its name>/.
// Retired works (kept under the git tag archive/retired-works) forward home.
const oldPages = ['', '/about', '/graphics', '/publications', '/substack'];
const retiredWorks = ['amplio-3-layers', 'nini-poll', 'niv-in-a-hood-website', 'shakuf-infographic'];
const redirects = {
  ...Object.fromEntries(['en', 'he'].flatMap((lang) => oldPages.map((p) => [`/${lang}${p}`, '/']))),
  ...Object.fromEntries(['en', 'he'].flatMap((lang) => retiredWorks.map((w) => [`/${lang}/graphics/${w}`, '/']))),
  '/en/graphics/[slug]': '/[slug]',
  '/he/graphics/[slug]': '/[slug]',
  '/en/products/[slug]': '/[slug]',
  '/en/publications/[slug]': '/[slug]',
};

export default defineConfig({
  site: 'https://shapiraniv.com',
  output: 'static',
  redirects,
  // A map of every page for search engines (sitemap-index.xml), minus the 404 page and the old
  // addresses that only forward.
  integrations: [sitemap({ filter: (page) => !page.includes('/404') && !/^https:\/\/shapiraniv\.com\/(en|he)\//.test(page) })],
  build: {
    format: 'directory'
  }
});
