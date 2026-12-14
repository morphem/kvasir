/* Links to the sibling services. A URL from the payload becomes a link only on that
   service's own HTTPS origin (and, for Bifrost, its comparator path); anything else is
   dropped, never printed. */

import { escapeHtml } from "./dom.js";

export const EDDA_ORIGIN = "https://edda.blinkneuron.eu";

/* Bifrost compares the control planes themselves — policy, authentication, what an organisation
   can switch on. The link is built by the server from a small checked mapping. */
export const BIFROST_ORIGIN = "https://bifrost.blinkneuron.eu";
export const BIFROST_PATH = "/harnesses/";

export function eddaHref(url) {
  try {
    const parsed = new URL(url);
    return parsed.origin === EDDA_ORIGIN ? parsed.href : null;
  } catch {
    return null;
  }
}

export function bifrostHref(url) {
  try {
    const parsed = new URL(url);
    return parsed.origin === BIFROST_ORIGIN && parsed.pathname === BIFROST_PATH ? parsed.href : null;
  } catch {
    return null;
  }
}

export function eddaCard(view, key) {
  return (view && view.edda_cards && view.edda_cards[key]) || null;
}

/* The model card on Edda, as HTML for a template, or nothing. */
export function eddaLink(view, key, label = "Model card") {
  const card = eddaCard(view, key);
  const href = card ? eddaHref(card.url) : null;
  if (!href) return "";
  return `<a class="edda-link" href="${escapeHtml(href)}" target="_blank" rel="noopener"
    aria-label="${escapeHtml(`${label} for ${card.name}`)}">${label} ↗</a>`;
}

/* Written through the DOM as text: the label quotes harness names from the payload. */
export function renderBifrostLink(line, best) {
  if (!line) return;
  const href = best ? bifrostHref(best.compare_url) : null;
  line.hidden = !href;
  line.textContent = "";
  if (!href) return;
  const pair = href.includes("&cmp=");
  const link = document.createElement("a");
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = pair
    ? `Compare ${best.harness_label} with Copilot CLI in Bifrost ↗`
    : "Compare Copilot CLI with other harnesses in Bifrost ↗";
  line.append(
    link,
    document.createTextNode(" Organisation mode: what each harness lets an organisation control, beside the run above.")
  );
}
