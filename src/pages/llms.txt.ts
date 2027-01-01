/**
 * /llms.txt: a plain-text summary of the site for AI assistants and the tools that read it, built
 * from the same data as the pages (so it can't drift from them). No email or phone.
 */
import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import { publications } from '../data/publications';
import { getSubstackPosts } from '../lib/substack';
import { useTranslations } from '../i18n/utils';

export const GET: APIRoute = async ({ site }) => {
  const t = useTranslations('en');
  const url = (path: string) => new URL(path, site).href;
  const products = await getCollection('products');
  // Earlier animation and design work, listed after the current work (newest first).
  const allWorks = (await getCollection('works')).map((w) => w.data).sort((a, b) => b.year.localeCompare(a.year));
  const works = allWorks.filter((w) => w.kind === 'graphics');
  const community = allWorks.filter((w) => w.kind === 'community');
  const posts = await getSubstackPosts();

  const lines = [
    `# ${t('site.name')}`,
    '',
    `> ${t('cv.role')}. ${t('cv.profile')}`,
    '',
    `Resume and projects: ${url('/')}`,
    '',
    '## Publications',
    ...publications.map((p) => `- [${p.title.en}](${url(`/${p.id}/`)}) (${p.year}, ${p.authors}): ${p.description.en}`),
    '',
    '## Products built',
    ...products.map(({ data: p }) => `- [${p.title.en}](${url(`/${p.id}/`)}): ${p.tagline.en}`),
    '',
    '## Writing',
    ...posts.map((p) => `- [${p.title}](${p.link}) (${p.year})`),
    '',
    '## Community',
    "Niv co-leads Mabua Haifa (https://linktr.ee/mabua.haifa), a liberal Jewish study community, for which he created the learning series 'Almost' (near misses and longing, through poetry, mathematics, music and psychoanalysis) and 'Twice Translation, Once Scripture' (why the same poem is translated again and again, from Hofstadter's translators to AI models).",
    ...community.map((w) => `- [${w.title.en}](${url(`/${w.id}/`)}) (${w.year}): ${w.description.en.replace(/\n\n/g, ' ')}`),
    '',
    '## Earlier work and side projects: animation and design',
    'Before turning to AI policy, Niv worked in 3D animation and design: client work and his own short films.',
    ...works.map((w) => `- [${w.title.en}](${url(`/${w.id}/`)}) (${w.year}): ${w.description.en.replace(/\n\n/g, ' ')}`),
    '',
    '## Elsewhere',
    '- [LinkedIn](https://www.linkedin.com/in/niv-shapira/)',
    '- [Substack](https://nivshapira.substack.com)',
    '',
  ];
  return new Response(lines.join('\n'), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
