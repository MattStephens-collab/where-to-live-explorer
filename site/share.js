// Where-to-Live Explorer: share a city result as a link or a picture.
//
// Loaded after app.js, so it can use app.js's top-level helpers (ROWS, money, jobLabel, ...).
// The picture is drawn on a <canvas> in the browser, so no server is needed: the
// numbers on it are exactly the ones on screen, from the same government data.

const CARD_W = 1200, CARD_H = 630; // the size Facebook, LinkedIn, X and iMessage previews expect
const CARD_COLORS = { bg: "#ffffff", ink: "#191919", muted: "#5f5f5b", accent: "#257de0", grid: "#ececea",
  parts: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"] };
const FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

function shareText(r) {
  const left = r.left != null ? money(r.left / 12) : null;
  const who = state.pay === "mine" ? `A ${money(state.salary)} salary` : `Typical pay for ${jobLabel().toLowerCase()}`;
  if (left == null) return `${shortName(r.name)}: pay, rent and taxes for ${jobLabel()}`;
  const what = r.left < 0 ? `falls ${money(-r.left / 12)} a month short of` : `leaves about ${left} a month after`;
  return `${who} in ${shortName(r.name)} ${what} 2026 taxes and rent (${hhLabel()}).`;
}

// Breaks text into lines that fit `maxW` pixels.
function wrapLines(ctx, text, maxW) {
  const words = String(text).split(" "), lines = [];
  let line = "";
  for (const w of words) {
    const test = line ? line + " " + w : w;
    if (ctx.measureText(test).width > maxW && line) { lines.push(line); line = w; } else line = test;
  }
  if (line) lines.push(line);
  return lines;
}

function drawShareCard(r) {
  const c = document.createElement("canvas");
  c.width = CARD_W; c.height = CARD_H;
  const ctx = c.getContext("2d");
  const pad = 64, C = CARD_COLORS;

  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, CARD_W, CARD_H);
  ctx.fillStyle = C.accent; ctx.fillRect(0, 0, CARD_W, 10);

  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = C.muted; ctx.font = `600 26px ${FONT}`;
  ctx.fillText(`${jobLabel()} · ${hhLabel()}`.slice(0, 80), pad, 82);

  ctx.fillStyle = C.ink; ctx.font = `700 54px ${FONT}`;
  const nameLines = wrapLines(ctx, r.name, CARD_W - pad * 2).slice(0, 2);
  nameLines.forEach((l, i) => ctx.fillText(l, pad, 150 + i * 62));
  let y = 150 + (nameLines.length - 1) * 62;

  const monthly = r.left != null ? r.left / 12 : null;
  ctx.fillStyle = monthly != null && monthly < 0 ? "#c8332f" : C.ink;
  ctx.font = `800 104px ${FONT}`;
  y += 128;
  const big = monthly == null ? "—" : money(monthly);
  ctx.fillText(big, pad, y);
  const bigW = ctx.measureText(big).width;
  ctx.fillStyle = C.muted; ctx.font = `500 30px ${FONT}`;
  ctx.fillText("left each month", pad + bigW + 24, y - 44);
  ctx.fillText("after taxes & rent", pad + bigW + 24, y - 8);

  // Where the yearly pay goes: one stacked bar, 2px white gaps between parts.
  const t = r.tax, total = r.salary || 0;
  const parts = t ? [
    ["Federal tax", t.federal], ["State tax", t.state], ["City tax", t.local],
    ["Soc. Sec. & Medicare", t.payroll], ["Rent", r.rent_yearly], ["Left over", r.left],
  ].map((p, i) => [...p, C.parts[i]]).filter(([, v]) => v > 0) : [];
  const barY = y + 44, barH = 34, barW = CARD_W - pad * 2;
  if (parts.length && total > 0) {
    const sum = parts.reduce((s, [, v]) => s + v, 0);
    let x = pad;
    parts.forEach(([, v, col], i) => {
      const w = (v / Math.max(sum, total)) * barW;
      ctx.fillStyle = col;
      ctx.beginPath();
      const rL = i === 0 ? 8 : 0, rR = i === parts.length - 1 ? 8 : 0;
      ctx.roundRect ? ctx.roundRect(x, barY, Math.max(w - 2, 1), barH, [rL, rR, rR, rL]) : ctx.rect(x, barY, Math.max(w - 2, 1), barH);
      ctx.fill();
      x += w;
    });
    // Legend: swatch + name + yearly amount (text stays in ink, the swatch carries the color).
    ctx.font = `500 22px ${FONT}`;
    let lx = pad, ly = barY + barH + 40;
    for (const [n, v, col] of parts) {
      const label = `${n} ${moneyK(v)}`;
      const w = ctx.measureText(label).width + 44;
      if (lx + w > CARD_W - pad) { lx = pad; ly += 34; }
      ctx.fillStyle = col; ctx.fillRect(lx, ly - 16, 16, 16);
      ctx.fillStyle = C.ink; ctx.fillText(label, lx + 24, ly);
      lx += w;
    }
  }

  ctx.fillStyle = C.grid; ctx.fillRect(pad, CARD_H - 78, CARD_W - pad * 2, 2);
  ctx.fillStyle = C.muted; ctx.font = `500 22px ${FONT}`;
  ctx.fillText(`Pay ${money(total)}/yr · Data: BLS, HUD, Census, BEA · 2026 taxes`, pad, CARD_H - 38);
  ctx.fillStyle = C.accent; ctx.font = `700 22px ${FONT}`;
  const site = "Where-to-Live Explorer";
  ctx.fillText(site, CARD_W - pad - ctx.measureText(site).width, CARD_H - 38);
  return c;
}

function cardBlob(r) {
  return new Promise((res) => drawShareCard(r).toBlob((b) => res(b), "image/png"));
}
function cardFileName(r) {
  return `${shortName(r.name).toLowerCase().replace(/[^a-z0-9]+/g, "-")}-take-home.png`;
}

async function shareCity(code) {
  const r = ROWS.find((x) => x.cbsa_code === code);
  if (!r) return;
  const text = shareText(r), url = location.href;
  track("share", { city: shortName(r.name), how: navigator.share ? "native" : "copy" });
  if (navigator.share) {
    try {
      const blob = await cardBlob(r);
      const file = new File([blob], cardFileName(r), { type: "image/png" });
      // Phones that can share files get the picture too; the link always goes along.
      if (navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], text: text + " " + url });
      else await navigator.share({ text, url });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return; // the person closed the share menu
    }
  }
  navigator.clipboard?.writeText(`${text} ${url}`)
    .then(() => toast("Copied a summary and link"), () => toast("Copy the address bar to share"));
}

async function saveCityImage(code) {
  const r = ROWS.find((x) => x.cbsa_code === code);
  if (!r) return;
  track("save_image", { city: shortName(r.name) });
  const blob = await cardBlob(r);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = cardFileName(r);
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}

document.addEventListener("click", (e) => {
  const s = e.target.closest("[data-share]"); if (s) { shareCity(s.dataset.share); return; }
  const i = e.target.closest("[data-save-img]"); if (i) saveCityImage(i.dataset.saveImg);
});
