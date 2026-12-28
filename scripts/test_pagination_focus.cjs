// Exercise the shipped catalog script with synthetic cards and no browser dependencies.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");

function loadCatalog(clipboard, {
  address = "https://example.test/catalog",
  writeAddress = (location, url) => { location.href = url; },
  resources = Array.from({ length: 30 }, (_, i) => ({ title: i % 2 ? "needle" : "other" })),
} = {}) {
  let active;
  const element = () => Object.assign(new EventTarget(), {
    dataset: {}, value: "", options: [], hidden: false,
    closest(selector) { return selector === ".card" ? this.card || null : null; },
    focus() { active = this; }, scrollIntoView() {}, select() { this.selected = true; },
  });
  const byId = new Map();
  function getElementById(id) {
    if (!byId.has(id)) byId.set(id, element());
    return byId.get(id);
  }
  const cards = resources.map(({ title, category = "", description = "", domain = "", footer = "", href }, i) => {
    const link = Object.assign(element(), { textContent: title, href: href || `https://example.test/${i}` });
    const text = textContent => ({ textContent });
    const fields = [
      [".category", text(category)], ["a", link], ["p", text(description)],
      [".resource-domain", text(domain)], ["a", { textContent: footer, href: link.href }],
    ];
    const card = Object.assign(element(), {
      link, dataset: { category },
      // The generated HTML has no whitespace between sibling elements.
      textContent: title.slice(0, 1).toUpperCase() + fields.map(([, field]) => field.textContent).join(""),
      querySelectorAll(selector) {
        const tags = selector.split(",").map(s => s.trim());
        return fields.filter(([tag]) => tags.includes(tag)).map(([, node]) => node);
      },
      querySelector: selector => selector === "h3 a" ? link : null,
    });
    link.card = card;
    return card;
  });
  const grid = getElementById("grid");
  grid.querySelectorAll = () => cards;
  const document = Object.assign(new EventTarget(), {
    getElementById, querySelectorAll: () => [], querySelector: () => getElementById("filters"),
  });
  Object.defineProperty(document, "activeElement", { get: () => active || null });
  const location = new URL(address);
  const write = (_, __, url) => writeAddress(location, url);
  const history = { pushState: write, replaceState: write };
  const window = new EventTarget();
  runInNewContext(readFileSync(join(__dirname, "../docs/js/app.js"), "utf8"),
    { document, window, location, history, URL, URLSearchParams, navigator: { clipboard } });

  const click = id => getElementById(id).dispatchEvent(new Event("click"));
  return { getElementById, click, location, cards, window, active: () => active };
}

test("paging takes focus to the first matching resource on the new page", () => {
  const { getElementById, click, location, cards, active } = loadCatalog();
  const query = getElementById("q");
  query.focus();
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  assert.equal(active(), query, "typing should retain focus");
  click("page-next");
  assert.equal(location.searchParams.get("page"), "2");
  assert.equal(cards[25].hidden, false);
  assert.ok(active() === cards[25].link, "Next should focus the 13th matching resource");
  click("page-prev");
  assert.equal(location.searchParams.has("page"), false);
  assert.equal(cards[1].hidden, false);
  assert.ok(active() === cards[1].link, "Previous should focus the first matching resource");
});

function deferredClipboard() {
  const calls = [];
  return { calls, writeText: url => new Promise((resolve, reject) => calls.push({ url, resolve, reject })) };
}

for (const settle of ["resolve", "reject"]) {
  test(`a late clipboard ${settle} leaves a newly filtered view alone`, async () => {
    const clipboard = deferredClipboard();
    const { getElementById, click, active } = loadCatalog(clipboard);
    click("share");
    assert.equal(clipboard.calls[0].url, "https://example.test/catalog#resources");
    const query = getElementById("q");
    query.focus();
    query.value = "needle";
    query.dispatchEvent(new Event("input"));
    clipboard.calls[0][settle]();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(getElementById("share-status").textContent, "");
    assert.equal(getElementById("share-url").hidden, true);
    assert.equal(active(), query);
  });
}

test("only the latest share attempt can display its fallback", async () => {
  const clipboard = deferredClipboard();
  const { getElementById, click, active } = loadCatalog(clipboard);
  click("share");
  click("share");
  clipboard.calls[1].reject();
  await new Promise(resolve => setImmediate(resolve));
  const input = getElementById("share-url");
  const status = getElementById("share-status");
  assert.equal(input.hidden, false);
  assert.equal(input.value, clipboard.calls[1].url);
  assert.equal(active(), input);
  assert.equal(input.selected, true);
  const manualMessage = status.textContent;
  clipboard.calls[0].resolve();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(status.textContent, manualMessage, "older success must not replace the manual-copy prompt");
  click("share");
  clipboard.calls[2].resolve();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(input.hidden, true, "a successful retry dismisses the manual-copy input");
  assert.match(status.textContent, /已复制/);
});

test("when history is throttled, paging works and Share copies the visible filters", async () => {
  let blocked = true;
  const clipboard = deferredClipboard();
  const address = "https://example.test/catalog?ref=guide&view=list#top";
  const { getElementById, click, cards, active, location } = loadCatalog(clipboard, {
    address,
    writeAddress(location, url) {
      if (blocked) throw new DOMException("History write rate limited", "SecurityError");
      location.href = url;
    },
  });
  const query = getElementById("q");
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  click("page-next");
  assert.equal(location.href, address, "the browser declined the address change");
  assert.equal(getElementById("page-status").textContent, "2 / 2");
  assert.equal(cards[25].hidden, false);
  assert.equal(active(), cards[25].link, "a rejected push must not interrupt paging");
  click("share");
  const shared = new URL(clipboard.calls[0].url);
  assert.deepEqual(Object.fromEntries(shared.searchParams),
    { ref: "guide", view: "list", q: "needle", page: "2" });
  assert.equal(shared.hash, "#resources");
  const restored = loadCatalog(undefined, { address: shared.href });
  assert.equal(restored.getElementById("q").value, "needle");
  assert.equal(restored.getElementById("grid").dataset.view, "list");
  assert.deepEqual(restored.cards.map(c => c.hidden), cards.map(c => c.hidden));
  clipboard.calls[0].resolve();
  await new Promise(resolve => setImmediate(resolve));
  blocked = false;
  click("page-prev");
  assert.equal(location.searchParams.get("q"), "needle", "resume syncing when writes succeed");
  assert.equal(location.searchParams.has("page"), false);
});

