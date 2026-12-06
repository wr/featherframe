// Where a featherframe.app visit came from, so a waitlist signup can say how its visitor found the site, as the shop's
// own form does (shop W-1114). A port of the visit rules in the shop's src/lib/stats.ts: the same tag, the same
// names for referring sites, so the shop's Waitlist tab reads both forms' sources in the same words. The visit lives
// in the tab's sessionStorage and nowhere else; only a signup sends it.

/** A source as the shop stores it: a link's tag, or a name for the referring site. */
export const SRC_RE = /^[a-z0-9.-]{1,60}$/;

/** A tag as the shop stores it: lowercase letters, digits and dashes, at most 40; null when nothing is left. */
export function cleanTag(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const t = raw
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 40)
    .replace(/-$/, '');
  return t || null;
}

/** The source a manual order stores in the shop: no visit may claim it. */
const unreserved = (t: string | null) => (t === 'manual' ? null : t);

/** A page address's tag: its ?ref=, else its utm_source (ChatGPT's links carry utm_source=chatgpt.com), cleaned;
 *  null when it has none. The shop's discount ?code= has no meaning here. */
export function linkTag(params: URLSearchParams): string | null {
  return unreserved(cleanTag(params.get('ref'))) ?? unreserved(cleanTag(params.get('utm_source')));
}

/** Where a visit came from: its tag, else a name for the referrer's host ('direct' with none). */
export function visitSource(tag: string | null | undefined, referrerHost: string): string {
  const t = cleanTag(tag);
  if (t) return t;
  const h = referrerHost.toLowerCase().replace(/^www\./, '');
  if (!h) return 'direct';
  if (h === 'wells.ee') return 'wells.ee';
  if (h === 'shop.wells.ee') return 'shop.wells.ee';
  if (h === 'youtube.com' || h === 'youtu.be' || h.endsWith('.youtube.com')) return 'youtube';
  if (h === 'featherframe.app' || h.endsWith('.featherframe.app')) return 'featherframe.app';
  if (/^google\.[a-z.]+$/.test(h)) return 'google';
  return h.replace(/[^a-z0-9.-]/g, '').slice(0, 60) || 'direct';
}

/** What a tab remembers of its visit: where it came from, and the entry link's utm_campaign. */
export interface Visit {
  src: string;
  campaign?: string;
}

const fresh = (src: string, campaign?: string | null): Visit => (campaign ? { src, campaign } : { src });

/**
 * The visit after a page load, by the shop's rule (its pageView). A load that only continues the tab's visit keeps
 * it: a reload, back or forward, or a load with no referrer, so long as the address carries no tag or the visit's own
 * tag (it stays in the address bar through reloads). Otherwise a tag, or a referrer from another host (none counts
 * as another), starts a visit; a page reached from this site continues the tab's visit.
 */
export function visitAfterLoad(
  prev: Visit | null,
  page: { tag: string | null; campaign?: string | null; referrerHost: string; host: string; reload?: boolean },
): Visit {
  const tag = cleanTag(page.tag);
  const continues = prev !== null && (tag === null || tag === prev.src) && (page.reload === true || page.referrerHost === '');
  if (!continues && (tag !== null || page.referrerHost !== page.host)) return fresh(visitSource(page.tag, page.referrerHost), cleanTag(page.campaign));
  return prev ?? fresh('direct');
}

const KEY = 'visit';

/** The tab's visit, or null when there is none or what is stored isn't one (the shop drops a source it can't store). */
function load(): Visit | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    const v: unknown = raw ? JSON.parse(raw) : null;
    if (!v || typeof v !== 'object') return null;
    const { src, campaign } = v as Record<string, unknown>;
    if (typeof src !== 'string' || !SRC_RE.test(src)) return null;
    // A campaign that isn't a clean tag is dropped, not the visit.
    return fresh(src, typeof campaign === 'string' && cleanTag(campaign) === campaign ? campaign : null);
  } catch {
    return null;
  }
}

/** Note this page load's visit in the tab and return it. Never throws: a signup goes ahead without one. */
export function noteVisit(): Visit | null {
  try {
    let referrerHost = '';
    try {
      referrerHost = document.referrer ? new URL(document.referrer).host : '';
    } catch {
      /* an unparsable referrer counts as none */
    }
    // A reload or back/forward keeps the old referrer; it continues the visit.
    let reload = false;
    try {
      const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined;
      reload = nav?.type === 'reload' || nav?.type === 'back_forward';
    } catch {
      /* no navigation timing: treat as a fresh load */
    }
    const q = new URLSearchParams(location.search);
    const v = visitAfterLoad(load(), { tag: linkTag(q), campaign: q.get('utm_campaign'), referrerHost, host: location.host, reload });
    try {
      sessionStorage.setItem(KEY, JSON.stringify(v));
    } catch {
      /* storage blocked: this load still knows its visit, a later one in the tab won't */
    }
    return v;
  } catch {
    return null;
  }
}
