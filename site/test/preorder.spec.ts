import { expect, test, type Page } from '@playwright/test';

// Pre-order's panel (preorder.ts, W-1294), with the shop's two answers stood in for.
const OFFER = {
  name: 'Featherframe — 13.3-inch Color', left: 10, priceCents: 47900, shippingCents: 1500, ships: 'by end of March', batch: 1,
  usOnly: 'Batch 1 is limited to USA orders only.', cancel: 'Cancel any time before it ships for a full refund.',
};
const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'content-type' };
const PAY = 'https://checkout.stripe.com/c/pay/test';

/** The shop: `offers` answered in turn, the last one kept; null is a shop that can't be reached. */
async function shop(page: Page, offers: (object | null)[], checkout: { status: number; json: object } = { status: 200, json: { url: PAY } }) {
  const sent: unknown[] = [];
  let n = 0;
  await page.route('https://shop.wells.ee/api/offer?*', (r) => {
    const offer = offers[Math.min(n++, offers.length - 1)];
    return offer ? r.fulfill({ json: offer, headers: cors }) : r.abort();
  });
  await page.route('https://shop.wells.ee/api/checkout', (r) => {
    sent.push(r.request().postDataJSON());
    return r.fulfill({ ...checkout, headers: cors });
  });
  await page.route(PAY, (r) => r.fulfill({ contentType: 'text/html', body: '<h1>Stripe</h1>' }));
  return sent;
}
const panel = (page: Page) => page.getByRole('dialog', { name: 'Pre-order' });

test('each Pre-order button opens the panel, with the shop\'s figures, and Check out goes to Stripe', async ({ page }) => {
  const sent = await shop(page, [OFFER]);
  await page.goto('/');
  for (const sel of ['.head .btn', '.cover .buy .btn', '.close .buy .btn']) {
    await page.locator(sel).click();
    await expect(panel(page)).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(panel(page)).toBeHidden();
    await expect(page.locator(sel)).toBeFocused();
  }
  await page.locator('.head .btn').click();
  const p = panel(page);
  for (const line of ['13.3-inch · Color', 'Batch 1 · ships by end of March', '10 left', OFFER.usOnly, OFFER.cancel, '$479', '$15', '$494'])
    await expect(p.getByText(line, { exact: true })).toBeVisible();
  await p.getByRole('button', { name: 'Check out' }).click();
  await page.waitForURL(PAY);
  expect(sent).toEqual([{ items: [{ slug: 'featherframe', variantId: 'color-13', qty: 1 }], country: 'US', src: 'featherframe.app', batch: 1 }]);
});

test('an order, and a link to the shop, say where the visit came from, through a cancel too', async ({ page }) => {
  const sent = await shop(page, [OFFER]);
  await page.route('https://shop.wells.ee/products/**', (r) => r.fulfill({ contentType: 'text/html', body: 'shop' }));
  await page.goto('/', { referer: 'https://www.google.com/' });
  await page.goto('/?canceled=1', { referer: 'https://checkout.stripe.com/' });
  await panel(page).getByRole('button', { name: 'Check out' }).click();
  await page.waitForURL(PAY);
  expect(sent).toMatchObject([{ src: 'featherframe.app--google' }]);
  await page.goto('/', { referer: 'https://checkout.stripe.com/' });
  await page.locator('.close .buy-note a').click();
  await page.waitForURL('https://shop.wells.ee/products/featherframe/gray-10/?via=google');
});

test('the panel closes on its button and on a press outside it', async ({ page }) => {
  await shop(page, [OFFER]);
  await page.goto('/');
  await page.locator('.head .btn').click();
  await panel(page).getByRole('button', { name: 'Close' }).click();
  await expect(panel(page)).toBeHidden();
  await page.locator('.head .btn').click();
  await expect(panel(page)).toBeVisible();
  await page.mouse.click(20, 400);
  await expect(panel(page)).toBeHidden();
});

test('canceled on Stripe\'s page, the buyer is back at the panel, and the address is clean', async ({ page }) => {
  await shop(page, [OFFER]);
  await page.goto('/?canceled=1');
  await expect(panel(page).getByText('Checkout was canceled. You have not been charged.')).toBeVisible();
  await expect(panel(page).getByRole('button', { name: 'Check out' })).toBeEnabled();
  expect(new URL(page.url()).search).toBe('');
});

test('a refusal says why, over what the shop has now', async ({ page }) => {
  const error = 'Batch 1 is now full. Batch 2 ships by end of May. Check out again to order from it.';
  await shop(page, [OFFER, { ...OFFER, batch: 2, ships: 'by end of May', left: 20, usOnly: null }], { status: 409, json: { error } });
  await page.goto('/');
  await page.locator('.head .btn').click();
  await panel(page).getByRole('button', { name: 'Check out' }).click();
  await expect(panel(page).getByRole('alert')).toHaveText(error);
  await expect(panel(page).getByText('Batch 2 · ships by end of May', { exact: true })).toBeVisible();
  await expect(panel(page).getByText(OFFER.usOnly)).toHaveCount(0);
  await expect(panel(page).getByRole('button', { name: 'Check out' })).toBeEnabled();
});

