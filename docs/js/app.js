/* All resources and category links remain readable without JavaScript. */
(() => {
  "use strict";
  const query = document.getElementById("q");
  const heroQuery = document.getElementById("hero-q");
  const category = document.getElementById("category");
  const status = document.getElementById("status");
  const grid = document.getElementById("grid");
  const pagination = document.getElementById("pagination");
  const shareStatus = document.getElementById("share-status");
  const shareInput = document.getElementById("share-url");
  let shareVersion = 0;
  const pageSize = 12;
  let page = 1;
  const normalize = text => text.normalize("NFKC").toLowerCase();
  const entries = Array.from(grid.querySelectorAll(".card"), card => {
    // Separate displayed fields, but keep inline code inside a description intact.
    const parts = [];
    for (const field of card.querySelectorAll(".category, a, p, .resource-domain")) {
      parts.push(field.textContent);
      if (field.href) parts.push(field.href);
    }
    return { card, text: normalize(parts.join(" ")) };
  });
  const buttons = Array.from(document.querySelectorAll("#category-buttons button"));
  const views = Array.from(document.querySelectorAll("button[data-view]"));

  function catalogURL(base = location.href) {
    const url = new URL(base);
    for (const [key, value] of Object.entries({q: renderedQuery.trim(), category: category.value, page: page > 1 ? String(page) : "", view: grid.dataset.view === "list" ? "list" : ""})) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    return url;
  }

  function isPreviewHost(hostname) {
    const host = hostname.toLowerCase().replace(/\.$/, "");
    // URL serializes IPv4-mapped IPv6 tails as hexadecimal, even for dotted input.
    if (/^\[::ffff:7f[0-9a-f]{2}:[0-9a-f]{1,4}\]$/.test(host)) return true;
    return host === "localhost" || host.endsWith(".localhost") ||
      /^127\.\d+\.\d+\.\d+$/.test(host) || host === "[::1]" || host === "0.0.0.0" || host === "[::]";
  }

  function shareURL() {
    let base = location.href;
    if (location.protocol === "file:" || isPreviewHost(location.hostname)) {
      // Neither a file path nor a local preview server is reachable by the recipient.
      try {
        const canonical = new URL(document.querySelector('link[rel="canonical"]')?.href);
        if (canonical.protocol !== "https:" || canonical.username || canonical.password ||
            isPreviewHost(canonical.hostname)) return null;
        canonical.search = "";
        base = canonical;
      } catch {
        return null;
      }
    }
    const url = catalogURL(base);
    url.hash = "resources";
    return url;
  }

  function saveURL(mode = "replace") {
    const url = catalogURL();
    // The hero form moves the reader to the results section. Preserve that
    // destination when opening the address in a new tab or bookmark.
    if (mode === "push-results") url.hash = "resources";
    if (url.href === location.href) return;
    try {
      history[mode === "replace" ? "replaceState" : "pushState"](null, "", url);
    } catch (error) {
      // Browsers can rate-limit history writes. The catalog must still be usable.
      if (error.name !== "SecurityError") throw error;
    }
  }

  // A view change or another click supersedes feedback from a pending clipboard write.
  function resetShare() {
    shareStatus.textContent = "";
    shareInput.hidden = true;
    return ++shareVersion;
  }

  let currentMatches = [];
  let printing = false;
  function showResources() {
    const start = (page - 1) * pageSize;
    const shown = new Set(printing ? currentMatches : currentMatches.slice(start, start + pageSize));
    for (const entry of entries) {
      const hidden = !shown.has(entry);
      if (entry.card.hidden !== hidden) entry.card.hidden = hidden;
    }
  }
  // Print the full filtered set; closing or canceling preview restores the screen page.
  window.addEventListener("beforeprint", () => { printing = true; showResources(); });
  window.addEventListener("afterprint", () => { printing = false; showResources(); });

  let renderedQuery;
  function render(mode = "replace") {
    renderedQuery = query.value;
    const terms = normalize(query.value.trim()).split(/\s+/u).filter(Boolean);
    const matches = entries.filter(({ card, text }) =>
      (!category.value || card.dataset.category === category.value) && terms.every(term => text.includes(term))
    );
    const pages = Math.max(1, Math.ceil(matches.length / pageSize));
    page = Math.min(page, pages);
    currentMatches = matches;
    showResources();
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.category === category.value));
    for (const button of views) button.setAttribute("aria-pressed", String(button.dataset.view === grid.dataset.view));
    if (heroQuery) heroQuery.value = query.value;
    status.textContent = !matches.length ? "没有匹配结果" : terms.length ? `找到 ${matches.length} 个结果` : category.value ? category.selectedOptions[0].textContent : (grid.dataset.label || "全部资源");
    document.getElementById("empty").hidden = matches.length > 0;
    pagination.hidden = pages <= 1;
    document.getElementById("page-status").textContent = `${page} / ${pages}`;
    document.getElementById("page-prev").disabled = page === 1;
    document.getElementById("page-next").disabled = page === pages;
    resetShare();
    saveURL(mode);
    return matches[(page - 1) * pageSize]?.card;
  }

  function restoreURL() {
    const params = new URLSearchParams(location.search);
    query.value = params.get("q") || "";
    category.value = Array.from(category.options).some(option => option.value === params.get("category")) ? params.get("category") : "";
    const requestedPage = Number(params.get("page"));
    page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
    grid.dataset.view = params.get("view") === "list" ? "list" : "grid";
    return render();
  }
  function filter(mode = "replace") { page = 1; render(mode); }
  function reset() { query.value = ""; category.value = ""; filter("push"); }
  // IME drafts are not search requests; canceling one must retain the current page.
  function applyTypedQuery(event) {
    if (!event.isComposing && query.value !== renderedQuery) filter();
  }
  query.addEventListener("input", applyTypedQuery);
  query.addEventListener("compositionend", applyTypedQuery);
  document.getElementById("hero-search")?.addEventListener("submit", event => {
    event.preventDefault(); query.value = heroQuery.value; category.value = ""; filter("push-results");
    document.getElementById("resources").scrollIntoView({ block: "start" });
    query.focus({ preventScroll: true });
  });
  for (const button of views) button.addEventListener("click", () => {
    grid.dataset.view = button.dataset.view; render("push");
  });
  category.addEventListener("change", () => filter("push"));
  for (const button of buttons) button.addEventListener("click", () => {
    category.value = button.dataset.category; filter("push");
  });
  document.getElementById("reset").addEventListener("click", reset);
  document.getElementById("empty-reset").addEventListener("click", () => { reset(); query.focus(); });
  for (const [id, delta] of [["page-prev", -1], ["page-next", 1]]) {
    document.getElementById(id).addEventListener("click", () => {
      page += delta;
      // Continue reading at the first new result, without focusing the search input.
      render("push")?.querySelector("h3 a")?.focus();
    });
  }
  document.getElementById("share").addEventListener("click", async () => {
    const focusAtRequest = document.activeElement;
    const version = resetShare();
    const url = shareURL();
    if (!url) {
      shareStatus.textContent = "无法生成可分享的公开目录链接。";
      return;
    }
    try {
      await navigator.clipboard.writeText(url.href);
      if (version === shareVersion) shareStatus.textContent = "已复制当前筛选链接。";
    } catch {
      if (version !== shareVersion) return;
      shareInput.value = url.href; shareInput.hidden = false;
      // An asynchronous permission failure must not interrupt a reader who moved on.
      if (document.activeElement === focusAtRequest) {
        shareInput.focus(); shareInput.select();
      }
      shareStatus.textContent = "自动复制失败，请手动复制下方链接。";
    }
  });
  window.addEventListener("popstate", () => {
    // Rendering may hide or disable the focused control as well as a result.
    const previous = document.activeElement;
    const first = restoreURL();
    if (previous === shareInput && shareInput.hidden) document.getElementById("share").focus();
    else if (previous?.disabled || previous?.closest("[hidden]")) (first?.querySelector("h3 a") || query).focus();
  });
  // Keep ordinary character keys available for reading and the browser's Quick Find.
  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
    if (event.key === "/" && event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey &&
        !event.target.closest?.("input, textarea, select, [contenteditable]")) {
      event.preventDefault(); query.focus();
    }
  });
  for (const id of ["hero-search", "view-switch", "filters", "category-buttons", "share"]) {
    const element = document.getElementById(id);
    if (element) element.hidden = false;
  }
  restoreURL();
})();
