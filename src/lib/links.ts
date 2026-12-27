/**
 * Which links open a new tab: only those that leave the site's pages, meaning other websites and
 * PDFs. Links to the site's own pages stay in the tab. Links to pictures stay too; the site's
 * picture viewer (Lightbox.astro) opens them over the page.
 */
export const leavesSite = (href: string): boolean => /^https?:\/\//.test(href) || /\.pdf(\?|#|$)/i.test(href);

/** Spread onto an <a>: new-tab attributes for links that leave the site, nothing otherwise. */
export const tabAttrs = (href: string): { target?: string; rel?: string } =>
  leavesSite(href) ? { target: '_blank', rel: 'noopener noreferrer' } : {};
