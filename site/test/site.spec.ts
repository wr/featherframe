import { expect, test, type Page } from '@playwright/test';

test('social card and search basics', async ({ page, request }) => {
  await page.goto('/');
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', /^https:\/\/featherframe\.app\/img\/og\.jpg(\?v=[0-9a-f]{8})?$/);
  await expect(page.locator('meta[property="og:title"]')).toHaveAttribute('content', 'Featherframe: a picture frame for bird lovers that shows who’s singing nearby');
  await expect(page.locator('meta[name="twitter:title"]')).toHaveAttribute('content', 'Featherframe: a picture frame for bird lovers that shows who’s singing nearby');
  await expect(page.locator('meta[property="og:site_name"]')).toHaveAttribute('content', 'Featherframe');
  // Google names the result from the WebSite entry, so it says Featherframe, not the workshop
  const ld = JSON.parse(await page.locator('script[type="application/ld+json"]').textContent() ?? '{}');
  expect(ld['@graph'].find((n: { '@type': string }) => n['@type'] === 'WebSite')).toMatchObject({ name: 'Featherframe', url: 'https://featherframe.app/' });
  // no price, availability or date in the structured data (W-1020): the product carries no offer
  const product = ld['@graph'].find((n: { '@type': string }) => n['@type'] === 'Product');
  expect(product).toMatchObject({ name: 'Featherframe', url: 'https://featherframe.app/' });
  expect(product).not.toHaveProperty('offers');
  await expect(page.locator('meta[name="twitter:description"]')).toHaveAttribute('content', 'A picture frame that shows the birds singing near your home, each in its hand-painted portrait from the 1800s. From $349, no subscription.');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://featherframe.app/');
  expect((await request.get('/robots.txt')).ok()).toBe(true);
  expect((await request.get('/sitemap.xml')).ok()).toBe(true);
});

test('the page loads without console errors', async ({ page }) => {
  const errors: string[] = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto('/');
  await expect(page).toHaveTitle('Featherframe: a picture frame for bird lovers that shows who’s singing nearby');
  await expect(page.locator('.head .word')).toHaveAttribute('aria-label', 'Featherframe by Wells Workshop');
  await expect(page.locator('.head .word svg.lockup .ww')).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('every section and its key copy is there', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('h1')).toHaveText('Meet the birds in your neighborhood.');
  await expect(page.locator('h1')).toHaveCount(1);
  // the birdsong first, straight under the cover, then e-paper; the running head's links in the page's order
  expect(await page.locator('main > section').evaluateAll((ss) => ss.slice(0, 4).map((x) => x.id || x.className))).toEqual(
    ['cover', 'how', 'epaper', 'art']);
  for (const id of ['epaper', 'art', 'how', 'collage', 'specs', 'faq']) await expect(page.locator(`section#${id}`)).toBeVisible();
  await expect(page.locator('section#sizes')).toHaveCount(0);
  await expect(page.locator('.head nav a')).toHaveText(['How it works', 'The art', 'Details', 'FAQ', 'Join the waitlist']);
  expect(await page.locator('.head nav a').evaluateAll((as) => as.map((a) => a.getAttribute('href')))).toEqual(
    ['#how', '#art', '#specs', '#faq', '#waitlist']);
  // e-paper, right after the birdsong: what the screen is made of, and why it flashes when it changes
  await expect(page.locator('#epaper .eyebrow')).toHaveText('E-paper');
  await expect(page.locator('#epaper h2')).toHaveText('Made of ink, like a print.');
  await expect(page.locator('#epaper h2 i')).toHaveText('like a print.');
  await expect(page.locator('#epaper .cols p')).toHaveText('Featherframe uses e-paper, the same kind of screen as an e-reader. The picture is made of pigment and gives off no light. By day it looks like a print. At night it goes dark with the room.');
  // each fact led by its mark: a plug for power, the refresh mark for the refresh
  await expect(page.locator('#epaper .why li svg.icon')).toHaveCount(2);
  await expect(page.locator('#epaper .why li')).toHaveText(['The picture stays with the power off. The screen uses power only to change it.', 'To change the picture, the screen flashes. B&W takes about a second. Color takes about fifteen seconds, and flickers as the inks settle.']);
  await expect(page.locator('#pair figcaption .nm')).toHaveText(['10.3-inch · B&W', '13.3-inch · Color']);
  await expect(page.locator('#pair .run')).toHaveText('Watch them refresh');
  // (the section says what the refresh is: no note under the cover's frame)
  await expect(page.locator('body')).not.toContainText('true speed');
  await expect(page.locator('#art h2')).toHaveText('More than 1,300 species, each painted by hand.');
  await expect(page.locator('#art h2 i')).toHaveText('each painted by hand.');
  await expect(page.locator('#how h2')).toHaveText('A portrait for every song.');
  await expect(page.locator('#collage h2')).toHaveText('Each night, a portrait of the day.');
  // "Each night," roman, "a portrait of the day." italic
  await expect(page.locator('#collage h2 i')).toHaveText('a portrait of the day.');
  await expect(page.locator('#collage .lede')).toHaveText(['During quiet hours, your frame lays out every species heard that day in the original illustrations, numbered and labeled like a page in an old natural history book.', 'With AI illustration¹ turned on, the day’s species are painted together in one scene that changes with the season and the weather. The four below were made this way.']);
  await expect(page.locator('#fn-ai')).toHaveText('¹ Off by default. Needs your own image-generation API key (OpenAI, Gemini or Replicate), billed by that provider, not by Wells Workshop. Every generated picture is marked ✦. Collages don’t need it.');
  await expect(page.locator('#how .closing .lede').last()).toHaveText('To see the birds in your own yard, add a BirdNET detector: free software from the Cornell Lab of Ornithology and Chemnitz University of Technology that identifies birds by their songs.');
  await expect(page.locator('#specs .folio')).toHaveText('Technical details');
  await expect(page.locator('#specs .spec dt')).toHaveText(['Display', 'Frame', 'Size', 'Power', 'Connectivity', 'Detections', 'Software']);
  // inches first, millimetres after
  await expect(page.locator('#specs .spec dd').nth(2)).toHaveText('10.3-inch: an 8.5 × 11 in frame, 1.1 in deep13.3-inch: an 11 × 14 in frame, 1.1 in deepThe mat’s opening is slightly smaller than the display.');
  await expect(page.locator('#specs .spec dd').nth(5)).toHaveText('A BirdWeather station near you, or your own backyard BirdNET device');
  await expect(page.locator('#specs .spec dd').nth(6)).toHaveText('Open source. See it on GitHub');
  await expect(page.locator('#specs .spec dd').nth(6).getByRole('link', { name: 'See it on GitHub' })).toHaveAttribute('href', 'https://github.com/wr/featherframe');
  await expect(page.locator('#specs .spec')).not.toContainText('Service');
  // no sale or date anywhere (W-1020); the one price is the hero's "From $349", for buyers who ask what it costs first,
  // in its one line of facts under the signup
  // The signup holds the form alone, and each size is named for its display
  await expect(page.locator('.cover .cta > *')).toHaveCount(1);
  await expect(page.locator('#specs .ho figcaption')).toHaveText(['10.3-inch · B&W', '13.3-inch · Color']);
  await expect(page.locator('s')).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText(/Black Friday|November|December|holiday|\$(299|379|479)/i);
  await expect(page.locator('.cover .price')).toHaveCount(0);
  await expect(page.locator('#specs .ho .diag span')).toHaveText(['10.3-inch display', '13.3-inch display']);
  await expect(page.locator('#specs .dim')).toHaveCount(0);
  // the close's line
  await expect(page.locator('.close h2')).toHaveText('Let the outside in.');
  await expect(page.locator('.close h2 i')).toHaveText('outside in.');
  await expect(page.locator('.maker p').first()).toContainText('Hi, I’m Wells Riley.');
  await expect(page.locator('.maker p').last()).toContainText('free for anyone to use');
  // the details' eyebrow is its heading, no display line under it
  await expect(page.locator('#specs h2')).toHaveText(['Technical details']);
  await expect(page.locator('#faq h2')).toHaveText('FAQ');
  await expect(page.locator('.wall .folio')).toHaveText('From the collection');
  await expect(page.locator('.close .words > p')).toHaveText('A framed e-paper display with no subscription.');
  await expect(page.locator('body')).not.toContainText('Reserve');
  await expect(page.locator('.cover .copy > p')).toHaveText(['A living piece of art that changes with the birds around your home.']);
  await expect(page.locator('.cover .facts')).toHaveCount(0);
  await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', 'A picture frame that shows the birds singing near your home, each in its hand-painted portrait from the 1800s. From $349, no subscription.');
  await expect(page.locator('meta[property="og:description"]')).toHaveAttribute('content', 'A picture frame that shows the birds singing near your home, each in its hand-painted portrait from the 1800s. From $349, no subscription.');
  // no exploded drawing anywhere: the reservation is its headline, the frame on its kickstand, its line and button
  await expect(page.locator('.exploded, img[src*="exploded"]')).toHaveCount(0);
  await expect(page.locator('.close > *')).toHaveCount(2);
  await expect(page.locator('.close .words > *')).toHaveCount(3);
  await expect(page.locator('.close .stand img')).toHaveAttribute('src', 'img/wall/table-10-cardinal.webp');
  await expect(page.locator('#how .logos .sc')).toHaveText('Compatible with');
  await expect(page.locator('#how')).not.toContainText('Detections by');
  await expect(page.locator('body')).not.toContainText('heard at 07:02');
  await expect(page.locator('.tcap')).toHaveCount(0);
  // a mark for each season
  await expect(page.locator('#collage .season figcaption svg.icon')).toHaveCount(4);
  await expect(page.locator('#specs .ho')).toHaveCount(2);
  await expect(page.locator('#collage .season figcaption')).toHaveText(
    ['Spring7 April 2026', 'Summer1 June 2026', 'Fall23 September 2026', 'Winter16 February 2026']);
  await expect(page.locator('#collage .season img').first()).toHaveAttribute('alt', 'A collage generated by AI from the species heard on 7 April 2026');
  await expect(page.locator('#faq dt')).toHaveText([
    'Does it make a good gift?', 'Do I need Wi-Fi?', 'How fast does the frame change?', 'Do I need my own BirdNET device?', 'Does it work outside North America?',
    'What if a species near me was never illustrated?', 'Do the collages need AI?', 'Is a subscription required?', 'Do I need an account?', 'Is my data private?']);
  await expect(page.locator('#faq dd').nth(2).locator('li')).toHaveText(['B&W (10.3-inch): about a second.', 'Color (13.3-inch): about fifteen seconds, and it flickers as the inks settle. It suits the collage, which changes once a day.']);
  await expect(page.locator('#faq a.fnref')).toHaveCount(2);
  // the webapp's name for the setting, not a buyer's word (docs/STYLE.md)
  await expect(page.locator('body')).not.toContainText('detection source');
  await expect(page.locator('#faq dd').nth(0)).toHaveText('Yes. Nothing needs setting up before you wrap it. The person you give it to connects it to their Wi-Fi and chooses a nearby listening station, all from their phone.');
  await expect(page.locator('#faq dd').nth(3)).toHaveText('No. The frame can use any public BirdWeather station, and there are stations across North America, Europe and beyond. If none is close, choose one near a place you love. To see the birds in your own yard, you can add a station of your own.');
  await expect(page.locator('#faq dd').nth(4)).toHaveText('Yes. Gould’s books cover the birds of Europe, Asia and Australia, and the frame picks the book that illustrated your species.');
  await expect(page.locator('#faq dd').nth(6)).toHaveText('No. Without AI, the day is laid out in the original illustrations, numbered and keyed like a page in an old natural history book. With AI illustration¹ turned on, the day’s species are painted together in one scene, marked ✦.');
  await expect(page.locator('#faq')).not.toContainText('OpenAI key');
  await expect(page.locator('#keep-posted')).toHaveCount(0);
  await expect(page.locator('.cat figure')).toHaveCount(12);
  // the wall: the Wild Turkey first (the art stop's bird), the Carolina Wren last (the one that tears off), four Gould pieces among Audubon's
  const A = 'Audubon’s The Birds of America';
  await expect(page.locator('.cat figure figcaption')).toHaveText([
    `Wild TurkeyMeleagris gallopavo${A}`,
    'European RobinErithacus rubeculaGould’s The Birds of Europe',
    `Great Horned OwlBubo virginianus${A}`,
    'Rainbow LorikeetTrichoglossus moluccanusGould’s The Birds of Australia',
    `Cedar WaxwingBombycilla cedrorum${A}`,
    'Common KingfisherAlcedo atthisGould’s The Birds of Europe',
    `Green-breasted MangoAnthracothorax prevostii${A}`,
    'Laughing KookaburraDacelo novaeguineaeGould’s The Birds of Australia',
    `Tufted TitmouseBaeolophus bicolor${A}`,
    'European GoldfinchCarduelis carduelisGould’s The Birds of Europe',
    `Northern Saw-whet OwlAegolius acadicus${A}`,
    `Carolina WrenThryothorus ludovicianus${A}`,
  ]);
  await expect(page.locator('.cat figure').first().locator('img')).toHaveAttribute('data-still', 'wild-turkey');
  await expect(page.locator('.cat figure').last().locator('img')).toHaveAttribute('data-still', 'carolina-wren');
  await expect(page.locator('#art-slot .still')).toHaveAttribute('src', 'img/wall/10-wild-turkey.webp');
  for (const gone of ['Parakeet', 'Wood Duck', 'Oriole']) await expect(page.locator('body')).not.toContainText(gone);
  expect(await page.locator('img[src*="parakeet"], img[src*="wood-duck"]').count()).toBe(0);
  await expect(page.locator('body')).not.toContainText('Flamingo');
  await expect(page.locator('.tone button')).toHaveText(['B&W', 'Color']);
  // no link to buy at the shop: the waitlist takes its place (W-1017); the policies are still the shop's
  await expect(page.locator('a[href*="shop.wells.ee/products"]')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Pre-order' })).toHaveCount(0);
  expect(await page.locator('.colophon .c a').evaluateAll((as) => as.map((a) => a.getAttribute('href')))).toEqual([
    'https://shop.wells.ee/shipping/', 'https://shop.wells.ee/returns/', 'https://shop.wells.ee/privacy/', 'https://shop.wells.ee/terms/']);
  // the books, the songs and the singing videos, credited in the colophon, each under its heading, a name over its
  // source (the Creative Commons pieces marked as excerpts)
  await expect(page.locator('.credits .sc')).toHaveText(['Illustrations', 'Recordings', 'Videos']);
  await expect(page.locator('.credits > div').nth(0).locator('p')).toHaveText('John James Audubon’s The Birds of America (1827–1838) and John Gould’s The Birds of Europe, Australia, Asia and Great Britain (1832–1883), now in the public domain.');
  await expect(page.locator('.credits > div').nth(1).locator('li')).toHaveText([
    'Northern CardinalJonathon Jongsma, xeno-canto XC175226, CC BY-SA 4.0, excerpt',
    'Eastern BluebirdJonathon Jongsma, xeno-canto XC79976, CC BY-SA 3.0, excerpt',
    'Tufted TitmouseG. McGrane, Wikimedia Commons, public domain',
    'Black-capped ChickadeeJonathon Jongsma, xeno-canto XC70185, CC BY-SA 3.0, excerpt']);
  await expect(page.locator('.credits > div').nth(2).locator('li')).toHaveText([
    'Northern CardinalCourtney Celley, U.S. Fish and Wildlife Service, public domain',
    'Eastern BluebirdPaul Danese, Wikimedia Commons, CC BY-SA 4.0, excerpt',
    'Tufted TitmouseVíctor Martínez, Wikimedia Commons, CC BY-SA 4.0, excerpt',
    'Black-capped ChickadeeCephas, Wikimedia Commons, CC BY-SA 3.0, excerpt']);
  for (const c of ['The Creative Commons excerpts are trimmed, cropped or filtered from the originals and shared under the same licenses.', 'Featherframe is not affiliated with or endorsed by the National Audubon Society, the Cornell Lab of Ornithology, BirdWeather, OpenAI or YouTube; their names and marks belong to them.', '© 2026 Wells Workshop LLC.'])
    await expect(page.locator('.colophon .legal')).toContainText(c);
  // the licences and sources, linked
  expect(await page.locator('.colophon .d a').evaluateAll((as) => as.map((a) => a.getAttribute('href')))).toEqual([
    'https://xeno-canto.org/175226', 'https://creativecommons.org/licenses/by-sa/4.0/',
    'https://xeno-canto.org/79976', 'https://creativecommons.org/licenses/by-sa/3.0/',
    'https://commons.wikimedia.org/wiki/File:Tufted_Titmouse.ogg',
    'https://xeno-canto.org/70185', 'https://creativecommons.org/licenses/by-sa/3.0/',
    'https://commons.wikimedia.org/wiki/File:20250518_eastern_bluebird_bafflin_wm.webm', 'https://creativecommons.org/licenses/by-sa/4.0/',
    'https://commons.wikimedia.org/wiki/File:Tufted_titmouse_(Baeolophus_bicolor).webm', 'https://creativecommons.org/licenses/by-sa/4.0/',
    'https://commons.wikimedia.org/wiki/File:Poecile_atricapillus_CT.ogv', 'https://creativecommons.org/licenses/by-sa/3.0/']);
  await expect(page.locator('.colophon .d')).not.toContainText('Blue Jay');
  await expect(page.locator('#how video')).toHaveAttribute('poster', 'video/cardinal.webp');
  await expect(page.locator('#how .t2 .credit')).toHaveText('Video by Courtney Celley, U.S. Fish and Wildlife Service');
  await expect(page.locator('.colophon .b').getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', 'https://cloud.featherframe.app/');
  await expect(page.locator('.colophon .b .sc')).toHaveText('A product of');
  await expect(page.locator('.colophon .c a')).toHaveText(['Shipping', 'Returns', 'Privacy', 'Terms']);
  // each waitlist form is a boxed field with its button joined to it
  for (const sel of ['.cover', '.close']) {
    const [input, submit] = [await page.locator(`${sel} .field input`).boundingBox(), await page.locator(`${sel} .field .btn`).boundingBox()];
    expect(Math.abs(input!.x + input!.width - submit!.x)).toBeLessThan(1);
    expect(Math.abs(input!.height - submit!.height)).toBeLessThan(1);
    await expect(page.locator(`${sel} .field input`)).toHaveCSS('border-top-style', 'solid');
    await expect(page.locator(`${sel} .field .btn`)).toHaveText('Join the waitlist');
    await expect(page.locator(`${sel} .field input`)).toHaveAttribute('placeholder', 'you@example.com');
    // the note under the field, upright where the status that replaces it is italic (W-1021)
    await expect(page.locator(`${sel} .wl-note`)).toHaveText(sel === '.cover' ? 'From $349 · No subscription · Hand-assembled in New England' : 'One email when Featherframe is available, and nothing else.');
    await expect(page.locator(`${sel} .wl-note`)).toBeVisible();
    await expect(page.locator(`${sel} .wl-note`)).toHaveCSS('font-style', 'normal');
    const [field, note] = [await page.locator(`${sel} .field`).boundingBox(), await page.locator(`${sel} .wl-note`).boundingBox()];
    expect(note!.y).toBeGreaterThanOrEqual(field!.y + field!.height);
  }
  await expect(page.locator('.wl .wl-note')).toHaveCount(2);
  await expect(page.locator('.wl label.sr')).toHaveText(['Email', 'Email']);
  const body = (await page.locator('body').innerText()).toLowerCase();
  for (const banned of ['plate', 'on the wall', 'on the glass']) expect(body).not.toContain(banned);
});

test('the 3D frame lands exactly on the poster', async ({ page }) => {
  await page.goto('/');
  // The stage holds the poster's whole canvas; the frame's own box is where
  // the frame is drawn in it (1200 × 1400, frame at 111,108 → 1086,1352).
  const [frame, stage] = await page.evaluate(() => ['.frame', '#stage'].map((s) => {
    const r = document.querySelector(s)!.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  }));
  expect(Math.abs(stage.x + stage.w * 111 / 1200 - frame.x)).toBeLessThan(2);
  expect(Math.abs(stage.y + stage.h * 108 / 1400 - frame.y)).toBeLessThan(2);
  expect(Math.abs(stage.w * 975 / 1200 - frame.w)).toBeLessThan(2);
});

for (const [w, h] of [[390, 844], [393, 852], [768, 1024], [1024, 768], [1920, 1080], [2560, 1440]]) {
  test(`no horizontal scroll at ${w}`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    await page.evaluate(() => document.fonts.ready);
    for (const y of [0, 0.5, 1]) {
      await page.evaluate((f) => scrollTo(0, f * document.documentElement.scrollHeight), y);
      const [sw, cw] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      expect(sw).toBeLessThanOrEqual(cw);
    }
  });
}

test('the seasons slide sideways as the page scrolls down, on a desktop', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('html')).toHaveClass(/\bseasons-live\b/);
  const box = await page.locator('.seasons').evaluate((e) => ({ y: e.getBoundingClientRect().top + scrollY, h: e.getBoundingClientRect().height }));
  expect(box.h).toBeGreaterThan(900 * 2.5);
  const x = async (f: number) => {
    await page.evaluate((y) => scrollTo(0, y), box.y + f * box.h);
    // the row follows on the next frame
    const want = await page.evaluate(() => {
      const b = document.querySelector('.seasons')!.getBoundingClientRect();
      const nav = document.querySelector('.head')!.getBoundingClientRect().height;
      // winter is reached before the stretch ends, and held centred for its last 6%
      return Math.max(0, Math.min(1, (nav - b.top) / ((b.height - (innerHeight - nav)) * 0.94)));
    });
    await expect.poll(() => page.locator('.row').evaluate((e) => Number(e.dataset.progress))).toBeCloseTo(want, 2);
    return page.locator('.season').nth(1).evaluate((e) => e.getBoundingClientRect().left);
  };
  const stageTop = async () => page.locator('.stage-row').evaluate((e) => e.getBoundingClientRect().top);
  const a = await x(0.1);
  const t1 = await stageTop();
  const b = await x(0.4);
  const t2 = await stageTop();
  const c = await x(0.7);
  expect(a - b).toBeGreaterThan(200);
  expect(b - c).toBeGreaterThan(200);
  expect(Math.abs(t1 - t2)).toBeLessThan(1); // pinned
  // four seasons, spring to winter, and no repeat of spring at the end
  await expect(page.locator('.season')).toHaveCount(4);
  await expect(page.locator('.season .sc')).toHaveText(['Spring', 'Summer', 'Fall', 'Winter']);
  await expect(page.locator('.season.coda')).toHaveCount(0);
  // winter settles centred before the pin lets go, and stays there to the end of the stretch
  const winter = () => page.locator('.season').last().evaluate((e) => { const r = e.getBoundingClientRect(); return r.left + r.width / 2; });
  await x(0.9);
  expect(Math.abs((await winter()) - 720)).toBeLessThan(40);
  await expect(page.locator('.season').last()).toHaveClass(/\bnow\b/);
  await x(1);
  expect(Math.abs((await winter()) - 720)).toBeLessThan(40);
});

