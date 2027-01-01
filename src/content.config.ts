import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const worksCollection = defineCollection({
  loader: glob({ pattern: '**/*.json', base: './src/content/works' }),
  schema: z.object({
    id: z.string(),
    title: z.object({
      en: z.string(),
      he: z.string(),
    }),
    year: z.string(),
    /** What kind of work: animation and design (the default), or community work such as Mabua Haifa's events. */
    kind: z.enum(['graphics', 'community']).default('graphics'),
    tags: z.object({
      en: z.array(z.string()),
      he: z.array(z.string()),
    }).optional(),
    description: z.object({
      en: z.string(),
      he: z.string(),
    }),
    banner: z.string(),
    /** A flyer shown beside the title (learning series), instead of in the pictures below. */
    flyer: z.string().optional(),
    /** A poem beside its translation, line against line (both must have the same number of lines). */
    poem: z
      .object({
        caption: z.object({ en: z.string(), he: z.string() }),
        original: z.object({ title: z.string(), by: z.string(), lang: z.string(), lines: z.array(z.string()) }),
        translation: z.object({ title: z.string(), by: z.string(), lang: z.string(), lines: z.array(z.string()) }),
      })
      .optional(),
    /** A learning series' meetings, in order: a title and what the meeting covered (with its sources). */
    sessions: z.array(z.object({ title: z.object({ en: z.string(), he: z.string() }), text: z.object({ en: z.string(), he: z.string() }) })).optional(),
    link: z.string().optional(),
    /** The words in the description that carry the link; without it the address is shown after the text. */
    linkText: z.object({ en: z.string(), he: z.string() }).optional(),
    media: z.array(
      z.object({
        src: z.string(),
        type: z.enum(['image', 'video']),
        embed: z.boolean().optional(),
        aspectRatio: z.string().optional(),
      })
    ),
  }),
});

/** A string in both languages. */
const bilingual = z.object({ en: z.string(), he: z.string() });

/** Products Niv built, told as cases: the problem, the decisions, what came of it. */
const productsCollection = defineCollection({
  loader: glob({ pattern: '**/*.json', base: './src/content/products' }),
  schema: z.object({
    id: z.string(),
    title: bilingual,
    tagline: bilingual,
    /** As shown on the page; may be a range. */
    year: z.string(),
    /** When it went live (YYYY-MM-DD): its place in the home grid. */
    date: z.string(),
    link: z.string().url().optional(),
    card: z.string(),
    facts: z.object({ for: bilingual, role: bilingual, status: bilingual }),
    problem: bilingual,
    /** Each decision is shown with a screenshot, a sketch of a screen, or a diagram of steps. */
    decisions: z.array(
      z.object({
        title: bilingual,
        text: bilingual,
        image: z.string().optional(),
        caption: bilingual.optional(),
        flow: z.object({ en: z.array(z.string()), he: z.array(z.string()) }).optional(),
        /** How `flow`'s steps are drawn (StepDiagram.astro): flow, row, merge, branch or loop. */
        shape: z.enum(['flow', 'row', 'merge', 'branch', 'loop']).optional(),
        /** A hand-drawn sketch of a screen instead of a screenshot (ScreenSketch.astro), with what it shows. */
        sketch: z.object({ view: z.enum(['dashboard', 'start', 'report', 'coverage', 'game']), label: bilingual }).optional(),
      })
    ),
    /** What came of it; left out when there is no real result to show. */
    outcome: bilingual.optional(),
  }),
});

export const collections = {
  works: worksCollection,
  products: productsCollection,
};
