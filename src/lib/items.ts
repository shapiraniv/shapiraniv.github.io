/**
 * Everything Niv has made, as one list for the home page grid: publications, products,
 * animation & graphics works, and Substack posts, newest first. The filters on the home page pick by `type`.
 */
import { getCollection } from 'astro:content';
import { getSubstackPosts } from './substack';
import { publications, coverOf } from '../data/publications';

export type Lang = 'en' | 'he';
export type ItemType = 'publication' | 'product' | 'graphics' | 'substack';

export interface Item {
  type: ItemType;
  title: string;
  /** Picture for the card; posts have none and show their title on paper instead. */
  thumbnail: string | null;
  link: string;
  year: string;
}

export async function getItems(lang: Lang): Promise<Item[]> {
  const works = await getCollection('works');
  const products = await getCollection('products');
  const posts = await getSubstackPosts();

  // Publications and works only know their year, so they count as Jan 1 of it:
  // a post with a real date in the same year sorts ahead of them.
  const dated: { sortDate: string; item: Item }[] = [
    ...publications.map((p) => ({
      sortDate: `${p.year}-01-01`,
      item: { type: 'publication' as const, title: p.title[lang], thumbnail: coverOf(p, lang), link: `/${p.id}/`, year: p.year },
    })),
    ...products.map((p) => ({
      sortDate: p.data.date,
      item: { type: 'product' as const, title: p.data.title[lang], thumbnail: `/${p.data.card}`, link: `/${p.data.id}/`, year: p.data.year },
    })),
    ...works.map((w) => ({
      sortDate: `${w.data.year}-01-01`,
      item: { type: 'graphics' as const, title: w.data.title[lang], thumbnail: `/${w.data.banner}`, link: `/${w.data.id}/`, year: w.data.year },
    })),
    ...posts.map((p) => ({
      sortDate: p.pubDate || `${p.year}-01-01`,
      item: { type: 'substack' as const, title: p.title, thumbnail: null, link: p.link, year: p.year },
    })),
  ];
  return dated.sort((a, b) => (a.sortDate < b.sortDate ? 1 : a.sortDate > b.sortDate ? -1 : 0)).map((d) => d.item);
}