test('the four seasons\' collages load', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const imgs = page.locator('#collage .season img');
  await expect(imgs).toHaveCount(4);
  for (const [i, season] of ['spring', 'summer', 'fall', 'winter'].entries()) {
    const img = imgs.nth(i);
    await expect(img).toHaveAttribute('src', `img/seasons/10-${season}.webp`);
    await img.evaluate((e: HTMLImageElement) => { e.loading = 'eager'; return e.decode(); });
    expect(await img.evaluate((e: HTMLImageElement) => e.naturalWidth)).toBe(863);
  }
});

test('on a phone the seasons stack', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.locator('html')).not.toHaveClass(/\bseasons-live\b/);
  const tops = await page.locator('.season').evaluateAll((es) => es.map((e) => e.getBoundingClientRect().top));
  expect(tops).toHaveLength(4);
  for (let i = 1; i < tops.length; i++) expect(tops[i]).toBeGreaterThan(tops[i - 1] + 300);
});

test('the frame repaints to the next species', async ({ page }) => {
  await page.goto('/?hold=300&rate=4');
  await expect(page.locator('canvas.ff3d')).toHaveCount(1, { timeout: 20_000 });
  await expect(page.locator('#stage')).toHaveAttribute('data-shown', '1', { timeout: 30_000 });
});

test('the poster stays until the 3D frame has actually drawn', async ({ page }) => {
  // A slow page: every rAF callback waits ~500 ms, and the page reports itself
  // hidden until the test says otherwise, so the frame loop runs without drawing.
  await page.addInitScript(() => {
    const w = window as unknown as { __draws: number; __drawsAtLive: number | null; __posterAtLive: string | null };
    w.__draws = 0;
    w.__drawsAtLive = null;
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) => raf(() => window.setTimeout(() => raf(cb), 500));
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => !(window as unknown as { __show?: boolean }).__show });
    // Count draws to the canvas itself (no framebuffer bound), not the
    // environment map or the e-paper screen's offscreen target.
    const proto = WebGL2RenderingContext.prototype;
    const bound = new WeakMap<WebGL2RenderingContext, unknown>();
    const bind = proto.bindFramebuffer;
    proto.bindFramebuffer = function (this: WebGL2RenderingContext, target: number, fb: WebGLFramebuffer | null) {
      bound.set(this, fb);
      return bind.call(this, target, fb);
    };
    for (const name of ['drawElements', 'drawArrays'] as const) {
      const orig = proto[name] as (...a: unknown[]) => void;
      (proto as unknown as Record<string, unknown>)[name] = function (this: WebGL2RenderingContext, ...args: unknown[]) {
        if (!bound.get(this)) w.__draws++;
        return orig.apply(this, args);
      };
    }
    addEventListener('DOMContentLoaded', () => {
      const stage = document.getElementById('stage')!;
      new MutationObserver(() => {
        if (stage.classList.contains('live') && w.__drawsAtLive === null) w.__drawsAtLive = w.__draws;
      }).observe(stage, { attributes: true, attributeFilter: ['class'] });
    });
  });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d')).toHaveCount(1, { timeout: 20_000 });
  // Canvas in place and rAFs running, but nothing drawn: the poster holds.
  await page.waitForTimeout(2500);
  expect(await page.evaluate(() => (window as unknown as { __draws: number }).__draws)).toBe(0);
  await expect(page.locator('#stage')).not.toHaveClass(/\blive\b/);
  expect(await page.locator('#stage .poster').evaluate((e) => getComputedStyle(e).opacity)).toBe('1');
  await page.evaluate(() => { (window as unknown as { __show: boolean }).__show = true; });
  await expect(page.locator('#stage')).toHaveClass(/\blive\b/, { timeout: 20_000 });
  expect(await page.evaluate(() => (window as unknown as { __drawsAtLive: number }).__drawsAtLive)).toBeGreaterThan(0);
});

test('without WebGL the poster and first species stay', async ({ page }) => {
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      return kind.startsWith('webgl') ? null : (orig as Function).call(this, kind, ...rest);
    } as typeof orig;
  });
  await page.goto('/?hold=300');
  await page.waitForTimeout(3000);
  await expect(page.locator('canvas')).toHaveCount(0);
  await expect(page.locator('#stage .poster')).toBeVisible();
  expect(await page.locator('#stage').getAttribute('data-shown')).toBeNull();
});

