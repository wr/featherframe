// Pre-order, without leaving the page (W-1294): every Pre-order button opens a panel with the frame on sale, its
// price, its shipping and its batch, as the shop has them at that moment (GET /api/offer), and its Check out goes
// straight to Stripe's payment page. The shop does the rest: the price charged, the count, the order, the emails and
// the page after paying. Canceled on Stripe's page, the buyer comes back here (?canceled=1) to the panel they left.
// The buttons stay links to the shop's product page: that is where they go with no script, opened in a new tab, or
// when the shop can't be reached from here. Under Check out, someone who isn't ordering can leave an address (later.ts).

import { startLater } from './later';
import { noteVisit, orderSource, passSourceOnClick } from './visit';

const SHOP = 'https://shop.wells.ee';
const PRODUCT = `${SHOP}/products/featherframe/`;
const SLUG = 'featherframe';
const VARIANT = 'color-13';

/** What the shop's src/worker/offer.ts answers. */
interface Offer {
  left: number;
  priceCents: number;
  shippingCents: number;
  ships: string | null;
  batch: number | null;
  usOnly: string | null;
  cancel: string | null;
}

const usd = (cents: number) => `$${(cents / 100).toFixed(cents % 100 ? 2 : 0)}`;

export function startPreorder(): void {
  const src = noteVisit()?.src ?? 'direct';
  passSourceOnClick(src);
  const panel = document.querySelector<HTMLDialogElement>('#preorder');
  if (!panel || typeof panel.showModal !== 'function') return;
  const part = (name: string) => panel.querySelector<HTMLElement>(`[data-o="${name}"]`)!;
  const button = part('checkout') as HTMLButtonElement;
  const error = part('error');
  startLater(part('later') as HTMLFormElement, src);
  let offer: Offer | null = null;
  let asked = 0;

  const text = (name: string, value: string | null) => {
    part(name).textContent = value ?? '';
    part(name).hidden = !value;
  };
  /** loading: the shop hasn't answered; on: on sale; out: none left; off: the shop can't be reached. */
  const state = (s: 'loading' | 'on' | 'out' | 'off') => {
    panel.dataset.state = s;
    button.disabled = s !== 'on';
    button.textContent = 'Check out';
  };

  async function load() {
    const mine = ++asked;
    offer = null;
    state('loading');
    let got: Offer | null = null;
    try {
      const res = await fetch(`${SHOP}/api/offer?slug=${SLUG}&variant=${VARIANT}`, { signal: AbortSignal.timeout(8000) });
      if (res.ok) got = await res.json() as Offer;
    } catch { /* the shop's own page, below */ }
    if (mine !== asked) return;
    if (!got) return state('off');
    if (got.left < 1) return state('out');
    offer = got;
    text('price', usd(got.priceCents));
    text('shipping', usd(got.shippingCents));
    text('total', usd(got.priceCents + got.shippingCents));
    text('batch', [got.batch ? `Batch ${got.batch}` : '', got.ships ? `ships ${got.ships}` : ''].filter(Boolean).join(' · '));
    text('left', got.batch ? `${got.left} left` : null);
    text('limit', got.usOnly);
    text('cancel', got.cancel);
    text('later-q', got.usOnly ? 'Outside the US, or not ready to order?' : 'Not ready to order?');
    state('on');
  }

  function open(canceled = false) {
    part('canceled').hidden = !canceled;
    error.hidden = true;
    if (!panel!.open) panel!.showModal();
    void load();
  }

  async function checkout() {
    if (!offer || button.disabled) return;
    button.disabled = true;
    button.textContent = 'Opening checkout…';
    error.hidden = true;
    let message = 'Checkout could not start. Try again.';
    try {
      const res = await fetch(`${SHOP}/api/checkout`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          items: [{ slug: SLUG, variantId: VARIANT, qty: 1 }],
          country: 'US',
          src: orderSource(src),
          // the batch the panel shows: the shop refuses if it filled in the meantime, and says which is next
          ...(offer.batch ? { batch: offer.batch } : {}),
        }),
      });
      const answer = await res.json() as { url?: string; error?: string };
      if (res.ok && answer.url) {
        location.assign(answer.url);
        return;
      }
      if (answer.error) message = answer.error;
    } catch { /* offline, or the shop is down: the message as it is */ }
    // the reason, over what the shop has now
    await load();
    error.textContent = message;
    error.hidden = false;
  }

  for (const a of document.querySelectorAll<HTMLAnchorElement>(`a.btn[href="${PRODUCT}"]`)) {
    a.setAttribute('aria-haspopup', 'dialog');
    a.addEventListener('click', (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      open();
    });
  }
  button.addEventListener('click', () => void checkout());
  part('close').addEventListener('click', () => panel.close());
  // a press outside the panel: on the dialog itself, whose content fills it
  panel.addEventListener('click', (e) => { if (e.target === panel) panel.close(); });
  // Back from Stripe's page with the browser's own Back button: the page as it was left, its button still busy
  addEventListener('pageshow', (e) => { if (e.persisted && panel.open) open(); });

  const url = new URL(location.href);
  if (url.searchParams.has('canceled')) {
    url.searchParams.delete('canceled');
    history.replaceState(history.state, '', url);
    open(true);
  }
}
