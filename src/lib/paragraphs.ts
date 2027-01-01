/**
 * A work's description may run to a few paragraphs: a blank line in its text starts a new one on the
 * page. Search results, link previews and llms.txt get it as one line.
 */
export const paragraphs = (text: string): string[] => text.split('\n\n');

export const oneLine = (text: string): string => paragraphs(text).join(' ');