test('with reduced motion nothing cycles', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/?hold=300');
  await page.waitForTimeout(3000);
  await expect(page.locator('canvas.ff3d')).toHaveCount(0);
  // (the e-paper pair's flat glass waits for its Refresh)
  await expect(page.locator('#pair .timer')).toHaveText(['0.0\u00a0s', '0.0\u00a0s']);
  expect(await page.locator('#stage').getAttribute('data-shown')).toBeNull();
});

// The shop's waitlist API, stood in for (W-1017): each answer is CORS-open to the page, as the shop's is.
const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'content-type', 'access-control-allow-methods': 'POST' };
const shopRoute = (page: Page, path: string, answer: object, bodies: unknown[]) => page.route(`https://shop.wells.ee/api/${path}`, async (route) => {
  if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors });
  bodies.push(JSON.parse(route.request().postData() || '{}'));
  await route.fulfill({ status: 200, headers: cors, contentType: 'application/json', body: JSON.stringify(answer) });
});

test('the waitlist signs up, then asks which size', async ({ page }) => {
  const signups: Record<string, unknown>[] = [], answers: Record<string, unknown>[] = [];
  await shopRoute(page, 'waitlist', { ok: true, details: 'tok-1', state: 'interest', count: 3 }, signups);
  await shopRoute(page, 'waitlist/details', { ok: true }, answers);
  await page.goto('/');
  await expect(page.locator('.cover .wl-note')).toHaveText('From $349 · No subscription · Hand-assembled in New England');
  await page.fill('#wl-hero-email', 'ada@example.com');
  await page.click('.cover .wl button[type=submit]');
  await expect.poll(() => signups.length).toBe(1);
  // a typed address is a direct visit, and sends no campaign
  expect(signups[0]).toMatchObject({ slug: 'featherframe', source: 'featherframe', email: 'ada@example.com', src: 'direct', website: '', turnstile: '' });
  expect(signups[0]).not.toHaveProperty('campaign');
  await expect(page.locator('.cover .wl-status')).toHaveText('You will be emailed when Featherframe is available.');
  await expect(page.locator('.cover .wl .field')).toBeHidden();
  // the cover's line of facts stays, under the status line that takes the field's place
  await expect(page.locator('.cover .wl-note')).toBeVisible();
  const [st, facts] = await Promise.all([page.locator('.cover .wl-status').boundingBox(), page.locator('.cover .wl-note').boundingBox()]);
  expect(facts!.y).toBeGreaterThan(st!.y + st!.height);
  const dialog = page.locator('dialog.wl-dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('h2')).toHaveText('Which size would you want?');
  // one question, one group (the heading is its label), and no gift question
  await expect(dialog.locator('fieldset')).toHaveCount(1);
  await expect(dialog.locator('input[name="build"]')).toHaveCount(3);
  await expect(dialog.locator('input[name="gift"], input[name="size"]')).toHaveCount(0);
  await expect(dialog.locator('fieldset').first().locator('label')).toHaveText(['10.3-inch', '13.3-inch', 'Not sure yet']);
  expect(await dialog.locator('input[name="build"]').evaluateAll((is) => is.map((i) => (i as HTMLInputElement).value))).toEqual(['gray-10', 'color-13', 'unsure']);
  await dialog.getByLabel('13.3-inch').check();
  await dialog.getByRole('button', { name: 'Send' }).click();
  await expect.poll(() => answers.length).toBe(1);
  expect(answers[0]).toEqual({ details: 'tok-1', build: 'color-13' });
  await expect(dialog.locator('h2')).toHaveText('Thanks.');
  await expect(dialog.locator('fieldset').first()).toBeHidden();
  await expect(dialog.getByRole('button', { name: 'Close' })).toBeFocused();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.locator('.cover .wl-status')).toBeFocused();
  await expect(page).toHaveURL(/127\.0\.0\.1:4321\/$/);
});

test('a signup says where its visit came from, kept through the tab', async ({ page }) => {
  const signups: Record<string, unknown>[] = [];
  await shopRoute(page, 'waitlist', { ok: true, details: 'tok-1', state: 'open' }, signups);
  // a link from ChatGPT carries its tag; a later load from this site keeps the visit's source
  await page.goto('/?utm_source=chatgpt.com&utm_campaign=Answers');
  await page.goto('/', { referer: 'http://127.0.0.1:4321/?utm_source=chatgpt.com' });
  await page.fill('#wl-hero-email', 'ada@example.com');
  await page.click('.cover .wl button[type=submit]');
  await expect.poll(() => signups.length).toBe(1);
  expect(signups[0]).toMatchObject({ src: 'chatgpt-com', campaign: 'answers' });
  // a link from another site starts a new visit
  await page.goto('/', { referer: 'https://www.google.com/' });
  await page.fill('#wl-hero-email', 'ada@example.com');
  await page.click('.cover .wl button[type=submit]');
  await expect.poll(() => signups.length).toBe(2);
  expect(signups[1]).toMatchObject({ src: 'google' });
  expect(signups[1]).not.toHaveProperty('campaign');
});

test('the waitlist\'s Skip closes the questions unanswered', async ({ page }) => {
  const answers: unknown[] = [];
  await shopRoute(page, 'waitlist', { ok: true, details: 'tok-1', state: 'interest', count: 1 }, []);
  await shopRoute(page, 'waitlist/details', { ok: true }, answers);
  await page.goto('/');
  await expect(page.locator('.close .wl-note')).toHaveText('One email when Featherframe is available, and nothing else.');
  await page.fill('#wl-close-email', 'ada@example.com');
  await page.click('.close .wl button[type=submit]');
  await expect(page.locator('dialog.wl-dialog')).toBeVisible();
  await expect(page.locator('.close .wl .field')).toBeHidden();
  await expect(page.locator('.close .wl-note')).toBeHidden();
  await page.getByRole('button', { name: 'Skip' }).click();
  await expect(page.locator('dialog.wl-dialog')).toBeHidden();
  await expect(page.locator('.close .wl-status')).toBeFocused();
  expect(answers).toEqual([]);
});

test('an answer that is not for interest asks nothing', async ({ page }) => {
  await shopRoute(page, 'waitlist', { ok: true, details: 'tok-1', state: 'open' }, []);
  await page.goto('/');
  await page.fill('#wl-hero-email', 'ada@example.com');
  await page.click('.cover .wl button[type=submit]');
  await expect(page.locator('.cover .wl-status')).toHaveText('You will be emailed when Featherframe is available.');
  await page.waitForTimeout(300);
  await expect(page.locator('dialog.wl-dialog')).toBeHidden();
});

test('the waitlist says what went wrong, and keeps the field', async ({ page }) => {
  await page.route('https://shop.wells.ee/api/waitlist', (route) => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers: cors })
    : route.fulfill({ status: 400, headers: cors, contentType: 'application/json', body: '{"error":"That email address does not look right."}' }));
  await page.goto('/');
  await page.fill('#wl-hero-email', 'ada@example.com');
  await page.click('.cover .wl button[type=submit]');
  await expect(page.locator('.cover .wl-status')).toHaveText('That email address does not look right.');
  await expect(page.locator('.cover .wl .field')).toBeVisible();
  await expect(page.locator('.cover .wl-note')).toBeVisible();
  await page.unroute('https://shop.wells.ee/api/waitlist');
  await page.route('https://shop.wells.ee/api/waitlist', (route) => route.abort());
  await page.click('.cover .wl button[type=submit]');
  await expect(page.locator('.cover .wl-status')).toHaveText('That didn’t go through. Try again.');
});

test('off featherframe.app the waitlist loads no Turnstile', async ({ page }) => {
  const asked: string[] = [];
  page.on('request', (r) => { if (r.url().startsWith('https://challenges.cloudflare.com/')) asked.push(r.url()); });
  await page.goto('/');
  await page.focus('#wl-hero-email');
  await page.waitForTimeout(500);
  expect(asked).toEqual([]);
});

test('?size=10 shows its poster once species.json arrives late', async ({ page }) => {
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      return kind.startsWith('webgl') ? null : (orig as Function).call(this, kind, ...rest);
    } as typeof orig;
  });
  await page.route('**/species.json', async (route) => {
    await new Promise((r) => setTimeout(r, 1000));
    await route.continue();
  });
  await page.goto('/?size=10');
  // the tone's poster from the first paint, and still once the data has come
  await expect(page.locator('#stage .poster')).toHaveAttribute('src', 'img/poster-10.webp');
  await page.waitForTimeout(1500);
  await expect(page.locator('#stage .poster')).toHaveAttribute('src', 'img/poster-10.webp');
});

test('a frame whose model never arrives leaves the poster showing', async ({ page }) => {
  await page.route('**/models/featherframe*.glb', (route) => route.abort());
  await page.goto('/?hold=300');
  await page.waitForTimeout(3000);
  await expect(page.locator('canvas.ff3d')).toHaveCount(0);
  // the e-paper pair is drawn flat instead, once it comes near (it is below How it works)
  await page.locator('#pair').scrollIntoViewIfNeeded();
  await expect(page.locator('#pair')).toHaveClass(/\blive\b/, { timeout: 10_000 });
  await expect(page.locator('#stage')).not.toHaveClass(/\blive\b/);
  expect(await page.locator('#stage .poster').evaluate((e) => getComputedStyle(e).opacity)).toBe('1');
  expect(await page.locator('#stage').getAttribute('data-shown')).toBeNull();
});

test('the detections run on the page\'s own clock, silent, and Unmute plays the song with sound', async ({ page }) => {
  await page.goto('/');
  const song = page.locator('#song');
  const unmute = page.locator('.unmute');
  const sg = page.locator('.spectro .sg');
  await expect(unmute).toHaveText('Unmute');
  await expect(unmute).toHaveAttribute('aria-label', 'Play the song with sound');
  await expect(sg).toHaveAttribute('aria-label', 'Play the song with sound');
  await expect(song).toHaveAttribute('preload', 'none');
  await page.locator('.spectro').scrollIntoViewIfNeeded();
  // the playhead crosses the spectrogram by the clock; nothing is played for it
  await expect(page.locator('.playhead')).toBeVisible({ timeout: 15_000 });
  const left = () => page.locator('.playhead').evaluate((e) => parseFloat((e as HTMLElement).style.left));
  const a = await left();
  await page.waitForTimeout(1200);
  expect(await left()).toBeGreaterThan(a);
  expect(await song.evaluate((a: HTMLAudioElement) => a.paused)).toBe(true);
  await unmute.click();
  await expect(unmute).toBeHidden();
  await expect(sg).toHaveAttribute('aria-pressed', 'true');
  await expect(sg).toHaveAttribute('aria-label', 'Mute the song');
  // there is no separate Mute control: the video is the switch
  await expect(page.locator('.mute')).toHaveCount(0);
  // from the start, with sound
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => !a.paused && !a.muted), { timeout: 15_000 }).toBe(true);
  expect(await song.evaluate((a: HTMLAudioElement) => a.currentTime < 1.5)).toBe(true);
  // a click on the video mutes it
  await page.locator('#how video').click({ position: { x: 40, y: 80 } });
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => a.paused)).toBe(true);
  await expect(sg).toHaveAttribute('aria-pressed', 'false');
  await expect(unmute).toBeVisible();
  // and a click on it again plays it with sound, as Unmute does
  await page.locator('#how video').click({ position: { x: 40, y: 80 } });
  await expect(sg).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => !a.paused && !a.muted), { timeout: 15_000 }).toBe(true);
});

test('the detection cycle runs even when the browser refuses to play any audio', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.addInitScript(() => {
    (window as unknown as { __plays: number }).__plays = 0;
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) {
      if (this instanceof HTMLAudioElement) { (window as unknown as { __plays: number }).__plays++; return Promise.reject(new DOMException('refused', 'NotAllowedError')); }
      return play.call(this);
    };
  });
  await page.goto('/?rate=4');
  await page.locator('#how .ph').scrollIntoViewIfNeeded();
  const name = page.locator('#how .toast .nm');
  await expect(name).toHaveText('Northern Cardinal');
  await expect(name).toHaveText('Eastern Bluebird', { timeout: 20_000 });
  await expect(name).toHaveText('Tufted Titmouse', { timeout: 20_000 });
  await expect(name).toHaveText('Black-capped Chickadee', { timeout: 20_000 });
  await expect(page.locator('.spectro img')).toHaveAttribute('src', 'img/spectrogram-black-capped-chickadee.webp');
  // and it never asked to play the song to get there
  expect(await page.evaluate(() => (window as unknown as { __plays: number }).__plays)).toBe(0);
});

test('with reduced motion the song waits for its button', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.locator('.spectro').scrollIntoViewIfNeeded();
  await page.waitForTimeout(1500);
  const song = page.locator('#song');
  expect(await song.evaluate((a: HTMLAudioElement) => a.paused)).toBe(true);
  const button = page.locator('.unmute');
  await expect(button).toHaveText('Play the song');
  await button.click();
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => !a.paused && !a.muted)).toBe(true);
});

