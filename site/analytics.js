// Where-to-Live Explorer: optional, privacy-friendly usage counts.
//
// Off by default. To turn it on, set the <meta name="wtl-analytics"> tag in index.html to one of:
//   goatcounter:YOURCODE      (free for non-commercial sites, no cookies; https://www.goatcounter.com)
//   plausible:yourdomain.com  (paid, no cookies; https://plausible.io)
// Neither sets cookies or collects personal data, so no cookie banner is needed.
//
// app.js and share.js call track("event", {details}) at key moments: a city opened, a city
// added to compare, a share, a view switched. With analytics off, track() does nothing.

(function () {
  const setting = document.querySelector('meta[name="wtl-analytics"]')?.content.trim() || "";
  const [kind, id] = setting.split(":");
  const debug = /[?&]debug\b/.test(location.search);
  const queue = [];
  let send = null;

  function load(src, attrs) {
    const s = document.createElement("script");
    s.async = true; s.src = src;
    for (const [k, v] of Object.entries(attrs)) s.setAttribute(k, v);
    document.head.append(s);
  }

  if (kind === "goatcounter" && /^[a-z0-9-]+$/i.test(id || "")) {
    load("https://gc.zgo.at/count.js", { "data-goatcounter": `https://${id}.goatcounter.com/count` });
    send = (name, props) => {
      if (!window.goatcounter?.count) return false;
      const detail = props ? Object.values(props).join(" · ") : "";
      window.goatcounter.count({ path: "event/" + name, title: detail, event: true });
      return true;
    };
  } else if (kind === "plausible" && id) {
    load("https://plausible.io/js/script.js", { "data-domain": id });
    send = (name, props) => {
      if (!window.plausible) return false;
      window.plausible(name, { props });
      return true;
    };
  }

  // Send anything that happened before the counter script finished loading.
  function flush() {
    while (queue.length && send && send(...queue[0])) queue.shift();
    if (queue.length) setTimeout(flush, 1000);
  }

  window.track = function (name, props) {
    if (debug) console.log("[track]", name, props || "");
    if (!send) return;
    queue.push([name, props]);
    flush();
  };
})();
