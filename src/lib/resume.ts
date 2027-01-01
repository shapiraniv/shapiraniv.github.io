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
  /** Where the phrase leads. */
  href: string;
  /** Where the margin picture leads, when not the same place (e.g. the picture itself). */
  picHref?: string;
}

// Works shown in the margins; each hangs its banner (a small thumbnail made for this).
const WORK_IDS = [
  'tamar-explainer-2', 'tamar-explainer', 'tamar-business-overview', 'declining-clot', 'niv-in-a-hood-logos',
  'nini-gia', 'nini-games', 'the-lolluitar', 'waterclimbs', 'reincarnation', 'tabula-rasa', 'no-more-walking-to-school', 'al-af-shmo', 'north-pole',
];

const MABUA = { en: 'Mabua Haifa', he: 'מבוע חיפה' };

// 'Almost', a learning series Niv created for Mabua Haifa: no page of its own; the picture and the
// phrase open its flyer. (The source sheets reprint whole poems and book passages, so they stay off the site.)
const ALMOST = { en: "'Almost', a learning series for Mabua Haifa", he: "'כמעט', סדרת לימוד למבוע חיפה" };

// His seminar paper on DORA, kept on the site: the picture is the paper's own map of the maze.
const DORA = { en: 'Seminar paper: DORA in a mouse labyrinth', he: 'עבודה סמינריונית: DORA במבוך עכברים' };

// 3D models from the Tamar Robotics clot database (skull, clot, planned entry path). Only these
// pictures are shown; no CT scans and no measurements. The picture opens the full set in the viewer.
const WORKSPACE = { en: '3D models of clots and the planned entry path', he: 'מודלים תלת-ממדיים של קרישים ומסלול הכניסה המתוכנן' };

// The Beyond Intelligence forum: the phrase opens the President's Office announcement of the forum
// (Mosaic is a founding partner); the picture opens the full photo of Niv with the President.
const FORUM = { en: 'With President Herzog at the forum', he: 'עם הנשיא הרצוג בפורום' };
const FORUM_IMG = '/img/beyond-intelligence/with-president-herzog';
const FORUM_ANNOUNCEMENT =
  'https://www.president.gov.il/en/the-office-of-the-president-and-the-national-ai-directorate-in-the-prime-ministers-office-launch-the-beyond-intelligence-forum-on-the-future-of-humanity-and-society-in-the-a/';

/** Every linked project, by id. */
export async function getResumeProjects(lang: Lang): Promise<Record<string, ResumeProject>> {
  const works = await getCollection('works');
  const products = await getCollection('products');
  const list: ResumeProject[] = [
    ...publications.map((p) => ({ id: p.id, title: p.title[lang], img: coverOf(p, lang), href: `/${p.id}/` })),
    ...products.map(({ data: p }) => ({ id: p.id, title: p.title[lang], img: `/${p.card}`, href: `/${p.id}/` })),
    ...WORK_IDS.map((id) => {
      const work = works.find((w) => w.data.id === id);
      if (!work) throw new Error(`résumé: no work "${id}" in src/content/works/`);
      return { id, title: work.data.title[lang], img: `/${work.data.banner}`, href: `/${id}/` };
    }),
    { id: 'tamar-workspace', title: WORKSPACE[lang], img: '/img/tamar-workspace/clot-model-square.webp', href: '/img/tamar-workspace/clot-models.webp' },
    { id: 'dora', title: DORA[lang], img: '/img/dora/maze.png', href: '/papers/dora-exploration-seminar-2024.pdf' },
    { id: 'beyond-intelligence', title: FORUM[lang], img: `${FORUM_IMG}-square.jpg`, href: FORUM_ANNOUNCEMENT, picHref: `${FORUM_IMG}.jpg` },
    { id: 'almost', title: ALMOST[lang], img: '/img/mabua-almost/almost-thumb.webp', href: '/img/mabua-almost/almost-flyer.webp' },
    { id: 'mabua-haifa', title: MABUA[lang], img: '/img/mabua-haifa/mabua-haifa-logo-500x500.jpg', href: 'https://linktr.ee/mabua.haifa' },
  ];
  return Object.fromEntries(list.map((p) => [p.id, p]));
}