test('each new detection is announced and the frame on the table repaints to it', async ({ page }) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  // the colour frame (its refresh is the slow one), the detections' clock and the refreshes sped up four times
  // (at six, a test machine under load can take longer to repaint than the clock waits, and a bird is skipped)
  await page.goto('/?hold=600000&rate=4&size=13');
  // how long the frame on the table takes to repaint, at the colour panel's own pace (15.5 s, so ~3.9 s here)
  await page.evaluate(() => {
    const w = window as unknown as { __refresh: number[] };
    w.__refresh = [];
    let from = 0;
    const t = document.getElementById('table-slot')!;
    new MutationObserver(() => {
      if (t.dataset.refreshing && !from) from = performance.now();
      if (!t.dataset.refreshing && from && t.dataset.shown) { w.__refresh.push(performance.now() - from); from = 0; }
    }).observe(t, { attributes: true, attributeFilter: ['data-refreshing', 'data-shown'] });
  });
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  // the frame on the table, beside the video (the table is the journey's second stop)
  await page.evaluate(() => scrollTo(0, Math.round((window as any).__ff().stops[1][0] + 20)));
  const table = page.locator('#table-slot');
  const toast = page.locator('.toast');
  const video = page.locator('#how video');
  const credit = page.locator('#how .t2 figcaption');
  const still = page.locator('#table-slot .still');
  const src = () => video.evaluate((v: HTMLVideoElement) => v.currentSrc || v.querySelector('source')!.src);
  await expect(toast).toHaveClass(/\bon\b/, { timeout: 20_000 });
  await expect(toast.locator('.nm')).toHaveText('Northern Cardinal');
  await expect(credit).toHaveText('Video by Courtney Celley, U.S. Fish and Wildlife Service');
  expect(await src()).toMatch(/video\/cardinal\.(webm|mp4)$/);
  await expect(table).toHaveAttribute('data-shown', 'cardinal', { timeout: 30_000 });
  await expect(toast.locator('.nm')).toHaveText('Eastern Bluebird', { timeout: 30_000 });
  // the card stays up through the detections; the video follows the species
  await expect(toast).toHaveClass(/\bon\b/);
  await expect.poll(src).toMatch(/video\/eastern-bluebird\.(webm|mp4)$/);
  await expect(video).toHaveAttribute('poster', 'video/eastern-bluebird.webp');
  await expect(credit).toHaveText('Video by Paul Danese, Wikimedia Commons, CC BY-SA 4.0 (excerpt)');
  await expect(table).toHaveAttribute('data-shown', 'eastern-bluebird', { timeout: 30_000 });
  // the table's still says what it shows
  await expect(still).toHaveAttribute('alt', 'The frame showing the Eastern Bluebird from The Birds of America');
  await expect(page.locator('.spectro img')).toHaveAttribute('src', 'img/spectrogram-eastern-bluebird.webp');
  await expect(page.locator('.spectro img')).toHaveAttribute('alt', 'A spectrogram of an Eastern Bluebird’s song');
  await page.waitForTimeout(5000);
  await expect(toast).toHaveClass(/\bon\b/);
  expect(await toast.evaluate((e) => getComputedStyle(e).opacity)).toBe('1');
  await expect(toast.locator('.nm')).toHaveText('Tufted Titmouse', { timeout: 30_000 });
  await expect(toast).toHaveClass(/\bon\b/);
  await expect.poll(src).toMatch(/video\/tufted-titmouse\.(webm|mp4)$/);
  await expect(credit).toHaveText('Video by Víctor Martínez, Wikimedia Commons, CC BY-SA 4.0 (excerpt)');
  await expect(table).toHaveAttribute('data-shown', 'tufted-titmouse', { timeout: 30_000 });
  await expect(toast.locator('.nm')).toHaveText('Black-capped Chickadee', { timeout: 30_000 });
  await expect.poll(src).toMatch(/video\/black-capped-chickadee\.(webm|mp4)$/);
  await expect(credit).toHaveText('Video by Cephas, Wikimedia Commons, CC BY-SA 3.0 (excerpt)');
  await expect(table).toHaveAttribute('data-shown', 'black-capped-chickadee', { timeout: 30_000 });
  // each detection's repaint took the panel's time, and the next waited for it
  const took = await page.evaluate(() => (window as unknown as { __refresh: number[] }).__refresh);
  expect(took.length).toBeGreaterThanOrEqual(3);
  for (const ms of took) expect(ms).toBeGreaterThan(15500 / 4 * 0.9);
});

test('the running head stays in view, and the wall\'s folio scrolls with the wall', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const top = (sel: string) => page.locator(sel).evaluate((e) => e.getBoundingClientRect().top);
  await page.evaluate(() => scrollTo(0, 3000));
  expect(await top('.head')).toBe(0);
  const wall = await page.locator('.wall').evaluate((e) => ({ y: e.getBoundingClientRect().top + scrollY, h: e.getBoundingClientRect().height }));
  const nav = await page.locator('.head').evaluate((e) => e.getBoundingClientRect().height);
  // no second bar: the folio goes with the wall
  await page.evaluate((y) => scrollTo(0, y), wall.y + wall.h * 0.6);
  expect(await top('.wall .folio')).toBeLessThan(nav);
  expect(await top('.head')).toBe(0);
});

test('the reservation comes before the questions', async ({ page }) => {
  await page.goto('/');
  const order = await page.evaluate(() => [...document.querySelectorAll('main > section')].map((s) => s.id || s.className));
  expect(order.indexOf('close')).toBe(order.indexOf('faq') - 1);
  expect(order[order.length - 1]).toBe('faq');
});

test('on a phone there is no 3D frame: the cover keeps its poster, and no model is fetched', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  const models: string[] = [];
  // (the e-paper pair's flat glass fetches its two pictures when it nears the window, but never a model)
  page.on('request', (r) => { if (/\.glb$|choreo-/.test(r.url())) models.push(r.url()); });
  await page.goto('/?hold=300');
  await page.waitForLoadState('load');
  await page.waitForTimeout(3000);
  await expect(page.locator('canvas.ff3d')).toHaveCount(0);
  await expect(page.locator('#stage .poster')).toBeVisible();
  expect(await page.locator('#stage .poster').evaluate((e: HTMLImageElement) => e.complete && e.naturalWidth > 0)).toBe(true);
  await expect(page.locator('html')).not.toHaveClass(/\bchoreo\b/);
  expect(models).toEqual([]);
});

test('on a phone the frame comes first, on the first screen, then the sentence and the signup under it', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  await page.evaluate(() => document.fonts.ready);
  const [copy, cta, frame] = await Promise.all(['.cover .copy > p:first-child', '.cover .cta .btn', '.cover .frame'].map((s) => page.locator(s).boundingBox()));
  expect(frame!.y).toBeLessThan(852 * 0.6);
  expect(copy!.y).toBeGreaterThan(frame!.y);
  expect(cta!.y).toBeGreaterThan(copy!.y);
  // the art's headline at the display size
  const [h2, mega] = await Promise.all(['#art h2', '#how h2'].map((s) => page.locator(s).evaluate((e) => parseFloat(getComputedStyle(e).fontSize))));
  expect(Math.abs(h2 - mega)).toBeLessThan(1);
});

test('on a phone the controls are a thumb\'s size', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  // (Sign in on a line of its own, under the GitHub sentence)
  const [gh, signin] = [await page.locator('.colophon .b a[href*="github"]').boundingBox(), await page.locator('.colophon .signin').boundingBox()];
  expect(signin!.y).toBeGreaterThan(gh!.y + gh!.height - 12);
  expect(Math.abs(signin!.x - (await page.locator('.colophon .b').boundingBox())!.x)).toBeLessThan(1);
  for (const sel of ['.head .word', '.head .btn', '.tone button', '.unmute', '.field button', '.colophon .b .ul', '.colophon .c .ul', '.colophon .signin', '.logos a']) {
    for (const el of await page.locator(sel).all()) {
      const b = (await el.boundingBox())!;
      expect(b.height, sel).toBeGreaterThanOrEqual(44);
      expect(b.width, sel).toBeGreaterThanOrEqual(24);
    }
  }
  // the head is slimmer, and the wall's folio is not stuck under it
  expect(await page.locator('.head').evaluate((e) => e.getBoundingClientRect().height)).toBeLessThanOrEqual(57);
  expect(await page.locator('.wall .folio').evaluate((e) => getComputedStyle(e).position)).toBe('static');
});

test('on a phone the wall is one row walked sideways, and B&W keeps its size', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  const cat = page.locator('.wall .cat');
  await cat.scrollIntoViewIfNeeded();
  const [sw, cw, snap] = await cat.evaluate((e) => [e.scrollWidth, e.clientWidth, getComputedStyle(e).scrollSnapType]);
  expect(sw).toBeGreaterThan(cw * 5);
  expect(snap).toContain('x');
  const tops = await page.locator('.wall .cat figure').evaluateAll((fs) => fs.map((f) => Math.round(f.getBoundingClientRect().top)));
  expect(new Set(tops).size).toBe(1);
  // the book is named only where it changes (Audubon and Gould alternate: all but the last)
  await expect(page.locator('.wall .cat .by:visible')).toHaveCount(11);
  const w = (await page.locator('.wall .cat .im').first().boundingBox())!.width;
  await page.locator('.tone').getByRole('button', { name: 'Color' }).click();
  await page.waitForTimeout(900);
  expect(Math.abs((await page.locator('.wall .cat .im').first().boundingBox())!.width - w)).toBeLessThan(1);
});

test('in the lightbox a swipe steps through the wall, and the running head hides', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  const names = await page.locator('.wall .cat .nm').allTextContents();
  const first = page.locator('.wall .cat .im').first();
  await first.scrollIntoViewIfNeeded();
  await first.click();
  const box = page.locator('.lightbox');
  await expect(box).toHaveAttribute('aria-label', names[0]);
  await page.waitForTimeout(600);
  expect(await page.locator('.head').evaluate((e) => getComputedStyle(e).visibility)).toBe('hidden');
  const swipe = async (from: number, to: number) => {
    await page.mouse.move(from, 400);
    await page.mouse.down();
    await page.mouse.move((from + to) / 2, 404, { steps: 4 });
    await page.mouse.move(to, 406, { steps: 4 });
    await page.mouse.up();
  };
  await swipe(320, 80);
  await expect(box).toHaveAttribute('aria-label', names[1]);
  await swipe(80, 320);
  await expect(box).toHaveAttribute('aria-label', names[0]);
  await swipe(80, 320);
  await expect(box).toHaveAttribute('aria-label', names[11]);
  // still open: a swipe is not a click outside
  await expect(box).toHaveCount(1);
});

test('the wall starts in B&W, switches to Color from the running head, and remembers', async ({ page }) => {
  await page.goto('/');
  const stills = page.locator('.wall img[data-still]');
  await expect(stills).toHaveCount(12);
  const srcs = () => stills.evaluateAll((imgs) => imgs.map((i) => i.getAttribute('src')));
  const head = page.locator('.tone');
  await expect(head.getByRole('button', { name: 'B&W' })).toHaveAttribute('aria-pressed', 'true');
  for (const src of await srcs()) expect(src).toMatch(/^img\/wall\/10-/);
  await head.getByRole('button', { name: 'Color' }).click();
  await expect(head.getByRole('button', { name: 'Color' })).toHaveAttribute('aria-pressed', 'true');
  await expect(head.getByRole('button', { name: 'B&W' })).toHaveAttribute('aria-pressed', 'false');
  for (const src of await srcs()) expect(src).toMatch(/^img\/wall\/13-/);
  await page.reload();
  await expect(head.getByRole('button', { name: 'Color' })).toHaveAttribute('aria-pressed', 'true');
  for (const src of await srcs()) expect(src).toMatch(/^img\/wall\/13-/);
  await head.getByRole('button', { name: 'B&W' }).click();
  for (const src of await srcs()) expect(src).toMatch(/^img\/wall\/10-/);
  // one switch on the page
  await expect(page.locator('.tone')).toHaveCount(1);
});
test("B&W hangs the wall's frames smaller, at the 10-inch's true size", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const first = page.locator('.wall .cat figure:first-child .im');
  const caption = page.locator('.wall .cat figure:first-child figcaption');
  const gap = async () => (await caption.boundingBox())!.y - ((await first.boundingBox())!.y + (await first.boundingBox())!.height);
  const grey = (await first.boundingBox())!;
  const greyGap = await gap();
  await page.locator('.tone').getByRole('button', { name: 'Color' }).click();
  await expect.poll(async () => grey.height / (await first.boundingBox())!.height).toBeCloseTo(295 / 371, 2);
  // hung from the same line: the frames still meet their captions as before
  expect(Math.abs((await gap()) - greyGap)).toBeLessThan(1);
  await page.locator('.tone').getByRole('button', { name: 'B&W' }).click();
  await expect.poll(async () => (await first.boundingBox())!.height).toBeCloseTo(grey.height, 0);
});

test('the art spread holds the frame while its text scrolls past', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const slot = page.locator('#art-slot');
  const text = page.locator('#art .text h2');
  await slot.scrollIntoViewIfNeeded();
  await page.evaluate(() => scrollBy(0, 100));
  const a = [(await slot.boundingBox())!.y, (await text.boundingBox())!.y];
  await page.evaluate(() => scrollBy(0, 150));
  const b = [(await slot.boundingBox())!.y, (await text.boundingBox())!.y];
  expect(Math.abs(b[0] - a[0])).toBeLessThan(1);
  expect(a[1] - b[1]).toBeGreaterThan(140);
});

test('the frame lands in the wall\'s first place and hands over to its print', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const first = page.locator('.wall .cat figure:first-child img');
  // Above the wall the first place is empty: the frame is on its way.
  await expect(first).toHaveCSS('visibility', 'hidden');
  await page.evaluate(() => scrollTo(0, document.querySelector('.wall .cat')!.getBoundingClientRect().top + scrollY - 100));
  await expect(page.locator('.wall')).toHaveClass(/\blanded\b/);
  // (no frame drawn: the pair's second frame, if it has joined, is empty too)
  await expect(page.locator('canvas.ff3d:not(.empty)')).toHaveCount(0);
  await expect(first).toHaveCSS('visibility', 'visible');
  // Back up, the frame takes over again.
  await page.evaluate(() => scrollTo(0, 0));
  await expect(page.locator('.wall')).not.toHaveClass(/\blanded\b/);
  await expect(page.locator('canvas.ff3d:not(.empty)')).toHaveCount(1);
});

