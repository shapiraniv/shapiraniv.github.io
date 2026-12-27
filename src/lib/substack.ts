/**
 * Niv's Substack posts, read from the feed at build time.
 *
 * The feed is read once per build (every page asks the same promise). Two routes are tried in turn:
 * straight from Substack, then through rss2json, a feed-reading service that fetches it from its own
 * servers (Substack sometimes refuses GitHub's build machines with a 403). Each good read is saved to
 * src/data/substack-posts.json; if both routes fail, the build uses that saved list, so the Writing
 * section is never silently empty. The saved file is committed, so a fresh checkout (CI) has it too.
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
const RSS2JSON_URL = `https://api.rss2json.com/v1/api.json?rss_url=${encodeURIComponent(FEED_URL)}`;
// A route that never answers must not hold up the deploy.
const TIMEOUT_MS = 10_000;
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

/** One post from either route: raw title, link, date and description as the route gives them. */
function toPost(raw: { title: string; link: string; date: string; description: string }): SubstackPost {
  const link = decode(raw.link);
  const date = new Date(raw.date);
  const pubDate = Number.isNaN(date.getTime()) ? '' : date.toISOString();
  return {
    id: slugFromLink(link),
    title: decode(raw.title),
    description: decode(raw.description),
    link,
    pubDate,
    year: pubDate ? pubDate.slice(0, 4) : '',
  };
}

function tidy(posts: SubstackPost[]): SubstackPost[] {
  const good = posts.filter((p) => p.title && p.link).sort((a, b) => b.pubDate.localeCompare(a.pubDate));
  if (good.length === 0) throw new Error('feed had no posts');
  return good;
}

/** Route 1: the RSS feed straight from Substack. */
async function fromSubstack(): Promise<SubstackPost[]> {
  const res = await fetch(FEED_URL, {
    headers: { 'User-Agent': 'Mozilla/5.0 (site build)' },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!res.ok) throw new Error(`Substack answered ${res.status}`);
  const items = (await res.text()).match(/<item>[\s\S]*?<\/item>/g) ?? [];
  return tidy(
    items.map((item) =>
      toPost({
        title: field(item, 'title'),
        link: field(item, 'link'),
        date: decode(field(item, 'pubDate')),
        description: field(item, 'description'),
      }),
    ),
  );
}

interface Rss2JsonItem {
  title?: string;
  link?: string;
  pubDate?: string;
  description?: string;
}

/** Route 2: the same feed through rss2json, whose dates are "YYYY-MM-DD HH:MM:SS" in UTC. */
async function fromRss2Json(): Promise<SubstackPost[]> {
  const res = await fetch(RSS2JSON_URL, { signal: AbortSignal.timeout(TIMEOUT_MS) });
  if (!res.ok) throw new Error(`rss2json answered ${res.status}`);
  const data = (await res.json()) as { status?: string; message?: string; items?: Rss2JsonItem[] };
  if (data.status !== 'ok') throw new Error(`rss2json said ${data.status}: ${data.message ?? ''}`);
  return tidy(
    (data.items ?? []).map((item) =>
      toPost({
        title: item.title ?? '',
        link: item.link ?? '',
        date: item.pubDate ? `${item.pubDate.replace(' ', 'T')}Z` : '',
        description: item.description ?? '',
      }),
    ),
  );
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

const ROUTES: [string, () => Promise<SubstackPost[]>][] = [
  ['Substack', fromSubstack],
  ['rss2json', fromRss2Json],
];

async function load(): Promise<SubstackPost[]> {
  const failures: string[] = [];
  for (const [name, read] of ROUTES) {
    try {
      const posts = await read();
      if (failures.length) console.warn(`[substack] ${failures.join('; ')}; read ${posts.length} posts through ${name}`);
      await save(posts);
      return posts;
    } catch (err) {
      failures.push(`${name} failed (${err})`);
    }
  }
  const saved = await readSaved();
  console.warn(`[substack] could not read the feed: ${failures.join('; ')}; using ${saved.length} saved posts`);
  return saved;
}

let once: Promise<SubstackPost[]> | undefined;

export function getSubstackPosts(): Promise<SubstackPost[]> {
  once ??= load();
  return once;
}
