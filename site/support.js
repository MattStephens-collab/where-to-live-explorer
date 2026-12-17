// Where-to-Live Explorer: optional support links (tip jar, email list, labeled paid links).
//
// Everything here is OFF until support.json is filled in (see docs/REVENUE.md):
//   tips_url / newsletter_url / product_url -> a line in the footer and on the About page
//   city_links (enabled: true)  -> a "Moving to <city>?" box at the bottom of a city's sheet
// Paid links always show the disclosure line, use rel="sponsored", and are added after the
// numbers, so they can never change what a city shows or where it ranks.
//
// In a link URL, {city}, {state}, {job} are replaced with URL-encoded values for the city open.

(function () {
  const here = document.currentScript?.src || location.href;
  const configURL = new URL("support.json", here).href;
  let config = null;
  const ready = fetch(configURL, { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : null))
    .then((c) => { config = c; return c; })
    .catch(() => null);

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const isURL = (u) => typeof u === "string" && /^https:\/\/[^\s"'<>]+$/.test(u);
  const fill = (text, vars, encode) => String(text || "").replace(/\{(city|state|job)\}/g, (_, k) => (encode ? encodeURIComponent(vars[k] || "") : vars[k] || ""));
  const track = (name, props) => { if (typeof window.track === "function") window.track(name, props); };

  // Footer / About page: tip jar and email list, each only when its URL is set.
  function renderSupportLinks(el, c) {
    if (!el || !c) return;
    const items = [];
    if (isURL(c.newsletter_url)) items.push(`<a href="${esc(c.newsletter_url)}" target="_blank" rel="noopener" data-support="newsletter">${esc(c.newsletter_label || "Get updates by email")}</a>`);
    if (isURL(c.product_url)) items.push(`<a href="${esc(c.product_url)}" target="_blank" rel="noopener" data-support="product">${esc(c.product_label || "Spreadsheet version")}</a>`);
    if (isURL(c.tips_url)) items.push(`<a href="${esc(c.tips_url)}" target="_blank" rel="noopener" data-support="tips">${esc(c.tips_label || "Support this site")}</a>`);
    el.innerHTML = items.join(" · ");
    el.hidden = items.length === 0;
    el.querySelectorAll("[data-support]").forEach((a) => a.addEventListener("click", () => track("support_click", { kind: a.dataset.support })));
  }

  // City sheet: enabled paid links for this city, with the disclosure. Empty when none are on.
  function renderCityLinks(el, vars) {
    if (!el) return;
    const links = (config?.city_links || []).filter((l) => l.enabled === true && isURL(l.url));
    if (!links.length) { el.innerHTML = ""; el.hidden = true; return; }
    const heading = fill(links[0].heading || "Moving to {city}?", vars, false);
    el.innerHTML = `<h4>${esc(heading)}</h4>
      <ul class="partner-links">${links.map((l) => `<li><a href="${esc(fill(l.url, vars, true))}" target="_blank" rel="sponsored noopener nofollow" data-partner="${esc(l.id)}">${esc(fill(l.label, vars, false))}</a></li>`).join("")}</ul>
      <p class="hint partner-disclosure">${esc(config.disclosure || "Paid links: this site may earn a commission.")}</p>`;
    el.hidden = false;
    el.querySelectorAll("[data-partner]").forEach((a) => a.addEventListener("click", () => track("partner_click", { partner: a.dataset.partner, city: vars.city })));
  }

  window.WTLSupport = {
    ready,
    cityLinks(el, vars) { ready.then(() => renderCityLinks(el, vars)); },
  };
  ready.then((c) => document.querySelectorAll("[data-support-links]").forEach((el) => renderSupportLinks(el, c)));
})();