test('the cover\'s frame lands on the table beside the video, and past the wall the last print stays', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const [t0] = await page.evaluate(() => (window as any).__ff().stops[1]);
  await page.evaluate((y) => scrollTo(0, y), Math.round(t0 + 20));
  expect(await page.evaluate(() => (window as any).__ff().st.land)).toBe(1);
  await expect(page.locator('canvas.ff3d:not(.empty)')).toHaveCount(1);
  await expect(page.locator('#table-slot .still')).toHaveCSS('visibility', 'hidden');
  await expect(page.locator('#table-slot')).toHaveAttribute('data-shown', 'cardinal', { timeout: 20_000 });
  // nothing tears off the wall: past it, its last print stays and no frame is drawn
  const last = page.locator('.wall .cat figure:last-child img');
  await page.evaluate(() => scrollTo(0, document.getElementById('collage')!.getBoundingClientRect().top + scrollY));
  await expect(last).toHaveCSS('visibility', 'visible');
  await expect(page.locator('canvas.ff3d:not(.empty)')).toHaveCount(0);
});

for (const size of ['10', '13']) {
  test(`in a 14-inch laptop's window the ${size}-inch frame stays within the window from the cover to the table, and lands beside the video`, async ({ page }) => {
    await page.setViewportSize({ width: 1512, height: 860 });
    await page.goto(`/?hold=600000&size=${size}`);
    await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
    const [t0] = await page.evaluate(() => (window as any).__ff().stops[1]);
    for (let k = 0; k <= 10; k++) {
      await page.evaluate((y) => scrollTo(0, y), Math.round((k / 10) * t0));
      const r = await page.evaluate(() => (window as any).__ff().st.rect);
      expect(r.y + r.h, `${k / 10} of the way`).toBeLessThanOrEqual(860);
    }
    const video = await page.locator('#how video').boundingBox();
    expect(video!.y + video!.height).toBeLessThanOrEqual(860);
  });
}

test("Color's cover frame cycles with a dissolve: the colour panel's refresh is never drawn on the cover", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=300&rate=4&size=13');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const run = () => page.evaluate(() => (window as any).__ff().progress['13'] as { ms: number; total: number } | null);
  // on the cover every change is a dissolve, a second or so, never the panel's quarter-minute refresh
  const watch = async (ms: number) => {
    const until = Date.now() + ms;
    let changes = 0;
    while (Date.now() < until) {
      const r = await run();
      if (r) { changes++; expect(r.total).toBeLessThanOrEqual(2000); }
      await page.waitForTimeout(100);
    }
    return changes;
  };
  expect(await watch(4000)).toBeGreaterThan(0);
  await expect(page.locator('#stage')).toHaveAttribute('data-shown', /\d/, { timeout: 10_000 });
  // a jump straight back from the table mid-refresh: the refresh hurries to its end, and the cover dissolves on
  const [t0] = await page.evaluate(() => (window as any).__ff().stops[1]);
  await page.evaluate((y) => scrollTo(0, y), Math.round(t0 + 20));
  await expect.poll(async () => (await run())?.total ?? 0, { timeout: 20_000 }).toBeGreaterThan(10_000);
  await page.evaluate(() => scrollTo(0, 0));
  await expect.poll(async () => (await run())?.total ?? 0, { timeout: 2000 }).toBeLessThanOrEqual(2000);
  const before = await page.locator('#stage').getAttribute('data-shown');
  expect(await watch(3000)).toBeGreaterThan(0);
  await expect(page.locator('#stage')).not.toHaveAttribute('data-shown', before ?? '', { timeout: 5000 });
});

for (const [name, setup] of [
  ['on a phone', async (page: import('@playwright/test').Page) => { await page.setViewportSize({ width: 390, height: 844 }); }],
  ['with reduced motion', async (page: import('@playwright/test').Page) => { await page.emulateMedia({ reducedMotion: 'reduce' }); }],
] as const) {
  test(`${name} there is no journey: the stills show`, async ({ page }) => {
    await setup(page);
    await page.goto('/?hold=600000');
    await page.waitForTimeout(3000);
    await expect(page.locator('canvas.ff3d')).toHaveCount(0);
    await expect(page.locator('html')).not.toHaveClass(/\bchoreo\b/);
    for (const sel of ['#art-slot .still', '#table-slot .still', '.wall .cat figure:first-child img', '.wall .cat figure:last-child img']) {
      await page.locator(sel).scrollIntoViewIfNeeded();
      await expect(page.locator(sel)).toBeVisible();
      await expect.poll(() => page.locator(sel).evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth > 0)).toBe(true);
    }
    const [sw, cw] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    expect(sw).toBeLessThanOrEqual(cw);
  });
}

test('the spectrogram is the song\'s switch: a click turns the sound on, and off again', async ({ page }) => {
  await page.goto('/');
  const song = page.locator('#song');
  const sg = page.locator('.spectro .sg');
  await expect(sg).toHaveAttribute('role', 'button');
  await expect(sg).toHaveAttribute('aria-pressed', 'false');
  await sg.scrollIntoViewIfNeeded();
  await sg.click({ position: { x: 20, y: 20 } });
  await expect(sg).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => !a.paused && !a.muted), { timeout: 15_000 }).toBe(true);
  await expect(page.locator('.unmute')).toBeHidden();
  await sg.click({ position: { x: 20, y: 20 } });
  await expect(sg).toHaveAttribute('aria-pressed', 'false');
  await expect.poll(() => song.evaluate((a: HTMLAudioElement) => a.paused)).toBe(true);
  await expect(page.locator('.unmute')).toBeVisible();
  // and from the keyboard
  await sg.focus();
  await page.keyboard.press('Enter');
  await expect(sg).toHaveAttribute('aria-pressed', 'true');
  await page.keyboard.press(' ');
  await expect(sg).toHaveAttribute('aria-pressed', 'false');
});

test('a new detection is a notification pinned to the video', async ({ page }) => {
  await page.goto('/');
  const toast = page.locator('#how .toast');
  await expect(toast).toHaveCount(1);
  // on the photograph, at its top-left corner
  await expect(page.locator('.t2 .ph .toast')).toHaveCount(1);
  await expect(toast.locator('.k')).toHaveText('New detection');
  await expect(toast.locator('.nm')).toHaveText('Northern Cardinal');
  await expect(toast.locator('.when')).toHaveText('Just now');
  await expect(toast.locator('.ic svg')).toHaveCount(1);
  const fonts = await toast.evaluate((t) => [t, ...t.querySelectorAll('*')].map((e) => getComputedStyle(e).fontFamily + '|' + getComputedStyle(e).fontVariantCaps + '|' + getComputedStyle(e).textTransform));
  for (const f of fonts) {
    expect(f).not.toMatch(/Pinyon|IM Fell/);
    expect(f).not.toMatch(/small-caps|uppercase/);
  }
  const [name, kicker] = await Promise.all(['.nm', '.k'].map((s) => toast.locator(s).evaluate((e) => {
    const c = getComputedStyle(e);
    return [c.fontFamily.split(',')[0].replace(/['"]/g, ''), c.fontSize, c.fontWeight];
  })));
  expect(name).toEqual(['Inter', '16px', '600']);
  expect(kicker).toEqual(['Inter', '12px', '500']);
  const [t, ph] = await Promise.all([toast.boundingBox(), page.locator('.t2 .ph video').boundingBox()]);
  // set in from the video's left edge a little
  expect(t!.x).toBeGreaterThan(ph!.x + 10);
  expect(t!.x).toBeLessThan(ph!.x + 40);
  expect(t!.y).toBeLessThan(ph!.y + 10);
  expect(t!.y + t!.height).toBeGreaterThan(ph!.y);
});

test('the page turns to night at the collage and stays night to the end, day again above it', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  // (no 3D here: in the test browser the frame is drawn in software, and a frame of it can outlast the whole ease)
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      return kind.startsWith('webgl') ? null : (orig as Function).call(this, kind, ...rest);
    } as typeof orig;
  });
  await page.goto('/');
  const html = page.locator('html');
  // 'rgb(…)' or color-mix's 'color(srgb …)', as 0–255
  const rgb = (c: string) => {
    const n = c.match(/[\d.]+/g)!.slice(0, 3).map(Number);
    return (c.startsWith('color(') ? n.map((v) => v * 255) : n).map(Math.round).join(',');
  };
  const colour = (sel: string, prop: 'color' | 'backgroundColor') => page.locator(sel).evaluate((e, p) => getComputedStyle(e)[p], prop).then(rgb);
  const bg = () => colour('body', 'backgroundColor');
  await expect(html).not.toHaveClass(/\bnight\b/);
  const day = await bg();
  // (measure once the page has settled: fonts and the images above the collage move it)
  await page.waitForLoadState('networkidle');
  await page.evaluate(() => document.fonts.ready);
  const box = await page.locator('#collage').evaluate((e) => ({ y: e.getBoundingClientRect().top + scrollY, h: e.getBoundingClientRect().height }));
  const nav = await page.locator('.head').evaluate((e) => e.getBoundingClientRect().bottom);
  const brow = await page.locator('#collage .eyebrow').evaluate((e) => e.getBoundingClientRect().top + scrollY);
  // the line is 50 px below the running head's bottom, or 34% of the window where that is further (night.ts)
  const early = Math.max(50, Math.round(0.34 * 900));
  // the eyebrow a few pixels short of that line: still day
  await page.evaluate((y) => scrollTo(0, y), brow - nav - early - 6);
  await page.waitForTimeout(700);
  await expect(html).not.toHaveClass(/\bnight\b/);
  expect(await bg()).toBe(day);
  // just past it: night, and the colours arrive by themselves in about 450 ms, without further scrolling
  await page.evaluate((y) => scrollTo(0, y), brow - nav - early + 2);
  await expect(html).toHaveClass(/\bnight\b/);
  // (time-based: the colours pass through the ones between, and arrive within about 450 ms; sampled in the page,
  // so a busy test runner cannot skip the middle)
  const seen = await page.evaluate(() => new Promise<{ mid: boolean; ms: number }>((done) => {
    const t0 = performance.now();
    let mid = false;
    const step = () => {
      const c = getComputedStyle(document.body).backgroundColor;
      const n = (c.match(/[\d.]+/g) || []).slice(0, 3).map(Number).map((v) => (c.startsWith('color(') ? v * 255 : v));
      const dark = n.every((v) => Math.round(v) === 26), light = n.every((v) => Math.round(v) === 255);
      if (!dark && !light) mid = true;
      if (dark) done({ mid, ms: performance.now() - t0 }); else requestAnimationFrame(step);
    };
    step();
  }));
  expect(seen.mid).toBe(true);
  // (the ease is 450 ms; the test browser paints the whole page's colours slowly, so allow it room)
  expect(seen.ms).toBeLessThan(1600);
  // back down below the line: day again
  await page.evaluate((y) => scrollTo(0, y), brow - nav - early - 6);
  await expect(html).not.toHaveClass(/\bnight\b/);
  await expect.poll(bg).toBe(day);
  await page.evaluate((y) => scrollTo(0, y), box.y + 200);
  await expect(html).toHaveClass(/\bnight\b/);
  await expect.poll(bg).toBe('26,26,26');
  // (exactly, once the 450 ms ease has finished)
  await expect.poll(() => page.locator('body').evaluate((e) => getComputedStyle(e).backgroundColor)).toMatch(/^rgb\(26, 26, 26\)$|^color\(srgb 0\.10196\d* 0\.10196\d* 0\.10196\d*\)$/);
  // the running head goes dark with it
  expect(await colour('.head', 'backgroundColor')).toBe('26,26,26');
  expect(await colour('#collage h2', 'color')).toBe('242,241,236');
  // and it stays night below the collage, through the details, the reservation, the questions and the colophon
  for (const sel of ['#specs', '.close', '#faq', '.colophon']) {
    await page.locator(sel).evaluate((e) => e.scrollIntoView({ block: 'center' }));
    await expect(html).toHaveClass(/\bnight\b/);
  }
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  await expect(html).toHaveClass(/\bnight\b/);
  await expect.poll(bg).toBe('26,26,26');
  expect(await colour('#specs .spec dd:first-of-type', 'color')).toBe('242,241,236');
  expect(await colour('.close .btn', 'backgroundColor')).toBe('242,241,236');
  expect(await colour('.close .btn', 'color')).toBe('26,26,26');
  expect(await colour('.qa dt:first-of-type', 'color')).toBe('242,241,236');
  expect(await colour('.close .field input', 'color')).toBe('242,241,236');
  // the display's diagonal is drawn on the picture: black on white, whatever the page's light
  expect(await page.locator('.diag span').first().evaluate((e) => getComputedStyle(e).color).then(rgb)).toBe('18,18,18');
  // scrolled back up above the threshold: day again
  await page.evaluate((y) => scrollTo(0, y), brow - nav - early - 200);
  await expect(html).not.toHaveClass(/\bnight\b/);
  await expect.poll(bg).toBe(day);
  expect(day).toBe('255,255,255');
});

test('the frame\'s shadow is the table\'s: none until its foot meets the table', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const [table, off, pair] = await page.evaluate(() => {
    const f = (window as any).__ff();
    return [f.stops[1][0], f.stops[1][1], f.stops[2][0]];
  });
  const ground = async (y: number, want: number) => {
    await page.evaluate((y) => scrollTo(0, y), y);
    expect(await page.evaluate(() => (window as any).__ff().st.ground)).toBe(want);
    // (the canvas follows on its next frame)
    await expect.poll(() => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--land').trim())).toBe(want.toFixed(3));
  };
  // in the air from the cover, most of the way down: no shadow at all
  for (const f of [0.3, 0.6, 0.85]) await ground(Math.round(f * table), 0);
  // at rest on the table
  await ground(Math.round(table + 20), 1);
  // and none once it has lifted off for the pair
  for (const f of [0.3, 0.7]) await ground(Math.round(off + f * (pair - off)), 0);
});