test('sold out, or with the shop out of reach, the panel links the shop\'s page and sells nothing', async ({ page }) => {
  await shop(page, [{ ...OFFER, left: 0, batch: null, ships: null }, null]);
  await page.goto('/');
  for (const name of ['Get an email when more are available', 'Pre-order at the shop']) {
    await page.locator('.head .btn').click();
    await expect(panel(page).getByRole('link', { name })).toHaveAttribute('href', 'https://shop.wells.ee/products/featherframe/');
    await expect(panel(page).getByRole('button', { name: 'Check out' })).toBeHidden();
    await page.keyboard.press('Escape');
  }
});

test('on a phone the panel is the window\'s width, and nothing runs past it', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await shop(page, [OFFER]);
  await page.goto('/');
  await page.locator('.head .btn').click();
  await expect(panel(page).getByText('$494')).toBeVisible();
  await expect.poll(async () => (await panel(page).boundingBox())!.x).toBe(0);
  expect(await panel(page).evaluate((e) => e.scrollWidth - e.clientWidth)).toBe(0);
});

test('someone not ordering can leave an address for the next batch', async ({ page }) => {
  await shop(page, [OFFER, { ...OFFER, batch: 2, usOnly: null }]);
  const sent: unknown[] = [];
  let fail = true;
  await page.route('https://shop.wells.ee/api/waitlist', (r) => {
    if (r.request().method() === 'OPTIONS') return r.fulfill({ status: 204, headers: cors });
    sent.push(r.request().postDataJSON());
    return r.fulfill(fail ? { status: 429, json: { error: 'Too many sign-ups from here. Try again in a minute.' }, headers: cors } : { json: { ok: true }, headers: cors });
  });
  await page.goto('/', { referer: 'https://www.google.com/' });
  await page.locator('.head .btn').click();
  const p = panel(page);
  const email = p.getByLabel('Outside the US, or not ready to order?');
  await email.fill('ada@example.com');
  await p.getByRole('button', { name: 'Email me' }).click();
  await expect(p.getByText('Too many sign-ups from here. Try again in a minute.')).toBeVisible();
  await expect(email).toHaveValue('ada@example.com');
  fail = false;
  await email.press('Enter');
  await expect(p.getByText('You will be emailed when the next batch opens.')).toBeVisible();
  await expect(email).toBeHidden();
  await expect(p.getByRole('button', { name: 'Check out' })).toBeEnabled();
  expect(sent).toHaveLength(2);
  expect(sent[1]).toEqual({ slug: 'featherframe', later: true, source: 'featherframe', src: 'google', email: 'ada@example.com', website: '', turnstile: '' });
  // a batch that ships anywhere asks only whether they are ready
  await page.reload();
  await page.locator('.head .btn').click();
  await expect(p.getByLabel('Not ready to order?', { exact: true })).toBeVisible();
});

test('the address can\'t change while it is being sent, and can again after a failure', async ({ page }) => {
  await shop(page, [OFFER]);
  let answer = () => {};
  const held = new Promise<void>((resolve) => { answer = resolve; });
  await page.route('https://shop.wells.ee/api/waitlist', async (r) => {
    if (r.request().method() === 'OPTIONS') return r.fulfill({ status: 204, headers: cors });
    await held;
    return r.fulfill({ status: 502, json: { error: 'The address could not be saved. Try again.' }, headers: cors });
  });
  await page.goto('/');
  await page.locator('.head .btn').click();
  const email = panel(page).getByRole('textbox', { name: 'Outside the US, or not ready to order?' });
  await email.fill('ada@example.com');
  await email.press('Enter');
  await expect(email).not.toBeEditable();
  answer();
  await expect(panel(page).getByText('The address could not be saved. Try again.')).toBeVisible();
  await expect(email).toBeEditable();
});

// Turnstile runs only on featherframe.app: the built page is served under that name, with a widget that draws its box.
for (const [width, size] of [[320, 'compact'], [375, 'flexible']] as const)
  test(`at ${width}px the ${size} Turnstile check fits the panel, and its token is sent`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 667 });
    await page.route('https://featherframe.app/**', async (r) => {
      const url = new URL(r.request().url());
      return r.fulfill({ response: await r.fetch({ url: baseURL + url.pathname }) });
    });
    await shop(page, [OFFER]);
    await page.route('https://challenges.cloudflare.com/**', (r) => r.fulfill({ contentType: 'text/javascript', body: `
      window.turnstile = { reset() {}, render(el, o) {
        window.asked = o.size;
        el.style.cssText = o.size === 'compact' ? 'width:150px;height:140px' : 'min-width:300px;height:65px';
        setTimeout(() => o.callback('tok'));
        return 'w';
      } };` }));
    const sent: unknown[] = [];
    await page.route('https://shop.wells.ee/api/waitlist', (r) => {
      if (r.request().method() === 'OPTIONS') return r.fulfill({ status: 204, headers: cors });
      sent.push(r.request().postDataJSON());
      return r.fulfill({ json: { ok: true }, headers: cors });
    });
    await page.goto('https://featherframe.app/');
    await page.locator('.head .btn').click();
    await panel(page).getByRole('textbox', { name: 'Outside the US, or not ready to order?' }).fill('ada@example.com');
    await expect.poll(() => page.evaluate(() => (window as unknown as { asked?: string }).asked)).toBe(size);
    expect(await panel(page).evaluate((e) => e.scrollWidth - e.clientWidth)).toBe(0);
    await panel(page).getByRole('button', { name: 'Email me' }).click();
    await expect(panel(page).getByText('You will be emailed when the next batch opens.')).toBeVisible();
    expect(sent).toMatchObject([{ email: 'ada@example.com', turnstile: 'tok' }]);
  });
