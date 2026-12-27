// Exercise the shipped catalog script with synthetic cards and no browser dependencies.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");

function loadCatalog(clipboard) {
  let active;
  const element = () => Object.assign(new EventTarget(), {
    dataset: {}, value: "", options: [], hidden: false,
    focus() { active = this; }, scrollIntoView() {}, select() { this.selected = true; },
  });
  const byId = new Map();
  function getElementById(id) {
    if (!byId.has(id)) byId.set(id, element());
    return byId.get(id);
  }
  const cards = Array.from({ length: 30 }, (_, i) => {
    const link = Object.assign(element(), { href: `https://example.test/${i}` });
    return Object.assign(element(), {
      link, textContent: i % 2 ? "needle" : "other",
      querySelectorAll: () => [link],
      querySelector: selector => selector === "h3 a" ? link : null,
    });
  });
  const grid = getElementById("grid");
  grid.querySelectorAll = () => cards;
  const document = Object.assign(new EventTarget(), {
    getElementById, querySelectorAll: () => [], querySelector: () => getElementById("filters"),
  });
  const location = new URL("https://example.test/catalog");
  const history = { pushState: (_, __, url) => { location.href = url; },
                    replaceState: (_, __, url) => { location.href = url; } };
  runInNewContext(readFileSync(join(__dirname, "../docs/js/app.js"), "utf8"),
    { document, window: new EventTarget(), location, history, URL, URLSearchParams, navigator: { clipboard } });

  const click = id => getElementById(id).dispatchEvent(new Event("click"));
  return { getElementById, click, location, cards, active: () => active };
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
