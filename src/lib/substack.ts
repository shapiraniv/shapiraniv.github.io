/**
 * Niv's Substack posts, read from the feed at build time.
 *
 * The feed is read once per build (every page asks the same promise) straight from Substack. Each
 * good read is saved to src/data/substack-posts.json; if a later read fails (network, Substack down),
 * the build uses that saved list, so the Writing section is never silently empty. The saved file is
 * committed, so a fresh checkout (CI) has it too.
 */
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

export interface SubstackPost {
  id: string;
  title: string;
  description: string;
  link: string;
  pubDate: string;
  year: string;
}

const FEED_URL = 'https://nivshapira.substack.com/feed';
const SAVED = join(process.cwd(), 'src/data/substack-posts.json');

function decode(text: string): string {
  return text
    .replace(/^<!\[CDATA\[([\s\S]*)\]\]>$/, '$1')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&#x([0-9a-f]+);/gi, (_, hex: string) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&#(\d+);/g, (_, dec: string) => String.fromCodePoint(Number(dec)))
    .replace(/&hellip;/g, '…')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim();
}

/** The text inside the first <tag>…</tag> of an RSS item. */
function field(item: string, tag: string): string {
  const match = item.match(new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`));
  return match ? match[1].trim() : '';
}

function slugFromLink(link: string): string {
  const match = link.match(/\/p\/([^/?#]+)/);
  return match ? match[1] : link;
}

function parseFeed(xml: string): SubstackPost[] {
  const items = xml.match(/<item>[\s\S]*?<\/item>/g) ?? [];
  const posts = items.map((item) => {
    const link = decode(field(item, 'link'));
    const date = new Date(decode(field(item, 'pubDate')));
    const pubDate = Number.isNaN(date.getTime()) ? '' : date.toISOString();
    return {
      id: slugFromLink(link),
      title: decode(field(item, 'title')),
      description: decode(field(item, 'description')),
      link,
      pubDate,
      year: pubDate ? pubDate.slice(0, 4) : '',
    };
  });
  return posts.filter((p) => p.title && p.link).sort((a, b) => b.pubDate.localeCompare(a.pubDate));
}

async function readSaved(): Promise<SubstackPost[]> {
  try {
    return JSON.parse(await readFile(SAVED, 'utf-8')) as SubstackPost[];
  } catch (err) {
    console.warn('[substack] no saved posts to fall back on:', err);
    return [];
  }
}

/** Keep the latest good list, writing only when it changed (so the dev server doesn't reload for nothing). */
async function save(posts: SubstackPost[]): Promise<void> {
  const text = JSON.stringify(posts, null, 2) + '\n';
  const old = await readFile(SAVED, 'utf-8').catch(() => '');
  if (old !== text) await writeFile(SAVED, text, 'utf-8');
}

async function load(): Promise<SubstackPost[]> {
  try {
    const res = await fetch(FEED_URL, {
      headers: { 'User-Agent': 'Mozilla/5.0 (site build)' },
      // A feed that never answers must not hold up the deploy: give up and use the saved list.
      signal: AbortSignal.timeout(10_000),
    });
    if (!res.ok) throw new Error(`feed answered ${res.status}`);
    const posts = parseFeed(await res.text());
    if (posts.length === 0) throw new Error('feed had no posts');
    await save(posts);
    return posts;
  } catch (err) {
    const saved = await readSaved();
    console.warn(`[substack] could not read the feed (${err}); using ${saved.length} saved posts`);
    return saved;
  }
}

let once: Promise<SubstackPost[]> | undefined;

export function getSubstackPosts(): Promise<SubstackPost[]> {
  once ??= load();
  return once;
}
