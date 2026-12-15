const site = "kvasir";
const product = "Kvasir";
const release = "2.28";
const actions = [
  ["click", "#tab-map", "tab_map"],
  ["click", "#tab-budget", "tab_budget"],
  ["click", "#tab-agents", "tab_agents"],
  ["click", "#tab-models", "tab_models"],
  ["click", "#tab-method", "tab_method"],
  ["click", "#history-fold:not([open]) > summary", "history_opened"],
];

// Optional product counts. This file runs only on pages with a choice control.
const box = document.querySelector("[data-usage]");
const key = "bn.usage.v1";
const lifetime = 180 * 86400000;
const origin = site === "landing" ? "https://blinkneuron.eu" : "https://" + site + ".blinkneuron.eu";
const endpoint = site === "landing" ? "https://kvasir.blinkneuron.eu/_usage?" : "/_usage?";

function readChoice() {
  try {
    const item = JSON.parse(localStorage.getItem(key));
    if (item && typeof item.allow === "boolean" && Number.isSafeInteger(item.until)
        && item.until > Date.now() && item.until <= Date.now() + lifetime) return item.allow;
  } catch { /* Storage can be disabled. */ }
  return null;
}

function init() {
  const footer = document.querySelector("footer.site-foot, footer.site-footer, .wrap > footer");
  // Keep the original position for expiry and give the keyboard a local focus target.
  const saved = document.createElement("div");
  saved.className = "bn-saved " + box.className;
  saved.setAttribute("role", "status");
  saved.tabIndex = -1;
  saved.hidden = true;
  box.before(saved);
  const wide = box.classList.contains("page-width");
  const panel = document.createElement("div");
  panel.className = "bn-choice";
  box.append(panel);
  const title = document.createElement("strong");
  const description = document.createElement("span");
  const copy = document.createElement("div");
  copy.append(title, description);
  copy.setAttribute("aria-live", "polite");
  const yes = document.createElement("button");
  const no = document.createElement("button");
  yes.type = no.type = "button";
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const policy = document.createElement("p");
  details.append(summary, policy);
  panel.append(copy, yes, no, details);

  let choice;
  let storageFailed = false;
  const seen = new Set();
  let elapsed = 0;
  let start = null;
  let timer;

  function send(event) {
    if (choice !== true || seen.has(event) || readChoice() !== true || location.origin !== origin) return;
    seen.add(event);
    const category = [site, box.dataset.usage, release, event].join(".");
    fetch(endpoint + category, {
      method: "POST", credentials: "omit", referrerPolicy: "origin", keepalive: true, redirect: "error",
    }).catch(() => {});
  }

  // Count milestones only while this tab is visible and has focus.
  function tick() {
    const now = performance.now();
    if (start !== null) elapsed += now - start;
    start = document.visibilityState === "visible" && document.hasFocus() ? now : null;
    for (const seconds of [15, 60, 180]) {
      if (elapsed >= seconds * 1000) send("focus_" + seconds);
    }
  }

  function measure(event) {
    if (event === "model_selected" && !seen.has(event)) {
      tick();
      send(elapsed < 15000 ? "first_under15" : elapsed < 60000 ? "first_15to60" : "first_over60");
    }
    send(event);
  }

  function action(e) {
    if (!e.isTrusted || !(e.target instanceof Element)) return;
    for (const [type, selector, name] of actions) {
      if (e.type === type && e.target.closest(selector)) measure(name);
    }
  }

  function render() {
    const pl = document.documentElement.lang === "pl";
    const on = choice === true;
    const decided = choice !== null;
    if (decided && footer && box.parentElement !== footer) {
      box.classList.remove("page-width");
      footer.append(box);
    } else if (!decided) {
      saved.hidden = true;
      if (footer && box.parentElement === footer) {
        box.classList.toggle("page-width", wide);
        saved.after(box);
      }
    }
    saved.textContent = pl ? "Wybór zapisany. Możesz go zmienić w stopce."
      : "Choice saved. You can change it in the footer.";
    title.textContent = decided
      ? (pl ? (on ? "Statystyki włączone" : "Statystyki wyłączone") : (on ? "Usage sharing on" : "Usage sharing off"))
      : (pl ? "Pomóż rozwijać BlinkNeuron" : "Help improve " + product);
    description.textContent = storageFailed
      ? (pl ? "Nie udało się zapisać wyboru. Pomiar w tej karcie jest wyłączony." : "Cannot save this choice. Sharing is off in this tab.")
      : decided ? "" : (pl ? "Udostępnisz statystyki użycia funkcji i czasu na stronie? To dobrowolne."
        : "Share feature use and time on this page? It’s optional.");
    yes.textContent = pl ? "Zezwól" : "Allow";
    no.textContent = on ? (pl ? "Wycofaj zgodę" : "Withdraw") : (pl ? "Nie, dziękuję" : "No thanks");
    yes.hidden = on;
    no.hidden = choice === false;
    summary.textContent = pl ? "Prywatność" : "Privacy";
    policy.textContent = pl
      ? "Krzysztof Prawdzik (krzysztof [at] blinkneuron.eu) wykorzystuje te dane do ulepszania strony. Po zgodzie serwer BlinkNeuron w domenie Kvasira liczy otwarcia stron, użycie funkcji i progi czasu aktywnej karty (15, 60 i 180 s) według dnia, sekcji i wersji. Bez identyfikatorów, treści, nagrań ani IP w statystykach. Serwery, w tym GitHub Pages, obsługują IP przy połączeniu. Liczniki dzienne przechowujemy do 365 dni. Wybór zapisujemy lokalnie na 180 dni tylko dla tej witryny. Możesz go tu zmienić w dowolnej chwili. Wycofanie zatrzymuje dalszy pomiar i nie zmienia wcześniejszych sum. W sprawie swoich praw napisz do mnie. Możesz złożyć skargę do Prezesa UODO."
      : "Krzysztof Prawdzik (krzysztof [at] blinkneuron.eu) uses these counts to improve " + product
      + ". With your consent, BlinkNeuron counts page opens, feature use and focused time milestones (15, 60 and 180 seconds)"
      + (site === "kvasir" ? " and a time range for the first model selection" : "")
      + " by day, page type and release. No identifiers, input values, recordings or IP addresses in the counts. "
      + (site === "landing" ? "GitHub Pages serves this site. Kvasir receives the counts. " : "We count ordinary page and service requests separately, regardless of this choice. ")
      + "Servers handle IP addresses to connect. We keep daily usage counts for up to 365 days. This site remembers your choice locally for 180 days. Change it here at any time. Withdrawal stops future sharing and leaves earlier totals intact. Contact me about your rights. You can complain to the Polish data protection authority (UODO).";
    box.hidden = false;
  }

  function refresh(next) {
    if (next === choice) return;
    choice = next;
    clearInterval(timer);
    start = null;
    const active = choice === true;
    const listen = active ? "addEventListener" : "removeEventListener";
    for (const type of ["click", "input", "change"]) document[listen](type, action, true);
    for (const type of ["focus", "blur", "visibilitychange"]) window[listen](type, tick, true);
    if (site === "kvasir") window.bnMeasure = active ? measure : undefined;
    if (active) {
      send("view");
      tick();
      timer = setInterval(() => {
        refresh(readChoice());
        if (choice === true) tick();
      }, 1000);
    }
    render();
  }

  function decide(allow) {
    const firstChoice = choice === null;
    try {
      localStorage.setItem(key, JSON.stringify({ allow, until: Date.now() + lifetime }));
      storageFailed = false;
    } catch {
      storageFailed = true;
      if (!allow) {
        try { localStorage.removeItem(key); } catch { /* Keep this tab off. */ }
      }
    }
    details.open = false;
    refresh(storageFailed ? null : readChoice());
    render();
    if (choice === null) {
      (allow ? yes : no).focus({ preventScroll: true });
    } else if (firstChoice && footer) {
      saved.hidden = false;
      saved.focus({ preventScroll: true });
    } else {
      summary.focus({ preventScroll: true });
    }
  }
  yes.addEventListener("click", () => decide(true));
  no.addEventListener("click", () => decide(false));
  const sync = () => refresh(storageFailed ? null : readChoice());
  window.addEventListener("storage", sync);
  window.addEventListener("pageshow", sync);
  if (site === "landing") new MutationObserver(render).observe(document.documentElement, {
    attributes: true, attributeFilter: ["lang"],
  });
  sync();
}

if (box) init();
