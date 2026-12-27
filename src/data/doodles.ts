/** The notebook drawings a page can end with (see components/EndDoodle.astro). */
export const doodleNames = ['room', 'ring', 'curly', 'sole', 'grip', 'runner', 'portal'] as const;
export type Doodle = (typeof doodleNames)[number];

/** The work pages take turns with these, in order. */
export const workDoodles: Doodle[] = ['sole', 'grip', 'ring', 'portal'];
