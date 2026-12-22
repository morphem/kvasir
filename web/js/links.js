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

/* Bifrost's comparator ids that a Kvasir link may name: the nine verified Artificial Analysis
   harness targets (kvasir/agents.py, BIFROST_IDS), the Copilot CLI anchor, and the seven other
   ids the comparator lists. Bifrost silently drops an unknown id, which can turn a pair into
   its defaults, so an unknown id refuses the whole link. */
export const BIFROST_COPILOT = "copilot-cli";
export const BIFROST_IDS = new Set([
  BIFROST_COPILOT,
  "antigravity-cli", "claude-code", "codex-cli", "cursor-agent", "deepseek-harness",
  "mistral-vibe", "opencode", "pi", "qwen-code",
  "cline", "hermes", "goose", "kilo-cli", "oh-my-pi", "deep-agents", "kiro-cli",
]);
/* The provider filter values Bifrost accepts (Personal mode). Policy ids such as
   "chatgpt-plus" or "api-keys" are not among them and are refused. */
export const BIFROST_PROVIDERS = new Set([
  "github-copilot", "claude-plan", "chatgpt-plan", "google-ai-plan", "opencode-go",
  "aws-bedrock", "google-vertex", "azure-foundry", "custom-gateway", "local-models",
]);

function idList(raw, allowed, { min, max }) {
  if (raw === null) return null;
  const ids = raw.split(",");
  if (ids.length < min || ids.length > max) return null;
  if (new Set(ids).size !== ids.length) return null;
  return ids.every((id) => allowed.has(id)) ? ids : null;
}

/* A comparator link, decoded strictly, or null. Two modes only:
     #mode=org                                  the comparator's organisation view
     #mode=org&cmp=<a>,<b>[,<c>[,<d>]]          that view with 2–4 harnesses, in this order
     #mode=ind&providers=<p,…>&sanctioned=1&cmp=<a>,<b>[,…]   Personal, every field required
   Parameter order is free; a duplicate or unknown parameter, credentials, a query string or an
   unknown id refuse the link, so a label can never describe a state Bifrost will not show. */
export function parseBifrost(url) {
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return null;
  }
  if (parsed.origin !== BIFROST_ORIGIN || parsed.pathname !== BIFROST_PATH) return null;
  if (parsed.username || parsed.password || parsed.search) return null;
  const params = new URLSearchParams(parsed.hash.replace(/^#/, ""));
  const keys = [...params.keys()];
  if (new Set(keys).size !== keys.length) return null;
  const mode = params.get("mode");
  const allowed = mode === "org" ? ["mode", "cmp"] : mode === "ind" ? ["mode", "providers", "sanctioned", "cmp"] : null;
  if (!allowed || !keys.every((key) => allowed.includes(key))) return null;
  const cmp = params.has("cmp") ? idList(params.get("cmp"), BIFROST_IDS, { min: 2, max: 4 }) : [];
  if (cmp === null) return null;
  if (mode === "org") return { href: parsed.href, mode, cmp, providers: [], sanctioned: false };
  const providers = idList(params.get("providers"), BIFROST_PROVIDERS, { min: 1, max: BIFROST_PROVIDERS.size });
  if (!providers || params.get("sanctioned") !== "1" || !cmp.length) return null;
  return { href: parsed.href, mode, cmp, providers, sanctioned: true };
}

export function bifrostHref(url) {
  const state = parseBifrost(url);
  return state ? state.href : null;
}

/* The organisation view with two distinct verified harnesses, in this order, or null. */
export function bifrostPairHref(left, right) {
  if (!left || !right || left === right || !BIFROST_IDS.has(left) || !BIFROST_IDS.has(right)) return null;
  const state = parseBifrost(`${BIFROST_ORIGIN}${BIFROST_PATH}#mode=org&cmp=${encodeURIComponent(`${left},${right}`)}`);
  return state && state.cmp.join(",") === `${left},${right}` ? state.href : null;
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
  const state = best ? parseBifrost(best.compare_url) : null;
  /* The label is decided by the decoded state, never by how the text of the URL looks: a pair
     is Copilot CLI first and this run's own harness second; the generic view selects nothing. */
  const pair =
    state && state.mode === "org" && state.cmp.length === 2 && state.cmp[0] === BIFROST_COPILOT &&
    (!best.bifrost_id || state.cmp[1] === best.bifrost_id);
  const generic = state && state.mode === "org" && !state.cmp.length;
  const href = pair || generic ? state.href : null;
  line.hidden = !href;
  line.textContent = "";
  if (!href) return;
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

/* A variant's name where a table or a sentence prints it: the click opens the model's card on
   Edda. Written one way everywhere — the model in bold, then its effort. Without a card on Edda
   it is plain text. */
export function modelName(view, key, label) {
  const [name, ...effort] = String(label).split(" · ");
  const text = `<b>${escapeHtml(name)}</b>${effort.length ? ` · ${escapeHtml(effort.join(" · "))}` : ""}`;
  const card = eddaCard(view, key);
  const href = card ? eddaHref(card.url) : null;
  if (!href) return `<span class="model-name">${text}</span>`;
  return `<a class="model-name" href="${escapeHtml(href)}" target="_blank" rel="noopener" title="Model card on Edda"
    aria-label="${escapeHtml(`${label}: model card on Edda`)}">${text}<i aria-hidden="true">↗</i></a>`;
}