test('on a phone the cover\'s frame stands on the table too', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const bg = await page.locator('.cover .frame').evaluate((e) => {
    const c = getComputedStyle(e, '::before');
    return { content: c.content, image: c.backgroundImage };
  });
  expect(bg.content).not.toBe('none');
  expect(bg.image).toContain('linear-gradient');
  const [room, frame] = await Promise.all([
    page.locator('.cover .frame').evaluate((e) => { const c = getComputedStyle(e, '::before'); return parseFloat(c.width); }),
    page.locator('.cover .frame').boundingBox(),
  ]);
  expect(room).toBeGreaterThan(frame!.width);
});

test('the video plays muted in view, with the spectrogram over its lower third', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const video = page.locator('#how video');
  await expect(video).toHaveJSProperty('muted', true);
  await expect(video).toHaveAttribute('loop', '');
  await video.scrollIntoViewIfNeeded();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused && v.currentTime > 0.2), { timeout: 20_000 }).toBe(true);
  const [v, sp, un] = await Promise.all([video, page.locator('.spectro'), page.locator('.unmute')].map((l) => l.boundingBox()));
  // a band across the video's lower third
  expect(Math.abs(sp!.y + sp!.height - (v!.y + v!.height))).toBeLessThan(2);
  expect(Math.abs(sp!.height - v!.height / 3)).toBeLessThan(4);
  expect(Math.abs(sp!.width - v!.width)).toBeLessThan(2);
  // Unmute: a round speaker at the spectrogram's right end, off the picture
  expect(un!.x + un!.width).toBeGreaterThan(v!.x + v!.width - 70);
  expect(un!.y).toBeGreaterThan(sp!.y);
  // the ink drawn bright white over a dark scrim: inverted, lifted and contrasted
  const filter = await page.locator('.spectro img').evaluate((e) => getComputedStyle(e).filter);
  expect(filter).toContain('invert(1)');
  expect(Number(filter.match(/brightness\(([\d.]+)\)/)![1])).toBeGreaterThanOrEqual(2);
  expect(Number(filter.match(/contrast\(([\d.]+)\)/)![1])).toBeGreaterThan(1);
  const scrim = await page.locator('.spectro').evaluate((e) => getComputedStyle(e).backgroundImage);
  expect(Math.max(...[...scrim.matchAll(/rgba\(0, 0, 0, ([\d.]+)\)/g)].map((m) => Number(m[1])))).toBeGreaterThanOrEqual(0.7);
  // the speaker sits at the round button's centre (its hidden text once pushed it up)
  const shot = (await page.locator('.ph .unmute').screenshot()).toString('base64');
  const off = await page.evaluate(async (b64) => {
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    const g = c.getContext('2d')!;
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    const [cx, cy] = [c.width / 2, c.height / 2];
    let x0 = c.width, x1 = 0, y0 = c.height, y1 = 0;
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
      if (Math.hypot(x - cx, y - cy) > c.width * 0.42 || d[(y * c.width + x) * 4] < 200) continue;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
    return [(x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy];
  }, shot);
  expect(Math.abs(off[0])).toBeLessThan(1.5);
  expect(Math.abs(off[1])).toBeLessThan(1.5);
});

test('each recording lasts 6 s, or its video\'s length if that is shorter', async ({ page }) => {
  await page.goto('/');
  const lengths = await page.evaluate(async () => {
    const length = (el: HTMLMediaElement, src: string) => new Promise<number>((ok, fail) => {
      el.preload = 'metadata';
      el.onloadedmetadata = () => ok(el.duration);
      el.onerror = () => fail(new Error(src));
      el.src = src;
    });
    const out: [number, number][] = [];
    for (const s of ['cardinal', 'eastern-bluebird', 'tufted-titmouse', 'black-capped-chickadee'])
      out.push([await length(new Audio(), `audio/${s}-song.mp3`), await length(document.createElement('video'), `video/${s}.webm`)]);
    return out;
  });
  expect(lengths).toHaveLength(4);
  for (const [song, video] of lengths) expect(Math.abs(song - Math.min(6, video))).toBeLessThan(0.05);
});

test('with reduced motion the video shows its poster and does not play', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const video = page.locator('#how video');
  await video.scrollIntoViewIfNeeded();
  await page.waitForTimeout(1500);
  await expect(video).toHaveAttribute('poster', 'video/cardinal.webp');
  expect(await video.evaluate((v: HTMLVideoElement) => [v.paused, v.autoplay])).toEqual([true, false]);
});

test('the frame lands in the e-paper pair as the other size slides in beside it, and both hold while a light bar sweeps them', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  // the other size joins before anyone reaches the pair
  await expect(page.locator('canvas.ff3d')).toHaveCount(2, { timeout: 20_000 });
  const [off, [s0, s1]] = await page.evaluate(() => { const f = (window as any).__ff(); return [f.stops[1][1], f.stops[2].slice(0, 2)]; });
  expect(s1 - s0).toBeGreaterThan(200);
  const at = async (y: number) => {
    await page.evaluate((y) => scrollTo(0, y), Math.round(y));
    return page.evaluate(() => (window as any).__ff());
  };
  const states = [];
  // (whole pixels inside the pin: a scroll a fraction short of it is not yet pinned, and the stop's last tenth of a
  // window goes up with the page once the pin lets go)
  const [a, b] = [Math.ceil(s0), Math.floor(s1 - 0.1 * 900)];
  for (const f of [0, 0.25, 0.5, 0.75, 1]) states.push(await at(a + f * (b - a)));
  const nav = await page.locator('.head').evaluate((e) => e.getBoundingClientRect().height);
  for (const { st, pair } of states) {
    // both still, side by side: B&W's 10.3-inch (the page's tone) on the left, the 13.3-inch beside it at its true size
    expect(st.rect.y).toBeCloseTo(states[0].st.rect.y, 3);
    expect(st.rect.x).toBeCloseTo(states[0].st.rect.x, 3);
    const p = pair.partner.rect;
    expect(p.x).toBeCloseTo(states[0].pair.partner.rect.x, 3);
    // …the 13.3-inch behind, the 10.3-inch overlapping a quarter of its own width
    expect(p.x).toBeCloseTo(st.rect.x + st.rect.w * 0.75, -1);
    expect(st.rect.h / p.h).toBeCloseTo(295 / 371, 2);
    // standing on the same line, wholly in the window
    expect(Math.abs(st.rect.y + st.rect.h - (p.y + p.h))).toBeLessThan(1);
    expect(p.y).toBeGreaterThanOrEqual(nav);
    expect(p.y + p.h).toBeLessThanOrEqual(900);
  }
  // the bar rises over the pair's first half-window of scroll, then is gone
  const bars = [];
  for (const f of [0.05, 0.3, 0.55, 0.8]) bars.push((await at(s0 + f * 450)).st.bar);
  for (let i = 1; i < bars.length; i++) expect(bars[i]).toBeGreaterThan(bars[i - 1]);
  expect((await at(s0 + 470)).st.bar).toBeNull();
  // on the way in from the table, the frame never leaves the window's top or bottom, and the other size slides in
  // from past the right edge over the flight's second half
  const xs = [];
  for (const f of [0.2, 0.4, 0.6, 0.8]) {
    const { st, pair } = await at(off + f * (s0 - off));
    expect(st.rect.y).toBeGreaterThanOrEqual(nav - 1);
    expect(st.rect.y + st.rect.h).toBeLessThanOrEqual(901);
    xs.push(pair.partner.rect?.x ?? null);
  }
  expect(xs[0]).toBeNull();
  expect(xs[2]).toBeGreaterThan(xs[3]);
  expect(xs[2]).toBeLessThan(1440);
});

test('the pair refreshes together once by itself, then on Refresh, with a timer under each at the panel\'s own pace', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000&rate=10');
  await expect(page.locator('canvas.ff3d')).toHaveCount(2, { timeout: 20_000 });
  const refresh = page.locator('#pair .run button');
  const timers = page.locator('#pair .timer');
  await expect(refresh).toBeDisabled();
  await expect(timers).toHaveText(['0.0\u00a0s', '0.0\u00a0s']);
  const [s0] = await page.evaluate(() => (window as any).__ff().stops[2]);
  await page.evaluate((y) => scrollTo(0, y), Math.round(s0 + 20));
  // both to the Wild Turkey; each timer stops at its own refresh's length, in the panel's time
  await expect(timers).toHaveText(['1.0\u00a0s', '15.6\u00a0s'], { timeout: 20_000 });
  const glass = () => page.evaluate(() => (window as any).__ff().glass);
  expect(Object.values(await glass()).every((g) => /wild-turkey/.test(g as string))).toBe(true);
  // and back to the Cedar Waxwing on Refresh, which waits until both are done
  await expect(refresh).toBeEnabled();
  await expect(refresh).toHaveText('Watch them refresh');
  await refresh.click();
  await expect(refresh).toBeDisabled();
  await expect(refresh).toHaveText('Refreshing…');
  await expect.poll(async () => Object.values(await glass()).every((g) => /cedar-waxwing/.test(g as string)), { timeout: 20_000 }).toBe(true);
  await expect(timers).toHaveText(['1.0\u00a0s', '15.6\u00a0s'], { timeout: 20_000 });
  await expect(refresh).toBeEnabled();
  await expect(refresh).toHaveText('Watch them refresh');
  // leaving for the art spread, the captions and the button go, and come back with the frame
  const [s0b, s1] = await page.evaluate(() => (window as any).__ff().stops[2]);
  await page.evaluate((y) => scrollTo(0, y), Math.round(s1 + 40));
  await expect(page.locator('#pair')).toHaveClass(/\baway\b/);
  for (const sel of ['#pair .ep.s10 figcaption', '#pair .ep.s13 figcaption', '#pair .run']) await expect(page.locator(sel)).toHaveCSS('opacity', '0');
  await page.evaluate((y) => scrollTo(0, y), Math.round(s0b + 20));
  await expect(page.locator('#pair')).not.toHaveClass(/\baway\b/);
  await expect(page.locator('#pair .run')).toHaveCSS('opacity', '1');
});

for (const [name, setup] of [
  ['on a phone', async (page: import('@playwright/test').Page) => { await page.setViewportSize({ width: 390, height: 844 }); }],
  ['with reduced motion', async (page: import('@playwright/test').Page) => { await page.emulateMedia({ reducedMotion: 'reduce' }); }],
] as const) {
  test(`${name} the pair is flat, its glass live, and refreshes at the panel's own pace`, async ({ page }) => {
    await setup(page);
    const models: string[] = [];
    page.on('request', (r) => { if (/\.glb$/.test(r.url())) models.push(r.url()); });
    await page.goto('/?rate=10');
    await page.locator('#pair').scrollIntoViewIfNeeded();
    await expect(page.locator('#pair')).toHaveClass(/\blive\b/, { timeout: 20_000 });
    await expect(page.locator('#pair .flat canvas')).toHaveCount(2);
    const refresh = page.locator('#pair .run button');
    const timers = page.locator('#pair .timer');
    if (name === 'with reduced motion') {
      // nothing moves by itself: Refresh starts it
      await page.waitForTimeout(2000);
      await expect(timers).toHaveText(['0.0\u00a0s', '0.0\u00a0s']);
      await refresh.click();
    }
    await expect(timers).toHaveText(['1.0\u00a0s', '15.6\u00a0s'], { timeout: 20_000 });
    await expect(refresh).toBeEnabled();
    expect(models).toEqual([]);
    const [sw, cw] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    expect(sw).toBeLessThanOrEqual(cw);
  });
}

test('a wall frame opens large and closes again', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const frame = page.locator('.wall .cat figure').nth(6).locator('.im');
  await expect(frame).toHaveAttribute('role', 'button');
  await expect(frame).toHaveAttribute('aria-label', 'Green-breasted Mango');
  await frame.scrollIntoViewIfNeeded();
  const box = page.locator('.lightbox');
  // a click opens it, centred, as large as fits, with its caption's three lines
  await frame.click();
  await expect(box).toBeVisible();
  await expect(box).toHaveAttribute('role', 'dialog');
  await expect(box.locator('figcaption')).toHaveText('Green-breasted MangoAnthracothorax prevostiiAudubon’s The Birds of America');
  const close = box.getByRole('button', { name: 'Close' });
  await expect(close).toBeFocused();
  await page.waitForTimeout(600);
  // (the flight in is done: under the suite's load its first frames can come late)
  await box.locator('img').evaluate((i) => Promise.all(i.getAnimations().map((a) => a.finished)));
  const img = (await box.locator('img').boundingBox())!;
  expect(img.height).toBeGreaterThan(900 * 0.75);
  expect(Math.abs(img.x + img.width / 2 - 720)).toBeLessThan(2);
  // white at 96%
  const bgc = await box.evaluate((e) => getComputedStyle(e).backgroundColor);
  expect(Number(bgc.match(/([\d.]+)\)$/)![1])).toBeCloseTo(0.96, 1);
  expect(bgc).toMatch(/^(rgba\(255, 255, 255|oklab\(0\.99|color\(srgb 1 1 1)/);
  // focus stays in it, going round Close, Previous and Next
  const prevB = box.getByRole('button', { name: 'Previous' });
  const nextB = box.getByRole('button', { name: 'Next' });
  await page.keyboard.press('Tab');
  await expect(prevB).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(nextB).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(close).toBeFocused();
  // Esc closes it, and the focus goes back to the frame
  await page.keyboard.press('Escape');
  await expect(box).toHaveCount(0);
  await expect(frame).toBeFocused();
  // Enter opens it; a click outside closes it
  await page.keyboard.press('Enter');
  await expect(box).toBeVisible();
  await page.waitForTimeout(600);
  await page.mouse.click(30, 150); // (the left edge's middle is Previous)
  await expect(box).toHaveCount(0);
  await expect(frame).toBeFocused();
  // and Close closes it
  await frame.click();
  await page.waitForTimeout(600);
  await close.click();
  await expect(box).toHaveCount(0);
  await expect(frame).toBeFocused();
});

for (const size of ['10', '13']) {
  test(`the ${size}-inch leaves the table from where it stands, in front of the table's room and under the running head`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`/?hold=600000&size=${size}`);
    await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
    const [off, pair] = await page.evaluate(() => { const s = (window as any).__ff().stops; return [s[1][1], s[2][0]]; });
    const nav = await page.locator('.head').evaluate((e) => e.getBoundingClientRect().bottom);
    const z = (sel: string) => page.locator(sel).first().evaluate((e) => Number(getComputedStyle(e).zIndex));
    // it sets off wholly under the head, and the room it stood in never covers it as it goes
    for (const f of [0, 0.1, 0.25, 0.5, 0.75, 0.95]) {
      await page.evaluate((y) => scrollTo(0, y), Math.round(off + f * (pair - off)));
      const st = await page.evaluate(() => (window as any).__ff().st);
      expect(st.rect.y, String(f)).toBeGreaterThanOrEqual(nav - 1);
      if (f <= 0.25) {
        expect(st.over, String(f)).toBe(true);
        await expect(page.locator('canvas.ff3d:not(.empty).over')).toHaveCount(1);
        const canvas = await z('canvas.ff3d:not(.empty).over');
        expect(canvas).toBeGreaterThan(0);
        expect(canvas).toBeLessThan(await z('.head'));
      }
    }
  });
}
test('each chapter opens with an eyebrow, not a numbered rule', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('.folio .eyebrow')).toHaveText(['How it works', 'E-paper', 'The art', 'From the collection', 'The collage', 'Technical details']);
  for (const f of await page.locator('.folio').all()) {
    expect(await f.evaluate((e) => getComputedStyle(e).borderTopWidth)).toBe('0px');
  }
  const [size, colour, graphite] = await page.locator('.folio .eyebrow').first().evaluate((e) => {
    const c = getComputedStyle(e);
    const g = document.createElement('span');
    g.style.color = 'var(--graphite)';
    document.body.append(g);
    const out = [c.fontSize, c.color, getComputedStyle(g).color];
    g.remove();
    return out;
  });
  expect(size).toBe('13px');
  expect(colour).toBe(graphite);
  expect(await page.locator('body').innerText()).not.toMatch(/\b(I|II|III|IV|V|VI)\. /);
});

