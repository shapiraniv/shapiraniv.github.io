export interface SubstackPost {
  id: string;
  title: string;
  description: string;
  link: string;
  pubDate: string;
  year: string;
}

interface Rss2JsonItem {
  title?: string;
  link?: string;
  pubDate?: string;
  description?: string;
}

const FEED_URL = 'https://nivshapira.substack.com/feed';
const API_URL = `https://api.rss2json.com/v1/api.json?rss_url=${encodeURIComponent(FEED_URL)}`;

function stripHtml(html: string): string {
  return html
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&#39;/g, "'")
    .replace(/&hellip;/g, '…')
    .replace(/\s+/g, ' ')
    .trim();
}

function slugFromLink(link: string): string {
  const match = link.match(/\/p\/([^/?#]+)/);
  return match ? match[1] : link;
}

function normalizePubDate(raw: string): string {
  if (!raw) return '';
  if (raw.includes('T')) return raw;
  return raw.replace(' ', 'T') + 'Z';
}

export async function getSubstackPosts(): Promise<SubstackPost[]> {
  try {
    const res = await fetch(API_URL);
    if (!res.ok) throw new Error(`rss2json ${res.status}`);
    const data = await res.json();
    if (data.status !== 'ok' || !Array.isArray(data.items)) return [];

    const posts: SubstackPost[] = (data.items as Rss2JsonItem[]).map((item) => {
      const pubDate = normalizePubDate(item.pubDate ?? '');
      const year = pubDate ? new Date(pubDate).getUTCFullYear().toString() : '';
      return {
        id: slugFromLink(item.link ?? ''),
        title: stripHtml(item.title ?? ''),
        description: stripHtml(item.description ?? ''),
        link: item.link ?? '',
        pubDate,
        year,
      };
    });

    posts.sort((a, b) => (a.pubDate < b.pubDate ? 1 : a.pubDate > b.pubDate ? -1 : 0));
    return posts;
  } catch (err) {
    console.warn('[substack] failed to fetch feed:', err);
    return [];
  }
}
