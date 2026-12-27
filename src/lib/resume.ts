/**
 * The projects the home page (Niv's résumé) links to: each one's picture hangs in the margin beside
 * the phrase that names it. Titles come from where each project lives (works, products,
 * publications), so they read the same here as on the project's own page, in either language.
 */
import { getCollection } from 'astro:content';
import { publications, coverOf } from '../data/publications';

export type Lang = 'en' | 'he';

export interface ResumeProject {
  id: string;
  title: string;
  img: string;
  href: string;
}

// Works shown in the margins, with the picture to use for each (most use their banner).
const WORK_IMAGES: Record<string, string> = {
  'tamar-explainer-2': 'img/tamar-explainer-2/tamar-explainer-2-01.png',
  'tamar-explainer': 'img/tamar-explainer/tamar-explainer-banner-500x500.jpg',
  'tamar-business-overview': 'img/tamar-business-overview/tamar-business-overview-banner-blurred-500x500.jpg',
  'declining-clot': 'img/declining-clot/declining-clot-banner-500x500.jpg',
  'niv-in-a-hood-logos': 'img/niv-in-a-hood-logos/niv-in-a-hood-logos-banner-500x500.jpg',
  'nini-gia': 'img/nini-gia/nini-gia-banner-500x500.jpg',
  'nini-games': 'img/nini-games/nini-games-banner-500x500.jpg',
  'the-lolluitar': 'img/the-lolluitar/the-lolluitar-banner-500x500.jpg',
  'waterclimbs': 'img/waterclimbs/waterclimbs-banner-500x500.jpg',
  'reincarnation': 'img/reincarnation/reincarnation-banner-500x500.jpg',
  'tabula-rasa': 'img/tabula-rasa/tabula-rasa-banner-500x500.jpg',
};

const MABUA = { en: 'Mabua Haifa', he: 'מבוע חיפה' };

// His seminar paper on DORA, kept on the site: the picture is the paper's own map of the maze.
const DORA = { en: 'Seminar paper: DORA in a mouse labyrinth', he: 'עבודה סמינריונית: DORA במבוך עכברים' };

// 3D models from the Tamar Robotics clot database (skull, clot, planned entry path). Only these
// pictures are shown; no CT scans and no measurements. The picture opens the full set in the viewer.
const WORKSPACE = { en: '3D models of clots and the planned entry path', he: 'מודלים תלת-ממדיים של קרישים ומסלול הכניסה המתוכנן' };

// The Beyond Intelligence forum has no page of its own: its picture opens the full photo.
const FORUM = { en: 'With President Herzog at the forum', he: 'עם הנשיא הרצוג בפורום' };
const FORUM_IMG = '/img/beyond-intelligence/with-president-herzog';

/** Every linked project, by id. */
export async function getResumeProjects(lang: Lang): Promise<Record<string, ResumeProject>> {
  const works = await getCollection('works');
  const products = await getCollection('products');
  const list: ResumeProject[] = [
    ...publications
      .filter((p) => p.id === 'mosaic-model' || p.id === 'mosaic-ai-infra')
      .map((p) => ({ id: p.id, title: p.title[lang], img: coverOf(p, lang), href: `/${p.id}/` })),
    ...products.map(({ data: p }) => ({ id: p.id, title: p.title[lang], img: `/${p.card}`, href: `/${p.id}/` })),
    ...Object.entries(WORK_IMAGES).map(([id, img]) => {
      const work = works.find((w) => w.data.id === id);
      if (!work) throw new Error(`résumé: no work "${id}" in src/content/works/`);
      return { id, title: work.data.title[lang], img: `/${img}`, href: `/${id}/` };
    }),
    { id: 'tamar-workspace', title: WORKSPACE[lang], img: '/img/tamar-workspace/clot-model-square.webp', href: '/img/tamar-workspace/clot-models.webp' },
    { id: 'dora', title: DORA[lang], img: '/img/dora/maze.png', href: '/papers/dora-exploration-seminar-2024.pdf' },
    { id: 'beyond-intelligence', title: FORUM[lang], img: `${FORUM_IMG}-square.jpg`, href: `${FORUM_IMG}.jpg` },
    { id: 'mabua-haifa', title: MABUA[lang], img: '/img/mabua-haifa/mabua-haifa-logo-500x500.jpg', href: 'https://linktr.ee/mabua.haifa' },
  ];
  return Object.fromEntries(list.map((p) => [p.id, p]));
}