test('in the lightbox the arrow keys step through the wall, wrapping', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const names = await page.locator('.wall .cat .nm').allTextContents();
  expect(names.length).toBe(12);
  const box = page.locator('.lightbox');
  const shown = () => box.locator('figure:last-of-type .nm').textContent();
  const last = page.locator('.wall .cat figure').last().locator('.im');
  await last.scrollIntoViewIfNeeded();
  await last.click();
  await expect(box).toHaveAttribute('aria-label', names[11]);
  // Right from the last wraps to the first
  await page.keyboard.press('ArrowRight');
  await expect(box).toHaveAttribute('aria-label', names[0]);
  await expect.poll(shown).toBe(names[0]);
  // a quick cross-fade: one figure left once it is done
  await expect(box.locator('figure')).toHaveCount(1);
  await page.keyboard.press('ArrowRight');
  await expect.poll(shown).toBe(names[1]);
  // Left twice: back past the first to the last
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('ArrowLeft');
  await expect(box).toHaveAttribute('aria-label', names[11]);
  await expect.poll(shown).toBe(names[11]);
  // the buttons do the same
  await box.hover();
  await box.getByRole('button', { name: 'Next' }).click();
  await expect.poll(shown).toBe(names[0]);
  await box.getByRole('button', { name: 'Previous' }).click();
  await expect.poll(shown).toBe(names[11]);
  // it closes on the frame it shows, and the focus goes back to that frame
  await page.keyboard.press('ArrowLeft');
  await expect.poll(shown).toBe(names[10]);
  await page.keyboard.press('Escape');
  await expect(box).toHaveCount(0);
  await expect(page.locator('.wall .cat figure').nth(10).locator('.im')).toBeFocused();
});

test('no hatched surface anywhere, and the live frame draws no shadow floor', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const hatched = await page.evaluate(() => [...document.querySelectorAll('*')].flatMap((e) =>
    [getComputedStyle(e), getComputedStyle(e, '::before'), getComputedStyle(e, '::after')]
      .filter((c) => /repeating-|url\([^)]*(hatch|table|floor)/.test(c.backgroundImage))
      .map(() => e.tagName + '.' + e.className)));
  expect(hatched).toEqual([]);
  expect(await page.evaluate(() => (window as any).__ff().floor)).toBe(false);
});

test("the cover's room fades to white across the text column", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  for (const [sel, pseudo] of [['.cover', '::before'], ['.table', '::before']]) {
    const mask = await page.locator(sel).evaluate((e, p) => { const c = getComputedStyle(e, p); return c.maskImage || c.webkitMaskImage; }, pseudo);
    expect(mask).toMatch(/^linear-gradient\(to right, (transparent|rgba\(0, 0, 0, 0\))/);
  }
});

test('each eyebrow sits right above its headline', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  for (const id of ['art', 'how', 'collage']) {
    const [e, h] = await Promise.all([page.locator(`#${id} .eyebrow`).boundingBox(), page.locator(`#${id} h2`).boundingBox()]);
    const gap = h!.y - (e!.y + e!.height);
    expect(gap).toBeGreaterThanOrEqual(0);
    expect(gap).toBeLessThanOrEqual(20);
    expect(Math.abs(e!.x - h!.x)).toBeLessThan(12);
  }
});

test('the glass never refreshes while the frame is in flight', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const stops = await page.evaluate(() => (window as any).__ff().stops.map((x: number[]) => [x[0], x[1]]));
  const st = async (y: number) => { await page.evaluate((y) => scrollTo(0, y), Math.round(y)); return page.evaluate(() => (window as any).__ff().st); };
  // from the cover to the table: the cycle, then no change, until it has landed, then the detection
  expect((await st(0.2 * stops[1][0])).screen).toBe('cycle');
  for (const f of [0.5, 0.8, 0.97]) expect((await st(f * stops[1][0])).screen).toBeNull();
  expect((await st(stops[1][0] + 5)).screen).toBe('table');
  // from the table to the pair, and from the pair to the art spread: what it left with, until it has landed
  for (const [from, to, there] of [[1, 2, 'pair'], [2, 3, 'art']] as const) {
    for (const f of [0.2, 0.5, 0.8]) expect((await st(stops[from][1] + f * (stops[to][0] - stops[from][1]))).screen).toBeNull();
    expect((await st(stops[to][0] + 5)).screen).toBe(there);
  }
});

// Technical details: each display's diagonal runs corner to corner of its own glass, and each frame stands centred
// over its caption, a phone's narrow 10-inch included (W-918)
for (const [w, h] of [[390, 844], [1440, 900]]) {
  test(`at ${w} the technical details' diagonals sit on their glass`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    await page.evaluate(() => document.fonts.ready);
    for (const size of ['s10', 's13']) {
      const [img, diag, cap] = await Promise.all(['img', '.diag', 'figcaption b'].map((s) => page.locator(`#specs .ho.${size} ${s}`).boundingBox()));
      expect(diag!.x, size).toBeGreaterThan(img!.x);
      expect(diag!.x + diag!.width, size).toBeLessThan(img!.x + img!.width);
      expect(Math.abs(img!.x + img!.width / 2 - (cap!.x + cap!.width / 2)), size).toBeLessThan(1.5);
    }
  });
}

// From the pair to the art spread the frame crosses the art's headline as it comes up: over it, not under (W-916)
test('the frame flies to the art spread over its words', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  const [from, to] = await page.evaluate(() => { const s = (window as any).__ff().stops; return [s[2][1], s[3][0]]; });
  for (const f of [0.25, 0.5, 0.75]) {
    await page.evaluate((y) => scrollTo(0, y), Math.round(from + f * (to - from)));
    await expect.poll(() => page.evaluate(() => (window as any).__ff().st.over)).toBe(true);
    await expect(page.locator('canvas.ff3d.live.over')).toHaveCSS('z-index', '5');
  }
});

test('each of the running head\'s links lands its section\'s eyebrow a little under the head', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  for (const id of ['art', 'how', 'specs', 'faq']) {
    await page.evaluate(() => scrollTo(0, 0));
    await page.locator(`.head nav a[href="#${id}"]`).click();
    await expect(page).toHaveURL(new RegExp(`#${id}$`));
    // (a smooth scroll: wait for it to arrive)
    const gap = () => page.evaluate((id) => (document.querySelector(`#${id} .eyebrow`) ?? document.querySelector(`#${id} h2`))!.getBoundingClientRect().top - document.querySelector('.head')!.getBoundingClientRect().bottom, id);
    await expect.poll(async () => { const g = await gap(); return g >= 70 && g <= 120; }, { message: id, timeout: 10_000 }).toBe(true);
    await page.waitForTimeout(400);
    const g = await gap();
    expect(g, id).toBeGreaterThanOrEqual(70);
    expect(g, id).toBeLessThanOrEqual(120);
    if (id === 'art') {
      // the frame pinned beside the headline, not on its way there
      // (the art stop is the journey's fourth: the cover, the table, the pair, the art)
      const [y, art] = await page.evaluate(() => [scrollY, (window as any).__ff().stops[3]]);
      expect(y).toBeGreaterThanOrEqual(art[0]);
      expect(y).toBeLessThanOrEqual(art[1]);
      await expect(page.locator('#art h2')).toBeInViewport();
    }
  }
});

test("the running head's Join the waitlist lands on the cover as it opens, its frame at rest and the cursor in the field", async ({ page }) => {
  await page.setViewportSize({ width: 1512, height: 860 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  await page.evaluate(() => scrollTo(0, document.getElementById('art')!.getBoundingClientRect().top + scrollY));
  await page.locator('.head nav a.btn').click();
  await expect(page).toHaveURL(/#waitlist$/);
  await expect(page.locator('#wl-hero-email')).toBeFocused();
  await expect.poll(() => page.evaluate(() => scrollY), { timeout: 10_000 }).toBe(0);
  expect(await page.evaluate(() => (window as any).__ff().st.lift)).toBe(0);
  await expect(page.locator('.cover .cta .wl-note')).toBeInViewport({ ratio: 1 });
});

test('on a phone the links land under the slimmer head too', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  // (the section links are hidden on a phone: a page opened at one lands the same way)
  for (const id of ['how', 'specs']) {
    await page.goto(`/#${id}`);
    await page.waitForLoadState('load');
    await expect.poll(async () => {
      const [nav, brow] = await Promise.all([page.locator('.head').evaluate((e) => e.getBoundingClientRect().bottom), page.locator(`#${id} .eyebrow`).evaluate((e) => e.getBoundingClientRect().top)]);
      return brow - nav >= 0 && brow - nav <= 40;
    }, { timeout: 10_000 }).toBe(true);
  }
  // the waitlist's: the whole signup, under its frame
  await page.goto('/#waitlist');
  await page.waitForLoadState('load');
  await expect.poll(() => page.evaluate(() => scrollY), { timeout: 10_000 }).toBeGreaterThan(0);
  await expect(page.locator('.cover .cta')).toBeInViewport({ ratio: 1 });
});

// the cover's frames stand at their true sizes: one box, the 13.3-inch's, whichever the page shows, on the first screen
// and under the switch
for (const [w, h] of [[1512, 860], [1440, 800], [1366, 768], [1280, 720], [1920, 1080]]) {
  test(`at ${w} × ${h} the cover's frames stand at their true sizes, on the first screen, under the switch`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/?size=10');
    await page.evaluate(() => document.fonts.ready);
    const bw = (await page.locator('.cover .frame').boundingBox())!;
    await page.locator('.tone.pill button[data-tone="13"]').evaluate((b: HTMLButtonElement) => b.click());
    await expect(page.locator('html')).toHaveAttribute('data-tone', '13');
    const box = (await page.locator('.cover .frame').boundingBox())!;
    const pill = (await page.locator('.tone.pill').boundingBox())!;
    for (const k of ['x', 'y', 'width', 'height'] as const) expect(Math.abs(box[k] - bw[k]), k).toBeLessThan(1);
    expect(box.y + .026 * box.height).toBeGreaterThan(pill.y + pill.height);
    expect(box.y + box.height).toBeLessThanOrEqual(h);
  });
}

test("the cover's headline is set flush left, and its line of facts has the heart centred on it, on one line, a little apart from the field", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await page.evaluate(() => document.fonts.ready);
  const lefts = await page.locator('.cover h1 span').evaluateAll((ss) => ss.map((s) => s.getBoundingClientRect().left));
  for (const l of lefts) expect(Math.abs(l - lefts[0])).toBeLessThan(1);
  const [field, icon, text] = await Promise.all(['.cover .field', '.cover .wl-note .icon', '.cover .wl-note > span'].map((s) => page.locator(s).boundingBox()));
  expect(text!.y - (field!.y + field!.height)).toBeGreaterThanOrEqual(19);
  expect(Math.abs(icon!.y + icon!.height / 2 - (text!.y + text!.height / 2))).toBeLessThan(1);
  const lh = await page.locator('.cover .wl-note').evaluate((e) => parseFloat(getComputedStyle(e).lineHeight));
  expect(text!.height).toBeLessThan(1.5 * lh);
});

test('Color / B&W in the running head switches every frame on the page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d')).toHaveCount(1, { timeout: 20_000 });
  await expect(page.locator('html')).toHaveAttribute('data-tone', '10');
  await page.locator('.tone button[data-tone="13"]').click();
  await expect(page.locator('html')).toHaveAttribute('data-tone', '13');
  await expect(page.locator('#stage .poster')).toHaveAttribute('src', 'img/poster-13.webp');
  await expect(page.locator('#table-slot .still')).toHaveAttribute('src', 'img/wall/table-13-cardinal.webp');
  await expect(page.locator('#collage .season img').first()).toHaveAttribute('src', 'img/seasons/13-spring.webp');
  // the 13-inch joins at the cover, and takes over the drawing there
  await expect(page.locator('canvas.ff3d')).toHaveCount(2, { timeout: 20_000 });
  await expect.poll(() => page.locator('canvas.ff3d:not(.empty)').count(), { timeout: 20_000 }).toBe(1);
  // remembered on the next visit
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-tone', '13');
  await expect(page.locator('.tone button[data-tone="13"]')).toHaveAttribute('aria-pressed', 'true');
});