test("manual sharing uses the clamped page even when the address silently stays stale", async () => {
  const clipboard = deferredClipboard();
  const { getElementById, click } = loadCatalog(clipboard, {
    address: "https://example.test/catalog?category=retired&page=99#top",
    writeAddress() {},
  });
  assert.equal(getElementById("page-status").textContent, "3 / 3");
  click("share");
  clipboard.calls[0].reject();
  await new Promise(resolve => setImmediate(resolve));
  const field = getElementById("share-url");
  assert.equal(field.hidden, false);
  assert.equal(field.value, "https://example.test/catalog?page=3#resources");
});

test("catalog search matches separate fields without inventing terms at their boundaries", () => {
  const { cards, getElementById } = loadCatalog(undefined, { resources: [
    { title: "Jev Go", category: "SDK 与客户端", description: "Go client" },
    { title: "Ticket", category: "路由", description: "Sort local logs" },
    { title: "Script adapter", description: "Use JS", domain: "tools.test", footer: "教程", href: "https://tools.test/typed" },
  ] });
  const query = getElementById("q");
  const search = value => {
    query.value = value;
    query.dispatchEvent(new Event("input"));
    return cards.flatMap((card, i) => card.hidden ? [] : [i]);
  };
  assert.deepEqual(search("js"), [2], "the decorative J followed by the SDK badge is not JavaScript");
  assert.deepEqual(search("ts"), [], "the end of Ticket and the beginning of Sort are separate fields");
  assert.deepEqual(search("ＳＤＫ Go"), [0], "independent terms can still match different fields");
  assert.deepEqual(search("教程 /typed"), [2], "a visible link label and its URL remain searchable");
});

test("printing includes all matching pages and returning preserves the screen page", () => {
  const { getElementById, click, cards, window, active, location } = loadCatalog();
  const query = getElementById("q");
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  click("page-next");
  const shown = () => cards.flatMap((card, i) => card.hidden ? [] : [i]);
  assert.deepEqual(shown(), [25, 27, 29]);
  const address = location.href;
  const focus = active();

  for (let attempt = 0; attempt < 2; attempt++) { // Printing or canceling can be repeated.
    window.dispatchEvent(new Event("beforeprint"));
    assert.deepEqual(shown(), Array.from({ length: 15 }, (_, i) => 2 * i + 1));
    window.dispatchEvent(new Event("afterprint"));
    assert.deepEqual(shown(), [25, 27, 29]);
    assert.equal(getElementById("page-status").textContent, "2 / 2");
    assert.equal(location.href, address);
    assert.equal(active(), focus);
  }
});

test("printing the full directory or an empty result keeps the correct resource set", () => {
  const { getElementById, cards, window } = loadCatalog();
  const count = () => cards.filter(card => !card.hidden).length;
  assert.equal(count(), 12);
  window.dispatchEvent(new Event("beforeprint"));
  assert.equal(count(), 30);
  window.dispatchEvent(new Event("afterprint"));
  assert.equal(count(), 12);
  const query = getElementById("q");
  query.value = "no matches";
  query.dispatchEvent(new Event("input"));
  window.dispatchEvent(new Event("beforeprint"));
  assert.equal(count(), 0);
  window.dispatchEvent(new Event("afterprint"));
  assert.equal(count(), 0);
});

test("print respects category and query together", () => {
  const resources = Array.from({ length: 30 }, (_, i) => ({
    title: i < 25 ? "guide" : "other", category: i < 17 || i >= 25 ? "lists" : "research",
  }));
  const { getElementById, cards, window, click } = loadCatalog(undefined, { resources });
  const query = getElementById("q");
  query.value = "guide";
  query.dispatchEvent(new Event("input"));
  const category = getElementById("category");
  category.value = "lists";
  category.dispatchEvent(new Event("change"));
  click("page-next");
  const shown = () => cards.flatMap((card, i) => card.hidden ? [] : [i]);
  assert.deepEqual(shown(), [12, 13, 14, 15, 16]);
  window.dispatchEvent(new Event("beforeprint"));
  assert.deepEqual(shown(), Array.from({ length: 17 }, (_, i) => i));
  window.dispatchEvent(new Event("afterprint"));
  assert.deepEqual(shown(), [12, 13, 14, 15, 16]);
});

test("history restores a visible focus target only when the focused card vanishes", () => {
  const { getElementById, click, location, cards, window, active } = loadCatalog();
  const go = search => {
    location.search = search;
    window.dispatchEvent(new Event("popstate"));
  };
  click("page-next");
  assert.equal(active(), cards[12].link);
  go("");
  assert.equal(cards[12].hidden, true);
  assert.ok(active() === cards[0].link, "Back should focus the first visible result");
  go("?page=2");
  assert.equal(active(), cards[12].link);
  cards[14].link.focus();
  go("?page=2&view=list");
  assert.equal(active(), cards[14].link);
  go("?q=unmatched");
  assert.equal(active(), getElementById("q"));
  go("?page=2");
  assert.equal(active(), getElementById("q"));
});
