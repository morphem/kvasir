/* The page's shell: storage, the light and dark faces, and the changelog dialog. */

import { $, escapeHtml, reducedMotion } from "./dom.js";
import { CHARTS, whereLabel } from "./navigation.js";

/* View settings, not a user account: they live in localStorage and survive every reload. */
export function stored(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function store(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private browsing: the switch still works, it just forgets between visits */
  }
}

/* ---------- light and dark ----------

   The brand's own switch (blinkneuron.eu): the stored choice wins, otherwise the system
   setting does, and the button offers the other one — a moon on the light face, a sun on the
   dark. The stylesheet does the painting; this only records the choice and keeps the button's
   label and the browser's theme colour honest. The button stays hidden without JavaScript,
   where it could do nothing. The classic script in <head> applied the stored face before the
   first paint; this module only takes over from it. */
const THEME_KEY = "bn.theme";

export function initTheme() {
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)");
  const button = $("#theme");
  const valid = (value) => value === "dark" || value === "light" ? value : null;
  let override = valid(stored(THEME_KEY));
  const systemTheme = () => prefersDark.matches ? "dark" : "light";
  const activeTheme = () => override ?? systemTheme();
  const paint = () => {
    const theme = activeTheme();
    if (override) document.documentElement.dataset.theme = override;
    else delete document.documentElement.dataset.theme;
    button.dataset.effective = theme;
    button.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    button.title = button.getAttribute("aria-label");
    $('meta[name="theme-color"]').content = theme === "dark" ? "#0b0e14" : "#fbfbfd";
    $('meta[name="color-scheme"]').content = override ?? "dark light";
    button.hidden = false;
  };
  button.addEventListener("click", () => {
    const next = activeTheme() === "dark" ? "light" : "dark";
    const apply = () => {
      override = next === systemTheme() ? null : next;
      try {
        if (override) localStorage.setItem(THEME_KEY, override);
        else localStorage.removeItem(THEME_KEY);
      } catch { /* The in-memory choice still applies to this page. */ }
      paint();
    };
    if (document.startViewTransition && !reducedMotion()) document.startViewTransition(apply);
    else apply();
  });
  prefersDark.addEventListener("change", paint);
  window.addEventListener("storage", (event) => {
    if (event.key !== THEME_KEY && event.key !== null) return;
    override = valid(event.newValue);
    paint();
  });
  paint();
}

/* ---------- what's new, and the changelog ----------

   The changelog is data (kvasir/changelog.py, served at /api/changelog) and its newest entry
   is the app's version. The browser remembers the last version it showed — in localStorage,
   no cookie, nothing sent anywhere — and a returning visitor who has not seen the current one
   gets "What's new since your last visit" once. A first visit is not a return: it records the
   version silently, because everything on the page is new to them anyway. */
const SEEN_KEY = "kvasir.seen";
const UNKNOWN_SINCE_DAYS = 14;

let news = null;
let returning = false;
let go = () => {};

function newsEntry(entry, open) {
  const items = entry.items
    .map((item) => {
      const button = item.where
        ? `<button class="text-link go" type="button" data-panel="${escapeHtml(item.where.panel)}"
             data-map="${escapeHtml(item.where.map || "")}">${escapeHtml(whereLabel(item.where))}</button>`
        : "";
      return `<li>${escapeHtml(item.text)}${button ? `<br>${button}` : ""}</li>`;
    })
    .join("");
  const date = new Date(entry.date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  return `<details class="news-entry" ${open ? "open" : ""}>
    <summary><span class="news-version">v${escapeHtml(entry.version)}</span>
      <b>${escapeHtml(entry.title)}</b><span class="dim news-date">${date}</span></summary>
    <ul>${items}</ul>
  </details>`;
}

function openNews(mode) {
  const dialog = $("#news");
  if (!news || !dialog) return;
  const entries = news.entries;
  let shown = entries;
  let kicker = `Version ${news.version}`;
  let title = "Changelog";
  if (mode === "since") {
    const seen = stored(SEEN_KEY);
    const at = entries.findIndex((e) => e.version === seen);
    if (at > 0) {
      shown = entries.slice(0, at);
      kicker = `Since your last visit · v${seen} → v${news.version}`;
    } else {
      const newest = new Date(entries[0].date).getTime();
      shown = entries.filter((e) => newest - new Date(e.date).getTime() <= UNKNOWN_SINCE_DAYS * 86400000);
      kicker = `The last two weeks · now v${news.version}`;
    }
    title = "What's new";
  }
  $("#news-kicker").textContent = kicker;
  $("#news-title").textContent = title;
  $("#news-body").innerHTML = shown.map((entry, i) => newsEntry(entry, mode === "since" || i === 0)).join("");
  $("#news-all").hidden = mode !== "since" || shown.length === entries.length;
  if (!dialog.open) dialog.showModal();
}

/* `returningKeys`: any stored setting means the visitor has been here before. Read before
   the first render, since rendering stores the open tab. `onGo` opens a "show me" target. */
export function initNews({ returningKeys, onGo }) {
  returning = [SEEN_KEY, ...returningKeys].some((key) => stored(key) !== null);
  go = onGo;
  const dialog = $("#news");
  // Whichever way it closes — the button, Esc, the ×, a click on the backdrop — the current
  // version counts as seen.
  dialog.addEventListener("close", () => {
    if (news) store(SEEN_KEY, news.version);
  });
  dialog.addEventListener("click", (event) => {
    if (event.target === event.currentTarget) event.currentTarget.close();
  });
  $("#news-body").addEventListener("click", (event) => {
    const button = event.target.closest(".go");
    if (!button) return;
    dialog.close();
    go({ panel: button.dataset.panel, map: CHARTS[button.dataset.map] ? button.dataset.map : null });
  });
  $("#news-close").addEventListener("click", () => dialog.close());
  $("#news-ok").addEventListener("click", () => dialog.close());
  $("#news-all").addEventListener("click", () => openNews("all"));
  $("#version-link").addEventListener("click", () => openNews("all"));
  $("#changelog-link").addEventListener("click", () => openNews("all"));
}

export async function loadNews() {
  try {
    const response = await fetch("/api/changelog", { cache: "no-store" });
    news = await response.json();
  } catch {
    return; // the page works without it; the button simply stays hidden
  }
  const button = $("#version-link");
  button.textContent = `v${news.version} · What's new`;
  button.hidden = false;
  const seen = stored(SEEN_KEY);
  if (seen === news.version) return;
  if (!returning) {
    store(SEEN_KEY, news.version);
    return;
  }
  openNews("since");
}

export function initGloss() {
  const trigger = $(".gloss-mark");
  const card = $("#kvasir-myth");
  const show = () => { card.hidden = false; };
  const hide = () => { card.hidden = true; };
  trigger.addEventListener("focus", show);
  trigger.addEventListener("click", show);
  trigger.addEventListener("pointerenter", show);
  trigger.addEventListener("blur", hide);
  trigger.parentElement.addEventListener("pointerleave", () => {
    if (document.activeElement !== trigger) hide();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") hide();
  });
}
