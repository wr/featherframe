// Where a featherframe.app visit came from, so the shop can say how an order's buyer found the frame (W-1294). A port of
// the visit rules in the shop's src/lib/stats.ts: the same tag, the same names for referring sites, so its Stats tab
// and orders read in the same words ("Google, via featherframe.app"). The visit lives in the tab's sessionStorage and
// nowhere else; only a checkout, or a link followed to the shop, sends it.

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

/** What a tab remembers of its visit: where it came from. */
export interface Visit {
  src: string;
}

/** The referrer of a buyer who canceled on Stripe's page: the visit they left goes on. */
const STRIPE_CHECKOUT = 'checkout.stripe.com';

/**
 * The visit after a page load, by the shop's rule (its pageView). A load that only continues the tab's visit keeps
 * it: a reload, back or forward, a return from Stripe's page, or a load with no referrer, so long as the address carries no tag or the visit's own
 * tag (it stays in the address bar through reloads). Otherwise a tag, or a referrer from another host (none counts
 * as another), starts a visit; a page reached from this site continues the tab's visit.
 */
export function visitAfterLoad(
  prev: Visit | null,
  page: { tag: string | null; referrerHost: string; host: string; reload?: boolean },
): Visit {
  const tag = cleanTag(page.tag);
  const continues = prev !== null && (tag === null || tag === prev.src) && (page.reload === true || page.referrerHost === '' || page.referrerHost === STRIPE_CHECKOUT);
  if (!continues && (tag !== null || page.referrerHost !== page.host)) return { src: visitSource(page.tag, page.referrerHost) };
  return prev ?? { src: 'direct' };
}

const KEY = 'visit';

/** The tab's visit, or null when there is none or what is stored isn't one (the shop drops a source it can't store). */
function load(): Visit | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    const v: unknown = raw ? JSON.parse(raw) : null;
    if (!v || typeof v !== 'object') return null;
    const { src } = v as Record<string, unknown>;
    return typeof src === 'string' && SRC_RE.test(src) ? { src } : null;
  } catch {
    return null;
  }
}

/** Note this page load's visit in the tab and return it. Never throws: a checkout goes ahead without one. */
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
    const v = visitAfterLoad(load(), { tag: linkTag(q), referrerHost, host: location.host, reload });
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

/** The visit as the shop stores it on an order: this site, and what brought the visitor to it when that is known. */
export const orderSource = (src: string): string =>
  src === 'direct' || src === 'featherframe.app' ? 'featherframe.app' : `featherframe.app--${src}`.slice(0, 60);

/** A link as it is followed: one to the shop says what brought the visitor here (`?via=`, which the shop reads and
 *  takes out of the address), unless that is unknown. */
export function passSource(href: string, src: string): string {
  const url = new URL(href);
  if (url.host !== 'shop.wells.ee' || src === 'direct' || src === 'featherframe.app') return href;
  url.searchParams.set('via', src);
  return url.href;
}

/** Pass it along on every link to the shop, a new tab included. The address changes only for the click, so a copied
 *  link stays clean. */
export function passSourceOnClick(src: string): void {
  const follow = (e: MouseEvent) => {
    if (e.type === 'auxclick' && e.button !== 1) return;
    const a = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>('a[href^="https://shop.wells.ee/"]') : null;
    const was = a?.getAttribute('href');
    if (!a || !was) return;
    a.setAttribute('href', passSource(was, src));
    setTimeout(() => a.setAttribute('href', was));
  };
  document.addEventListener('click', follow, true);
  document.addEventListener('auxclick', follow, true);
}
