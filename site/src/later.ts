// The pre-order panel's signup, for someone outside the US or not ready to order: their address goes to the shop's
// Featherframe waitlist, marked as asking about the next batch, for one email when that opens. Cloudflare's Turnstile
// checks that a person sent it, as the shop asks, and loads only once someone starts on the field.

const SHOP = 'https://shop.wells.ee';
// The widget shared with shop.wells.ee. It allows only featherframe.app and shop.wells.ee, so anywhere else (a local
// build, the tests, a preview) there is no widget and no token, which the live shop refuses.
const SITEKEY = /(^|\.)featherframe\.app$/.test(location.hostname) ? '0x4AAAAAAFOfJDjggtLNspib' : '';

interface Turnstile {
  render(el: HTMLElement, opts: Record<string, unknown>): string;
  reset(id: string): void;
}

/** The widget in `host`, shown only if it needs the visitor. */
function turnstile(host: HTMLElement) {
  let api: Turnstile | null = null;
  let widget = '';
  let token = '';
  let started = false;
  let waiting: ((t: string) => void)[] = [];

  function load(): void {
    if (!SITEKEY || started) return;
    started = true;
    const s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    s.onload = () => {
      api = (window as unknown as { turnstile: Turnstile }).turnstile;
      widget = api.render(host.appendChild(document.createElement('div')), {
        sitekey: SITEKEY,
        action: 'waitlist',
        appearance: 'interaction-only',
        // its usual box is at least 300px wide, more than the panel has on the narrowest phones
        size: host.clientWidth < 300 ? 'compact' : 'flexible',
        callback: (t: string) => {
          token = t;
          waiting.splice(0).forEach((give) => give(t));
        },
        'expired-callback': () => { token = ''; },
        // handled: token() gives up after its own wait, and Turnstile retries meanwhile
        'error-callback': () => true,
      });
    };
    s.onerror = () => { started = false; s.remove(); };
    document.head.append(s);
  }

  return {
    load,
    /** A token, or null when none comes in 20 seconds. Without a sitekey, '' at once. */
    token(): Promise<string | null> {
      if (!SITEKEY) return Promise.resolve('');
      load();
      if (token) return Promise.resolve(token);
      return new Promise((resolve) => {
        const give = (t: string) => { clearTimeout(timer); resolve(t); };
        const timer = setTimeout(() => { waiting = waiting.filter((w) => w !== give); resolve(null); }, 20_000);
        waiting.push(give);
      });
    },
    /** A token is good for one request: ask for the next. */
    reset(): void {
      token = '';
      if (api && widget) api.reset(widget);
    },
  };
}

/** `src`: where the visit came from (visit.ts), kept with the signup. */
export function startLater(form: HTMLFormElement, src: string): void {
  const status = form.querySelector<HTMLElement>('[role="status"]')!;
  const button = form.querySelector<HTMLButtonElement>('button')!;
  const email = form.querySelector<HTMLInputElement>('[name="email"]')!;
  const check = turnstile(form);
  const say = (text: string) => { status.textContent = text; status.hidden = !text; };
  form.addEventListener('focusin', () => check.load());

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (button.disabled) return;
    const sent = new FormData(form);
    // the address stays as sent until the shop answers, so the one confirmed is the one on screen
    button.disabled = true;
    email.readOnly = true;
    say('');
    let error = 'The address could not be sent. Try again.';
    try {
      const token = await check.token();
      if (token === null) error = 'The form could not be verified. Reload the page and try again.';
      else {
        const res = await fetch(`${SHOP}/api/waitlist`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({
            slug: 'featherframe', later: true, source: 'featherframe', src,
            email: String(sent.get('email')).trim(), website: sent.get('website'), turnstile: token,
          }),
        });
        const answer = await res.json() as { ok?: boolean; error?: string };
        if (res.ok && answer.ok) {
          form.dataset.done = '';
          say('You will be emailed when the next batch opens.');
          status.focus();
          return;
        }
        if (answer.error) error = answer.error;
      }
    } catch { /* offline, or the shop is down: the message as it is */ }
    say(error);
    check.reset();
    button.disabled = false;
    email.readOnly = false;
  });
}
