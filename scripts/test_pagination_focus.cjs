// Exercise the shipped catalog script with synthetic cards and no browser dependencies.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");

test("paging takes focus to the first matching resource on the new page", () => {
  let active;
  const element = () => Object.assign(new EventTarget(), {
    dataset: {}, value: "", options: [], hidden: false,
    focus() { active = this; }, scrollIntoView() {},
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
    { document, window: new EventTarget(), location, history, URL, URLSearchParams });

  const query = getElementById("q");
  query.focus();
  query.value = "needle";
  query.dispatchEvent(new Event("input"));
  assert.equal(active, query, "typing should retain focus");
  const click = id => getElementById(id).dispatchEvent(new Event("click"));
  click("page-next");
  assert.equal(location.searchParams.get("page"), "2");
  assert.equal(cards[25].hidden, false);
  assert.ok(active === cards[25].link, "Next should focus the 13th matching resource");
  click("page-prev");
  assert.equal(location.searchParams.has("page"), false);
  assert.equal(cards[1].hidden, false);
  assert.ok(active === cards[1].link, "Previous should focus the first matching resource");
});
