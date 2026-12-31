// Exercise the shipped catalog script with synthetic cards and no browser dependencies.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");

function loadCatalog(clipboard, {
  address = "https://example.test/catalog",
  canonical = "https://majiayu000.github.io/awesome-jev/",
  writeAddress = (location, url) => { location.href = url; },
  resources = Array.from({ length: 30 }, (_, i) => ({ title: i % 2 ? "needle" : "other" })),
} = {}) {
  let active;
  const element = () => Object.assign(new EventTarget(), {
    dataset: {}, value: "", options: [], hidden: false,
    closest(selector) {
      if (selector === "[hidden]") return this.hidden ? this : (this.parentElement || this.card)?.closest(selector) || null;
      return selector === ".card" ? this.card || null : null;
    },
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
    getElementById, querySelectorAll: () => [],
    querySelector(selector) {
      if (selector === 'link[rel="canonical"]') return canonical === null ? null : { href: canonical };
      return getElementById("filters");
    },
  });
  Object.defineProperty(document, "activeElement", { get: () => active || null });
  const location = new URL(address);
  const write = mode => (_, __, url) => writeAddress(location, url, mode);
  const history = { pushState: write("push"), replaceState: write("replace") };
  const window = new EventTarget();
  runInNewContext(readFileSync(join(__dirname, "../docs/js/app.js"), "utf8"),
    { document, window, location, history, URL, URLSearchParams, navigator: { clipboard } });

  const click = id => getElementById(id).dispatchEvent(new Event("click"));
  const keydown = (target, { alreadyPrevented = false, ...keys } = {}) => {
    const event = Object.assign(new Event("keydown", { cancelable: true }), { key: "/", ...keys });
    Object.defineProperty(event, "target", { value: target });
    if (alreadyPrevented) event.preventDefault();
    document.dispatchEvent(event);
    return event.defaultPrevented;
  };
  return { getElementById, click, keydown, location, cards, window, active: () => active };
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

for (const fallback of [false, true]) {
  test(`local file ${fallback ? "manual" : "clipboard"} sharing produces a public URL`, async () => {
    const clipboard = deferredClipboard();
    const address = "file:///catalog-owner/private-work/awesome-jev/docs/index.html?ref=offline&view=list";
    const canonical = "https://majiayu000.github.io/awesome-jev/";
    const resources = Array.from({ length: 30 }, (_, i) => ({ title: i % 2 ? "needle" : "other", category: "lists" }));
    const { getElementById, click, location } = loadCatalog(clipboard, {
      address, canonical: canonical + "?ref=canonical#top", resources,
    });
    const query = getElementById("q");
    query.value = "needle";
    query.dispatchEvent(new Event("input"));
    const category = getElementById("category");
    category.value = "lists";
    category.dispatchEvent(new Event("change"));
    click("page-next");
    click("share");
    const copied = clipboard.calls[0].url;
    if (fallback) clipboard.calls[0].reject();
    else clipboard.calls[0].resolve();
    await new Promise(resolve => setImmediate(resolve));
    const field = getElementById("share-url");
    const shared = new URL(fallback ? field.value : copied);
    assert.equal(location.protocol, "file:", "history stays local");
    assert.equal(location.searchParams.get("ref"), "offline");
    assert.equal(shared.origin + shared.pathname, canonical);
    assert.deepEqual(Object.fromEntries(shared.searchParams), { q: "needle", category: "lists", page: "2", view: "list" });
    assert.equal(shared.hash, "#resources");
    assert.equal(field.hidden, !fallback);
    if (fallback) assert.equal(field.value, copied, "manual copy uses the same safe destination");
  });
}

test("a missing or unusable local canonical never offers the private file path", () => {
  for (const canonical of [null, "", "relative", "file:///private/catalog/index.html", "http://example.test/", "https://", "https://user:secret@example.test/"]) {
    const clipboard = deferredClipboard();
    const { getElementById, click } = loadCatalog(clipboard, {
      address: "file:///catalog-owner/private-work/awesome-jev/docs/index.html",
      canonical,
    });
    click("share");
    assert.equal(clipboard.calls.length, 0, String(canonical));
    assert.equal(getElementById("share-url").hidden, true);
    assert.equal(getElementById("share-url").value, "");
    assert.equal(getElementById("share-status").textContent, "无法生成可分享的公开目录链接。");
  }
});

test("online sharing keeps the live address, even if canonical is unavailable", async () => {
  const clipboard = deferredClipboard();
  const { getElementById, click } = loadCatalog(clipboard, {
    address: "https://mirror.example.test/catalog?ref=guide&view=list", canonical: null,
  });
  const query = getElementById("q");
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  click("page-next");
  click("share");
  const shared = new URL(clipboard.calls[0].url);
  assert.equal(shared.origin + shared.pathname, "https://mirror.example.test/catalog");
  assert.deepEqual(Object.fromEntries(shared.searchParams), { ref: "guide", view: "list", q: "needle", page: "2" });
  assert.equal(shared.hash, "#resources");
  clipboard.calls[0].resolve();
  await new Promise(resolve => setImmediate(resolve));
});

test("IME drafts and cancellation keep the current page until a different query commits", () => {
  const resources = Array.from({ length: 30 }, (_, i) => ({ title: i < 18 ? "路由" : "日志" }));
  const { getElementById, location, cards } = loadCatalog(undefined, {
    address: "https://example.test/catalog?page=2", resources,
  });
  const query = getElementById("q");
  const input = (value, isComposing) => {
    query.value = value;
    query.dispatchEvent(Object.assign(new Event("input"), { isComposing }));
  };
  const page = () => getElementById("page-status").textContent;
  const shown = () => cards.flatMap((card, i) => card.hidden ? [] : [i]);
  const before = shown();
  const address = location.href;
  input("lu", true);
  assert.equal(page(), "2 / 3", "an uncommitted reading must not replace the results");
  assert.deepEqual(shown(), before);
  assert.equal(location.href, address);
  query.value = "";
  query.dispatchEvent(new Event("compositionend")); // canceled: original text restored
  input("", false);
  assert.equal(page(), "2 / 3");
  assert.deepEqual(shown(), before);
  assert.equal(location.href, address);

  input("lu", true);
  query.value = "路由";
  query.dispatchEvent(new Event("compositionend")); // commit without another input
  assert.equal(page(), "1 / 2");
  assert.equal(location.searchParams.get("q"), "路由");
  assert.equal(getElementById("status").textContent, "找到 18 个结果");
  input("日志", false); // ordinary input still works
  assert.equal(page(), "1 / 1");
  assert.deepEqual(shown(), Array.from({ length: 12 }, (_, i) => i + 18));
});

test("search shortcut requires Control+/ and preserves other keyboard input", () => {
  const { getElementById, cards, keydown, active } = loadCatalog();
  const link = cards[0].link;
  const query = getElementById("q");

  for (const target of [link, getElementById("page-next")]) {
    target.focus();
    assert.equal(keydown(target), false, "ordinary slash remains available");
    assert.equal(active(), target);
  }
  for (const keys of [
    { ctrlKey: true, metaKey: true }, { ctrlKey: true, altKey: true },
    { ctrlKey: true, shiftKey: true }, { metaKey: true }, { altKey: true },
    { ctrlKey: true, key: "?" }, { ctrlKey: true, isComposing: true },
    { ctrlKey: true, keyCode: 229 },
  ]) {
    link.focus();
    assert.equal(keydown(link, keys), false);
    assert.equal(active(), link);
  }
  link.focus();
  assert.equal(keydown(link, { ctrlKey: true, alreadyPrevented: true }), true);
  assert.equal(active(), link, "do not steal an already-handled shortcut");
  for (const tag of ["input", "textarea", "select", "[contenteditable]"]) {
    const editor = getElementById(tag);
    editor.closest = selector => selector.split(", ").includes(tag) ? editor : null;
    editor.focus();
    assert.equal(keydown(editor, { ctrlKey: true }), false);
    assert.equal(active(), editor);
  }

  link.focus();
  assert.equal(keydown(link, { ctrlKey: true }), true);
  assert.equal(active(), query, "explicit Control+/ focuses the catalog search");
});

test("documented HTTP preview shares the canonical page and the displayed filters", async () => {
  const canonical = "https://majiayu000.github.io/awesome-jev/categories/official.html";
  for (const host of ["localhost", "localhost.", "preview.localhost", "127.0.0.1", "127.0.0.2", "[::1]", "[0:0:0:0:0:0:0:1]", "0.0.0.0", "[::]",
    "[::ffff:127.0.0.1]", "[::ffff:7fff:ffff]"]) {
    for (const fallback of [false, true]) {
      const clipboard = deferredClipboard();
      const address = `http://${host}:8080/categories/official.html?ref=preview&view=list#top`;
      const { getElementById, click, location } = loadCatalog(clipboard, { address, canonical });
      const query = getElementById("q");
      query.value = "needle";
      query.dispatchEvent(new Event("input"));
      click("page-next");
      click("share");
      const expected = new URL(canonical);
      expected.search = "q=needle&page=2&view=list";
      expected.hash = "resources";
      assert.equal(clipboard.calls[0].url, expected.href, host);
      if (fallback) clipboard.calls[0].reject();
      else clipboard.calls[0].resolve();
      await new Promise(resolve => setImmediate(resolve));
      const field = getElementById("share-url");
      assert.equal(field.hidden, !fallback);
      if (fallback) assert.equal(field.value, expected.href);
      assert.equal(location.origin, new URL(address).origin, "preview history remains local");
    }
  }
});

test("preview rejects a local canonical and a public lookalike remains a mirror", () => {
  for (const canonical of [null, "https://localhost:8080/", "https://[::1]/", "https://0.0.0.0/", "https://[::]/",
    "https://[::ffff:127.0.0.1]/"]) {
    const clipboard = deferredClipboard();
    const { getElementById, click } = loadCatalog(clipboard, { address: "http://localhost:8080/", canonical });
    click("share");
    assert.equal(clipboard.calls.length, 0);
    assert.equal(getElementById("share-url").hidden, true);
    assert.equal(getElementById("share-status").textContent, "无法生成可分享的公开目录链接。");
  }
  for (const host of ["127.example.test", "localhost.example.test", "192.168.1.20", "[fd00::1]",
    "[::ffff:7eff:ffff]", "[::ffff:8000:0]", "[2001:db8::7f00:1]"]) {
    const clipboard = deferredClipboard();
    const { click } = loadCatalog(clipboard, { address: `https://${host}/catalog?ref=mirror`, canonical: null });
    click("share");
    assert.equal(clipboard.calls[0].url, `https://${host}/catalog?ref=mirror#resources`);
  }
});

test("submitting the hero search bookmarks the results section in one history entry", () => {
  for (const initial of ["", "#featured", "?q=needle#learn"]) {
    const writes = [];
    const { getElementById, location, cards, active } = loadCatalog(undefined, {
      address: "https://example.test/catalog" + initial,
      writeAddress(location, url, mode) { writes.push(mode); location.href = url; },
    });
    const submit = () => {
      getElementById("hero-q").value = "needle";
      const event = new Event("submit", { cancelable: true });
      getElementById("hero-search").dispatchEvent(event);
      assert.equal(event.defaultPrevented, true);
    };
    submit();
    assert.equal(location.hash, "#resources", "a fresh tab should land on results");
    assert.equal(location.searchParams.get("q"), "needle");
    assert.deepEqual(writes, ["push"], "Back should return to the pre-search address in one step");
    assert.equal(active(), getElementById("q"));
    const reopened = loadCatalog(undefined, { address: location.href });
    assert.deepEqual(reopened.cards.map(card => card.hidden), cards.map(card => card.hidden));
    submit();
    assert.deepEqual(writes, ["push"], "the same results address needs no duplicate entry");
  }
});

test("typing in the catalog preserves the existing fragment and unrelated parameters", () => {
  const { getElementById, location } = loadCatalog(undefined, {
    address: "https://example.test/catalog?ref=guide#featured",
  });
  const query = getElementById("q");
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  assert.equal(location.hash, "#featured");
  assert.equal(location.searchParams.get("ref"), "guide");
});

test("a delayed clipboard failure offers the manual URL without stealing focus", async () => {
  for (const target of ["search", "resource"]) {
    const clipboard = deferredClipboard();
    const { getElementById, cards, click, active } = loadCatalog(clipboard);
    getElementById("share").focus();
    click("share");
    const next = target === "search" ? getElementById("q") : cards[0].link;
    next.focus();
    clipboard.calls[0].reject();
    await new Promise(resolve => setImmediate(resolve));
    const field = getElementById("share-url");
    assert.equal(field.hidden, false);
    assert.equal(field.value, clipboard.calls[0].url);
    assert.match(getElementById("share-status").textContent, /手动复制/);
    assert.equal(active(), next);
    assert.ok(!field.selected);
  }
});

test("Back and Forward move focus off newly disabled or hidden controls", () => {
  const { getElementById, location, cards, window, active } = loadCatalog(undefined, {
    address: "https://example.test/catalog?page=2",
  });
  const go = search => {
    location.search = search;
    window.dispatchEvent(new Event("popstate"));
  };
  getElementById("page-prev").focus();
  go("");
  assert.equal(getElementById("page-prev").disabled, true);
  assert.ok(active() === cards[0].link, "Previous became disabled on page one");

  getElementById("page-next").focus();
  go("?q=absent");
  assert.ok(active() === getElementById("q"), "no results remain");
  const reset = getElementById("empty-reset");
  reset.parentElement = getElementById("empty");
  reset.focus();
  go("?page=2");
  assert.ok(active() === cards[12].link, "the empty-state control's parent is hidden");

  const next = getElementById("page-next");
  next.focus();
  go("?view=list");
  assert.ok(active() === next, "a still-usable focused control must keep focus");
});

test("history dismissing a focused manual-copy field returns focus to Share", async () => {
  const clipboard = deferredClipboard();
  const { getElementById, location, window, click, active } = loadCatalog(clipboard);
  getElementById("share").focus();
  click("share");
  clipboard.calls[0].reject();
  await new Promise(resolve => setImmediate(resolve));
  const field = getElementById("share-url");
  assert.ok(active() === field);
  location.search = "?page=2";
  window.dispatchEvent(new Event("popstate"));
  assert.equal(field.hidden, true);
  assert.ok(active() === getElementById("share"));
});

test("paging only writes visibility for cards entering or leaving the page", () => {
  const { cards, click, window } = loadCatalog();
  const writes = [];
  cards.forEach((card, index) => {
    let hidden = card.hidden;
    Object.defineProperty(card, "hidden", {
      get: () => hidden,
      set(value) { writes.push(index); hidden = value; },
    });
  });
  click("page-next");
  assert.deepEqual(writes, Array.from({ length: 24 }, (_, i) => i));
  writes.length = 0;
  click("page-next");
  assert.deepEqual(writes, Array.from({ length: 18 }, (_, i) => i + 12));
  writes.length = 0;
  window.dispatchEvent(new Event("popstate"));
  assert.deepEqual(writes, [], "restoring the same results should leave the cards alone");
});

test("sharing during an IME draft reopens the results currently on screen", async () => {
  for (const fallback of [false, true]) {
    const clipboard = deferredClipboard();
    const { getElementById, location, cards, click } = loadCatalog(clipboard, {
      address: "https://example.test/catalog?q=needle&page=2",
    });
    const query = getElementById("q");
    const address = location.href;
    const visible = cards.map(card => !card.hidden);
    query.value = "unfinished";
    query.dispatchEvent(Object.assign(new Event("input"), { isComposing: true }));
    click("share");
    const call = clipboard.calls[0];
    if (fallback) call.reject();
    else call.resolve();
    await new Promise(resolve => setImmediate(resolve));
    const shared = fallback ? getElementById("share-url").value : call.url;
    const reopened = loadCatalog(undefined, { address: shared });
    assert.deepEqual(reopened.cards.map(card => !card.hidden), visible);
    assert.equal(reopened.getElementById("page-status").textContent, "2 / 2");
    assert.equal(new URL(shared).searchParams.get("q"), "needle");
    assert.equal(query.value, "unfinished");
    assert.equal(location.href, address);
    query.dispatchEvent(new Event("compositionend"));
    click("share");
    assert.equal(new URL(clipboard.calls[1].url).searchParams.get("q"), "unfinished");
    clipboard.calls[1].resolve();
  }
});