test('a lost WebGL context hands the page back to its stills', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  await expect(page.locator('canvas.ff3d.live').first()).toBeAttached({ timeout: 20_000 });
  await page.evaluate(() => (document.querySelector('canvas.ff3d') as HTMLCanvasElement).getContext('webgl2')!.getExtension('WEBGL_lose_context')!.loseContext());
  await expect(page.locator('html')).not.toHaveClass(/\bchoreo\b/);
  await expect(page.locator('canvas.ff3d')).toHaveCount(0);
  await expect(page.locator('#stage .poster')).toBeVisible();
  expect(await page.locator('#art-slot .still').evaluate((e) => getComputedStyle(e).visibility)).toBe('visible');
});

test('the switch shows only near a frame', async ({ page }) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  // (a phone's cover keeps its signup clear: the switch comes with the wall)
  await expect(page.locator('.tone.pill')).toHaveCSS('opacity', '0');
  await page.locator('.wall .cat').scrollIntoViewIfNeeded();
  await expect(page.locator('.tone.pill')).toHaveCSS('opacity', '1');
  await page.locator('#faq').scrollIntoViewIfNeeded();
  await expect(page.locator('.tone.pill')).toHaveCSS('opacity', '0');
});

test('on a tablet the cover\'s sentence and signup are on top of the room', async ({ page }) => {
  await page.setViewportSize({ width: 760, height: 1024 });
  await page.goto('/');
  for (const sel of ['.cover .copy > p:first-child', '.cover .cta .field', '.cover .cta .wl-note']) {
    const hit = await page.locator(sel).evaluate((e) => { const b = e.getBoundingClientRect(); const x = document.elementFromPoint(b.x + 8, b.y + b.height / 2); return !!x && (x === e || e.contains(x)); });
    expect(hit, sel).toBe(true);
  }
});

test('the video has its own Pause, which holds until pressed again', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  const video = page.locator('#how video');
  await video.scrollIntoViewIfNeeded();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused), { timeout: 20_000 }).toBe(true);
  const pause = page.locator('#how .pause');
  await pause.click();
  await expect(pause).toHaveAttribute('aria-pressed', 'true');
  await expect(pause).toHaveAttribute('aria-label', 'Play the video');
  expect(await video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(true);
  // the sound is untouched by it
  await expect(page.locator('.unmute')).toBeVisible();
  await pause.click();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused)).toBe(true);
});

test("B&W's wall closes up round the smaller frames", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const im = page.locator('.wall .cat figure:first-child .im');
  const img = im.locator('img');
  const [a, b] = await Promise.all([im.boundingBox(), img.boundingBox()]);
  // the frame fills its box: no dead band above it
  expect(Math.abs(a!.y - b!.y)).toBeLessThan(2);
  expect(Math.abs(a!.height - b!.height)).toBeLessThan(2);
});


test('the page sets its text in a handful of sizes: the serif at four, the small capitals at one', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.evaluate(() => document.fonts.ready);
  const sizes = await page.evaluate(() => {
    const out = new Set<string>();
    for (const el of document.querySelectorAll('header *, main *, footer *')) {
      // (the headlines are the display; the notification on the video is BirdNET's, set as an app sets it)
      if (el.closest('h1, h2, .toast, .fnref, .unmute')) continue;
      if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim())) continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      out.add(`${cs.fontFamily.includes('Fell') ? 'caps' : cs.fontFamily.includes('Garamond') ? 'serif' : cs.fontFamily} ${cs.fontSize}`);
    }
    return [...out].sort();
  });
  expect(sizes).toEqual(['caps 13px', 'serif 15px', 'serif 17px', 'serif 21px', 'serif 26px']);
});

test('one corner for every button, the switch and the field; the footer drawn in the page\'s ink and hairline', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  for (const sel of ['.head .btn', '.run .btn', '.tone.pill', '.tone.pill button', '.cover .field input', '.close .field input'])
    await expect(page.locator(sel).first(), sel).toHaveCSS('border-top-left-radius', '2px');
  // (the waitlist's button is joined to its field: its outer corners are the field's)
  for (const sel of ['.cover .field .btn', '.close .field .btn'])
    await expect(page.locator(sel), sel).toHaveCSS('border-top-right-radius', '2px');
  // the colophon's rule is a hairline, as the running head's is, and the Wells Workshop mark is in the page's ink
  const hair = await page.locator('.head').evaluate((e) => getComputedStyle(e).borderBottomColor);
  await expect(page.locator('.colophon')).toHaveCSS('border-top-color', hair);
  for (const fill of await page.locator('.colophon .ww-logo path').evaluateAll((ps) => ps.map((p) => p.getAttribute('fill')))) expect(fill).toBe('currentColor');
});

test("B&W's captions line up with its smaller frames", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-tone', '10');
  const fig = page.locator('.wall .cat figure').nth(1);
  await fig.scrollIntoViewIfNeeded();
  const [im, cap] = await Promise.all([fig.locator('.im').boundingBox(), fig.locator('figcaption').boundingBox()]);
  expect(Math.abs(im!.x - cap!.x)).toBeLessThan(1);
  expect(Math.abs(im!.width - cap!.width)).toBeLessThan(1);
});

for (const [w, h] of [[1920, 1080], [1440, 900], [1280, 800], [1024, 768]]) {
  test(`at ${w} the cover's headline stops short of its frame`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    await page.evaluate(() => document.fonts.ready);
    const [rights, frame] = await page.evaluate(() => {
      const right = (l: string) => {
        const r = document.createRange();
        r.selectNodeContents(document.querySelector(`.cover h1 ${l}`)!);
        return r.getBoundingClientRect().right;
      };
      return [['.l1', '.l2', '.l3'].map(right), document.querySelector('.cover .frame')!.getBoundingClientRect().left];
    });
    // every line beside the frame: narrower than 1100px its top edge is the second line's cap line, and the first
    // passes over its box
    for (const right of w >= 1100 ? rights : rights.slice(1)) expect(right).toBeLessThan(frame);
  });
}

// The cover's headline, sentence and frame are one unit. Both frames stand at their true sizes in the 13.3-inch's box:
// Color's top edge is .026 down it; B&W's foot is .9614 down it, its right side .1036 in. EB Garamond's cap line is .1306em under
// the h1's top at line-height .86, the second line's .86em lower, the third's baseline 2.5036em down.
// The words end in the note under the signup field: its last baseline is the frame's foot. EB Garamond's content area
// is 1.3057em and its descent .2993em, so the baseline is the half-leading and the descent above the box's bottom.
const coverLines = () => {
  const h1 = document.querySelector('.cover h1')!;
  const F = parseFloat(getComputedStyle(h1).fontSize), top = h1.getBoundingClientRect().top;
  const f = document.querySelector('.cover .frame')!.getBoundingClientRect();
  const field = document.querySelector('.cover .cta .field')!.getBoundingClientRect();
  const note = document.querySelector('.cover .cta .wl-note')!, ncs = getComputedStyle(note), nfs = parseFloat(ncs.fontSize);
  const noteBox = note.getBoundingClientRect();
  const copy = document.querySelector('.cover .copy')!.getBoundingClientRect();
  return {
    cap1: top + .1306 * F, cap2: top + .9906 * F, base3: top + 2.5036 * F,
    topEdge: f.top + .026 * f.height, feet: f.top + .9614 * f.height, bwRight: f.right - .1036 * f.width, boxLeft: f.left,
    fieldFoot: field.bottom, noteTop: noteBox.top,
    noteFoot: noteBox.bottom - ((parseFloat(ncs.lineHeight) - 1.3057 * nfs) / 2 + .2993 * nfs),
    copyTop: copy.top, copyRight: copy.right, copyBottom: copy.bottom,
    contentRight: document.querySelector('.head')!.getBoundingClientRect().right, vh: innerHeight,
  };
};

// a landscape window: the headline's cap line is Color's frame's top edge (narrower than 1100px, its second line's), the
// signup note's last baseline B&W's frame's foot (the field above it), B&W's right edge the content's, the sentence
// clear of the frame, and all of it on the first screen (W-916, W-1021)
for (const [w, h, line] of [[1440, 900, 1], [1920, 1080, 1], [1600, 645, 1], [1250, 1000, 1], [1280, 800, 1], [1024, 768, 2], [900, 700, 2]] as const) {
  test(`at ${w} × ${h} the cover's headline, sentence and frame share their lines`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    await page.evaluate(() => document.fonts.ready);
    const g = await page.evaluate(coverLines);
    expect(Math.abs((line === 1 ? g.cap1 : g.cap2) - g.topEdge)).toBeLessThan(2);
    expect(Math.abs(g.noteFoot - g.feet)).toBeLessThan(2);
    expect(g.fieldFoot).toBeLessThanOrEqual(g.noteTop);
    expect(Math.abs(g.bwRight - g.contentRight)).toBeLessThan(2);
    expect(g.copyRight).toBeLessThan(g.boxLeft);
    expect(g.copyBottom).toBeLessThanOrEqual(g.vh);
  });
}

// a portrait window or a tablet: the headline, then the frame a little under it, then the words, none over another,
// all on the first screen (W-916)
for (const [w, h] of [[943, 1333], [1100, 1300], [834, 1194], [768, 1024]]) {
  test(`at ${w} × ${h} the cover stacks the headline, the frame and the sentence`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    await page.evaluate(() => document.fonts.ready);
    const g = await page.evaluate(coverLines);
    expect(g.topEdge).toBeGreaterThan(g.base3);
    expect(g.topEdge - g.base3).toBeLessThan(80);
    expect(g.copyTop).toBeGreaterThan(g.feet);
    expect(g.fieldFoot).toBeLessThanOrEqual(g.noteTop);
    expect(g.copyBottom).toBeLessThanOrEqual(g.vh);
  });
}

test("the video's corners are a frame's, and the table's line sits centred under its frame", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('#how video')).toHaveCSS('border-top-left-radius', '12px');
  await expect(page.locator('#how .spectro')).toHaveCSS('border-bottom-left-radius', '12px');
  const then = page.locator('.t3 .then');
  await then.scrollIntoViewIfNeeded();
  const [t, slot] = await Promise.all([then.locator('span:visible').boundingBox(), page.locator('#table-slot').boundingBox()]);
  expect(Math.abs(t!.x + t!.width / 2 - (slot!.x + slot!.width / 2))).toBeLessThan(2);
});

test('on a wide window the page runs no wider than 1296px, centred', async ({ page }) => {
  for (const [w, h] of [[1920, 1080], [2560, 1440]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('/');
    const edge = (w - 1296) / 2;
    for (const sel of ['.head', '.cover h1', '#epaper', '.colophon']) {
      const b = (await page.locator(sel).boundingBox())!;
      expect(Math.abs(b.x - edge), `${sel} at ${w}`).toBeLessThan(1);
    }
    for (const sel of ['.head', '.colophon']) expect((await page.locator(sel).boundingBox())!.width).toBeLessThanOrEqual(1296.5);
    // the switch keeps to the content's right edge
    const pill = (await page.locator('.tone.pill').boundingBox())!;
    expect(Math.abs(pill.x + pill.width - (w - edge))).toBeLessThan(1);
  }
});

test('the icons are one family: a 24-unit grid, a 1.5px line, one size (the seasons\' marks the large one)', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/?hold=600000');
  // (the lightbox's too: open one)
  await page.locator('.wall .cat .im').first().scrollIntoViewIfNeeded();
  await page.locator('.wall .cat .im').first().click();
  await expect(page.locator('.lightbox')).toBeVisible();
  const icons = await page.evaluate(() => [...document.querySelectorAll('svg')].filter((s) => !s.closest('.lockup, .ww-logo, .diag, .head, .colophon .ww')).map((s) => {
    const cs = getComputedStyle(s);
    return { cls: s.getAttribute('class'), box: s.getAttribute('viewBox'), w: cs.width, stroke: getComputedStyle(s.querySelector('path, circle')!).strokeWidth,
      effect: getComputedStyle(s.querySelector('path, circle')!).vectorEffect, fill: getComputedStyle(s.querySelector('path, circle')!).fill };
  }));
  expect(icons.length).toBeGreaterThanOrEqual(14);
  for (const i of icons) {
    expect(i.cls, JSON.stringify(i)).toContain('icon');
    expect(i.box).toBe('0 0 24 24');
    expect(i.stroke).toBe('1.5px');
    expect(i.effect).toBe('non-scaling-stroke');
    expect(i.fill).toBe('none');
  }
  expect(new Set(icons.map((i) => i.w).filter((w) => w !== 'auto'))).toEqual(new Set(['24px', '40px']));
});

test('the close is a window of its own: the words beside the frame on its kickstand, in the page\'s tone', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const close = page.locator('.close');
  await close.scrollIntoViewIfNeeded();
  const nav = (await page.locator('.head').boundingBox())!.height;
  expect((await close.boundingBox())!.height).toBeGreaterThanOrEqual(900 - nav - 1);
  const [h, fig] = [(await page.locator('.close h2').boundingBox())!, (await page.locator('.close .stand').boundingBox())!];
  expect(fig.x).toBeGreaterThan(h.x + h.width);
  await expect(page.locator('.close .stand img')).toBeVisible();
  await page.locator('.tone').getByRole('button', { name: 'Color' }).click();
  await expect(page.locator('.close .stand img')).toHaveAttribute('src', 'img/wall/table-13-cardinal.webp');
});
