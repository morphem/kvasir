"""What changed, release by release — the page's own changelog.

One list, newest first, and the single source of the app's version: `VERSION` is the first
entry's, so adding an entry is what makes a deploy a new version. The page reads this list
from /api/changelog and does two things with it: a "What's new" window a returning visitor
sees once after a deploy they have not seen, and the full history behind a link beside the
name.

Written for the people who use the page, not for the people who build it: what you can do now,
and where on the page it is. `where` names the tab (and, for the map, the chart) a "show me"
button opens; the ids are the page's own panel ids and are checked by a test. Internals — a
refactor, a fixed race — belong in the commit log, not here, unless they changed what the page
says.
"""

from __future__ import annotations

CHANGELOG: list[dict] = [
    {
        "version": "2.41",
        "date": "2026-12-22",
        "title": "Model cards one click away, and a Method you can read",
        "items": [
            {
                "text": "In every table, a model's name opens its card on Edda. On the role cards the link is beside the name again.",
                "where": {"panel": "agents"},
            },
            {
                "text": "Method is now six short rules with the key numbers above them. Open a rule to read all of it.",
                "where": {"panel": "method"},
            },
            {
                "text": "The colour key names every colour the page uses, and what it means.",
                "where": {"panel": "method"},
            },
            {
                "text": "The tabs with tables share one layout: what the table says is above it, and short notes on the columns are below it.",
                "where": {"panel": "budget"},
            },
            {
                "text": "Coloured text is easier to read, most of all in the light theme. On a phone, All models leaves more room for the numbers.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.40",
        "date": "2026-12-22",
        "title": "The answer first, the evidence beside it",
        "items": [
            {
                "text": "The page opens with today's answer in one sentence: which model and effort to use to plan, to work and to delegate. The line below it says what changed last, and when.",
            },
            {
                "text": "When the worker and the subagent are the same variant, they share one card. The reasons and the measurements open on all the cards together.",
            },
            {
                "text": "The detail of a point opens beside the chart, so the chart stays in view. On a phone it opens as a sheet at the bottom of the screen. Escape closes it.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "Colour has one meaning again: cyan, violet and sky mark roles and gaps. A selected option is neutral, and the variant lines on the Map have colours of their own.",
                "where": {"panel": "map"},
            },
            {
                "text": "The sources and their ages are now at the bottom of the page.",
            },
        ],
    },
    {
        "version": "2.39",
        "date": "2026-12-22",
        "title": "A steadier map, tabs and tables",
        "items": [
            {
                "text": "The points on the Map travel to their new place when you change the chart. A click opens the nearest point, and the page scrolls just enough to show its detail with the point still in view.",
                "where": {"panel": "map", "map": "time"},
            },
            {
                "text": "When one variant fills two roles, its point carries both colours. The legend names models that are not available to us only when they are drawn.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "On a phone the chart opens on today's picks instead of on the cheap end of the axis.",
                "where": {"panel": "map"},
            },
            {
                "text": "A new tab always opens at its top. The background refresh leaves your place, the open tooltip and the keyboard focus alone when nothing on the board moved.",
                "where": {"panel": "method"},
            },
            {
                "text": "All models shows every column on a laptop screen, and its example of what effort does to time now comes from today's readings.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.38",
        "date": "2026-12-22",
        "title": "Keep available previous-generation models on the chart lines",
        "items": [
            {
                "text": "Variant lines on the Map now include models that are still available on your plan (such as Claude Opus 5.5 and Sonnet 5.5), even after Artificial Analysis marks them deprecated.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.37",
        "date": "2026-12-22",
        "title": "Keep Claude Opus 5.5 and Sonnet 5.5 available alongside 5.6",
        "items": [
            {
                "text": "Claude Pro in Personal mode keeps the previous generation (Claude Opus 5.5 and Claude Sonnet 5.5, still selectable by full model ID) on the board alongside 5.6, even after Artificial Analysis marks them deprecated.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.36",
        "date": "2026-12-22",
        "title": "Edda model cards for Claude Opus 5.6 and Sonnet 5.6",
        "items": [
            {
                "text": "Added Edda model card links for Claude Opus 5.6 and Claude Sonnet 5.6 (33 cards in total).",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.35",
        "date": "2026-12-22",
        "title": "Claude Opus 5.6 and Sonnet 5.6 on Claude Pro",
        "items": [
            {
                "text": "Claude Pro in Personal mode now reads Claude Code's updated default-model table and version-range effort rules, bringing Claude Opus 5.6 (Low to Max, Pro default) and Claude Sonnet 5.6 (Low to Max) onto the board.",
                "where": {"panel": "map"},
            },
            {
                "text": "Updated the Edda model card map to 31 models (added GLM-5.3 Flash and GPT-6.1 Terra).",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.34",
        "date": "2026-12-21",
        "title": "Full Codex CLI effort lines on ChatGPT Plus",
        "items": [
            {
                "text": "ChatGPT Plus in Personal mode now reads documented per-model reasoning efforts from OpenAI's Model selection guide alongside Models, bringing GPT-6.3 Astra (Low to Max), GPT-6.2 Sol (Low to Extra High), GPT-6.1 Terra (Low to High) and GPT-6 Luna (Low to Max) onto the board.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.33",
        "date": "2026-12-21",
        "title": "Toggle your Personal subscriptions at the top",
        "items": [
            {
                "text": "Personal mode now has three subscription switches (ChatGPT Plus, Claude Pro, Google AI Pro) in the top control bar. Pick the one, two or three plans you pay for — your choice stays saved in this browser.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.32",
        "date": "2026-12-21",
        "title": "Re-verified ChatGPT Plus reasoning efforts",
        "items": [
            {
                "text": "ChatGPT Plus in the Personal lens restores documented Codex CLI efforts (GPT-6.3 Astra and GPT-6 Astra at Low, GPT-6 Luna up to Max) after OpenAI updated its model docs, and guards Plus-specific effort notes.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.31",
        "date": "2026-12-21",
        "title": "Gemini Helium on Paid Google AI Pro and Edda",
        "items": [
            {
                "text": "Paid Google AI Pro now recognises Gemini Helium at Extra High effort and matches Antigravity's shortened Gemini 4 names (Neon, Carbon, Hydrogen, Argon).",
                "where": {"panel": "map"},
            },
            {
                "text": "Added the Edda model card link for Gemini Helium.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.30",
        "date": "2026-12-15",
        "title": "A consistent navigation bar",
        "items": [
            {
                "text": "The service links stay in place across BlinkNeuron. Use the switch on the right to change the theme.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.29",
        "date": "2026-12-15",
        "title": "Usage settings in the footer",
        "items": [
            {
                "text": "Find usage settings in the footer after you choose. Privacy stays in place when you open it.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.28",
        "date": "2026-12-14",
        "title": "Optional usage statistics",
        "items": [
            {
                "text": "Choose whether to share feature counts and time on the page. You can withdraw at any time.",
                "where": {"panel": "map"},
            },
        ],
    },
    {
        "version": "2.27",
        "date": "2026-12-14",
        "title": "A guide to model selection",
        "items": [
            {
                "text": "Open the method guide in the footer to compare cost, time and effort without JavaScript.",
                "where": {"panel": "method"},
            },
        ],
    },
    {
        "version": "2.26",
        "date": "2026-12-14",
        "title": "Aligned header, segmented controls, and theme-aware prism",
        "items": [
            {
                "text": "The Audience, Monthly AI credits (or Subscriptions), and Time limit per loop "
                "switches now sit in one segmented row aligned with the three role cards, removing "
                "the empty space in the header and bringing the first verdict higher on phones.",
                "where": {"panel": "map"},
            },
            {
                "text": "The header now pairs Kvasir's title and myth tooltip with a lightweight, "
                "theme-aware inline SVG prism in both dark and light faces, and aligns display "
                "sizing and the What's new dialog with the shared BlinkNeuron header standard.",
                "where": {"panel": "method"},
            },
            {
                "text": "The archived AI Stupid Level chip now lives inside the Sources disclosure "
                "below the verdict; failing or stale live sources and an assumed credit rate still "
                "appear above the cards.",
                "where": {"panel": "method"},
            },
        ],
    },
    {
        "version": "2.25",
        "date": "2026-12-14",
        "title": "Personal subscriptions lens, variant history, and harness compare links",
        "items": [
            {
                "text": "Switch between Organisation Copilot (still the default) and Personal "
                "(ChatGPT Plus · Codex CLI, Claude Pro · Claude Code, Paid Google AI Pro · "
                "Antigravity CLI). Personal picks use the same value rules in AA USD per task "
                "without Copilot credit conversion, strict effort evidence (unconfirmed Codex "
                "efforts show as Check effort; Fable on Pro shows as Extra charge), session-only "
                "plan pausing in Subscriptions, and a direct three-plan Bifrost link.",
                "where": {"panel": "budget"},
            },
            {
                "text": "Variant detail on the Map now includes a collapsed \"Score and cost history\" "
                "disclosure showing up to five recent milestones per benchmark version without "
                "comparing across version re-baselines.",
                "where": {"panel": "map"},
            },
            {
                "text": "When two compared variants have exact Coding Agent Index runs in two "
                "different verified harnesses, the comparison links straight to their side-by-side "
                "control-plane comparison in Bifrost.",
                "where": {"panel": "map"},
            },
            {
                "text": "Source chips inside the Sources disclosure now show 7-day and 30-day "
                "failure counts alongside fixed safe error categories.",
                "where": {"panel": "method"},
            },
        ],
    },
    {
        "version": "2.24",
        "date": "2026-12-14",
        "title": "Jump to the map, compare two variants",
        "items": [
            {
                "text": "Click any role card's model name to jump straight to that exact variant "
                "on the Map, with its detail panel open and focused.",
                "where": {"panel": "map"},
            },
            {
                "text": "Pin a variant on the Map or in All models to compare two variants side by "
                "side — Intelligence, Agentic, FrontierCode, task cost, decode time, first answer, "
                "model card links, and Coding Agent Index runs in a separate row. Differences are "
                "shown only between measured numbers of the same kind.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.23",
        "date": "2026-12-13",
        "title": "Stricter picks, five tabs, the verdict first on a phone",
        "items": [
            {
                "text": "A pick now has to be one you can start. Until GitHub Copilot's model list "
                "is read, the page names no model. A worker or subagent seat can stay empty, and "
                "the card says which rule emptied it. The patience limit compares exact seconds: "
                "a task of 182 seconds no longer passes the 3-minute limit as \"3.0 min\".",
            },
            {
                "text": "GPT-6.3 Astra is switched off for us by default, like the other disabled "
                "families. It stays in the tables with the full board open.",
                "where": {"panel": "models"},
            },
            {
                "text": "When the worker and the subagent are the same model at the same effort, "
                "the card says so in one line. The subagent's spare capacity is counted in extra "
                "index tasks.",
            },
            {
                "text": "On a phone the three picks come first. Healthy sources fold into one "
                "line under the verdict; a failing or stale source, an assumed credit rate and "
                "the archived drift source stay in view.",
            },
            {
                "text": "Five tabs instead of seven. The value ladder is a fold-out under the cost "
                "chart, and the archived AI Stupid Level table and the LiveNerf note are under "
                "Method, \"Archived drift\". Old #value and #drift links still open them.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "All models names a coding alternative for the selected worker: a "
                "variant within the same bounds that scores higher on FrontierCode-AA 2.0 for "
                "no more credits a task. Context only: it changes no pick.",
                "where": {"panel": "models"},
            },
            {
                "text": "The Coding agents tab leads with the highest measured run for an enabled "
                "model, and each row links to Bifrost to compare its harness with Copilot CLI.",
                "where": {"panel": "agents"},
            },
            {
                "text": "Budget has a \"Recent verdict change\" fold-out: the last time a role "
                "changed model or effort at the selected tier and patience, with its date.",
                "where": {"panel": "budget"},
            },
        ],
    },
    {
        "version": "2.22",
        "date": "2026-12-11",
        "title": "Coding agent readings back, FrontierCode as context",
        "items": [
            {
                "text": "The Coding agents tab reads the whole Coding Agent Index again, including "
                "the rows Artificial Analysis now lists per model across harnesses. MAI Code 2 and "
                "2.1 in the Copilot harness are back, and the three component columns carry the "
                "names and versions the source gives them.",
                "where": {"panel": "agents"},
            },
            {
                "text": "Each role card and the All models table show FrontierCode-AA 2.0 "
                "(changes a maintainer would merge) at the pick's effort. It is coding context "
                "only: no pick is made from it, and \"not run\" means no score at that effort.",
                "where": {"panel": "models"},
            },
            {
                "text": "The switch above the verdict now always says what it does: \"Include "
                "models we cannot run\". When it is on it turns amber, and a note above the cards "
                "says the verdicts may name models we cannot run.",
            },
            {
                "text": "The Intelligence Index version is read in full (v5.0.2, not v5.0), so a "
                "point release of the index is tracked like any other version change.",
                "where": {"panel": "method"},
            },
        ],
    },
    {
        "version": "2.21",
        "date": "2026-12-11",
        "title": "More Edda model cards",
        "items": [
            {
                "text": "GPT-6.3 Astra, GPT-6.1 Sol, GPT-6 Luna, Muse Ember 1.1, and Muse Wonder now "
                "link to their model cards in Edda from the role cards, map details, and All models table.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.20",
        "date": "2026-12-06",
        "title": "Edda model cards",
        "items": [
            {"text": "The BlinkNeuron services bar now links to Edda."},
            {
                "text": "Use Edda's benchmark links to open a model in Kvasir (?model=). "
                "Use the model card links on the role cards, map details, or All models "
                "table to open its card in Edda.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.19",
        "date": "2026-12-03",
        "title": "BlinkNeuron services bar",
        "items": [
            {
                "text": "The top of the page links the BlinkNeuron services. The blinkneuron name "
                "goes to blinkneuron.eu, and Kvasir and Bifrost sit next to it. Bifrost compares "
                "AI agent control planes.",
            },
        ],
    },
    {
        "version": "2.18",
        "date": "2026-12-01",
        "title": "Coding agents",
        "items": [
            {
                "text": "A new tab, Coding agents: Artificial Analysis's Coding Agent Index, where a "
                "model works a whole task alone inside a real coding agent — Codex, Claude Code, "
                "Antigravity CLI, Copilot CLI. One row per harness, model and effort, with the score, "
                "the credits and the minutes of one run. At the top: the best coding agent we can "
                "start. Rows run in Copilot CLI are marked, because only those are a setup you can "
                "run as it is.",
                "where": {"panel": "agents"},
            },
            {
                "text": "Each role card has a line \"As a coding agent\": its pick's run, with the "
                "harness and the effort. When that effort was not run, the line says so and names the "
                "nearest effort of the same model that was. No pick changes because of it.",
            },
            {
                "text": "The Drift tab has a note from LiveNerf, an independent daily test of Opus 5.5 "
                "through Claude Code: whether it changed since launch week. It tests knowledge and "
                "reasoning questions, not coding, on a Claude subscription, not Copilot, and changes "
                "no pick.",
                "where": {"panel": "drift"},
            },
        ],
    },
    {
        "version": "2.17",
        "date": "2026-12-01",
        "title": "AI Stupid Level is archived",
        "items": [
            {
                "text": "AI Stupid Level made its data API paid-only on 26 November, so the page "
                "stopped reading it. The Drift tab keeps its last reading, with the date it was taken, "
                "and its source chip now says archived. Drift no longer changes any pick: the roles are "
                "chosen on score, cost and time.",
                "where": {"panel": "drift"},
            },
        ],
    },
    {
        "version": "2.16",
        "date": "2026-12-01",
        "title": "Terminal-Bench 4.1",
        "items": [
            {
                "text": "The subagent's agentic score now uses Terminal-Bench 4.1, which Artificial "
                "Analysis put in place of 4.0 on 24 November: the same tasks with new checks, up to "
                "2.5 points apart for one model. New models are scored on 4.1 only, so with 4.0 "
                "they could never take the subagent's seat. The two versions are never mixed.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.15",
        "date": "2026-11-19",
        "title": "Room for the whole table",
        "items": [
            {
                "text": "The page is wider on a large screen, so All models fits without scrolling "
                "sideways. The map keeps to the height of your screen.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.14",
        "date": "2026-11-19",
        "title": "The subagent stands apart, and the cards line up",
        "items": [
            {
                "text": "The subagent has its own colour and a dashed edge, and each card says how the "
                "role is used: the architect and the worker are interactive — you start them and "
                "watch — the subagent is delegated.",
            },
            {
                "text": "The three cards share their rows, so the time per task, the numbers and the "
                "property sheet sit on one line across all three. On the cards, Agentic now means "
                "only the subagent's score; its two evaluations are listed as Terminal and Automation.",
            },
            {
                "text": "A new chart on the map, Agentic: the subagent's score against cost per task, "
                "so you can see where its pick sits.",
                "where": {"panel": "map", "map": "agentic"},
            },
        ],
    },
    {
        "version": "2.13",
        "date": "2026-11-19",
        "title": "Three roles, and a shorter page",
        "items": [
            {
                "text": "The scout is gone. On today's data it was the worker's own model at a lower "
                "effort, so its work moved to the worker: the worker's card now names the quicker "
                "effort to use for renames, commit messages and “where is this”. Patience is one "
                "limit per setting — Fast 3 min, Balanced 6.",
            },
            {
                "text": "The subagent now climbs while an agentic point is cheap, instead of stopping "
                "at the cheapest model that is good enough. Today that is GPT-6.2 Sol at High rather "
                "than the older GPT-6.1 Sol: eight points better on the agentic evaluations for a "
                "few credits more.",
            },
            {
                "text": "Each card says what its role is for, so the Task → agent tab is gone. The gap "
                "between worker and architect is a line on the architect's card, and the other tab "
                "is now just the value ladder.",
                "where": {"panel": "value"},
            },
            {
                "text": "All models and Drift list what we can start. Models switched off for us, never "
                "scored, or not in Copilot appear when you show the full board. The Coding column is "
                "now Agentic — the score the subagent is chosen on.",
                "where": {"panel": "models"},
            },
        ],
    },
    {
        "version": "2.12",
        "date": "2026-11-19",
        "title": "A fourth role, the subagent — and a tier read as a day to use up",
        "items": [
            {
                "text": "New card: Subagent, the model your architect hands sub-tasks to and does not "
                "watch. It is chosen on Artificial Analysis's agentic evaluations — AutomationBench "
                "(multi-step work across tools and APIs) and Terminal-Bench (agentic coding) — not on "
                "the Intelligence Index: the cheapest model within your patience that reaches three "
                "quarters of the agentic leader. Every card now shows its AutomationBench score.",
            },
            {
                "text": "The tier is now a daily allowance to use up — Power is 10,000 credits a working "
                "day, Heavy 5,000, Basic 650 — instead of a month planned to 80%. The models are "
                "still chosen on a small base day; what the rest of the day buys is shown per role: "
                "so many more worker tasks, subagent runs or plans. Credits left over at month end "
                "buy nothing.",
                "where": {"panel": "budget"},
            },
            {
                "text": "Some picks change with it: the leftover credits no longer buy a dearer model, "
                "because past the patience limit money buys more runs, not a quicker one.",
            },
        ],
    },
    {
        "version": "2.11",
        "date": "2026-11-19",
        "title": "Easier on a phone and from the keyboard",
        "items": [
            {
                "text": "On a phone the section tabs are one row you swipe, instead of four rows that "
                "covered a third of the screen. Wide tables keep their header row and the first "
                "column (the model, the task) in place while you scroll them.",
                "where": {"panel": "models"},
            },
            {
                "text": "Find in page (Ctrl+F) now reaches every tab: search for a model name and "
                "the tab it is on opens. Supported in Chrome, Edge and Firefox.",
            },
            {
                "text": "The tabs and the tier, patience and chart switches work from the keyboard: "
                "Tab to reach them, the arrow keys to move. Screen readers now hear the switches as "
                "one choice among several, which is what they are.",
            },
        ],
    },
    {
        "version": "2.10",
        "date": "2026-11-18",
        "title": "GPT-6.2 Sol, Gemini 4 Carbon and Hydrogen",
        "items": [
            {
                "text": "GPT-6.2 Sol is on the board at all five efforts. It is the new value "
                "leader: 55.7 points at extra high for $0.65 and 4.9 minutes a task, 57.3 at max for "
                "$1.01. It is the worker at Fast and Balanced patience in every tier. GPT-6.2 Astra is sold by Copilot "
                "but switched off for us.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "Gemini 4 Carbon (low to high) and Gemini 4 Hydrogen (low to extra high) "
                "are on the board, and Gemini 4 Argon now has medium beside high. Carbon · High "
                "scores 60.0, the top of the board, and becomes the architect at Heavy and Power: "
                "$5.48 a task against $10.04 for Opus 5.5 · Max, but 34 minutes a task.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "From 14 to 18 November the Artificial Analysis chip was amber: the site "
                "changed its leaderboard again, and Kvasir kept the last complete reading. The "
                "leaderboard now lists only current releases, so models we can still start that it "
                "dropped — Gemini 3.8 Flash, GPT-6.1 Sol — are read from their own pages and stay.",
            },
            {
                "text": "Every score is Intelligence Index v5.0, which replaced v4.3 on 28 October. "
                "The new version re-scored every model, so no score here mixes the two; do not "
                "compare them with readings from before that date.",
            },
        ],
    },
    {
        "version": "2.9",
        "date": "2026-10-27",
        "title": "GPT-6.1 Terra",
        "items": [
            {
                "text": "GPT-6.1 Terra is on the board at all five efforts, low to max. Copilot "
                "sells it, and Artificial Analysis has scored, priced and timed it. At max it "
                "scores 48.1 for $0.40 and 6.4 minutes a task; medium scores 41.3 for $0.10 in "
                "1.1 minutes.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "Artificial Analysis moved its leaderboard data on 17 October. Kvasir "
                "kept the last complete reading instead of showing a partial board; current "
                "releases and re-runs are flowing again.",
            },
        ],
    },
    {
        "version": "2.8",
        "date": "2026-10-15",
        "title": "Every model has a chip on the map",
        "items": [
            {
                "text": "The chips above the map now list every model, not only those run at two or "
                "more efforts. Gemini 4 Argon and GPT-5.3 Codex, each run at a single effort, can now "
                "be picked and coloured like the rest. A single effort draws a dot, not a line.",
                "where": {"panel": "map", "map": "cost"},
            },
        ],
    },
    {
        "version": "2.7",
        "date": "2026-10-14",
        "title": "Gemini 4 Argon, and a patience that holds",
        "items": [
            {
                "text": "Gemini 4 Argon is on the board at high effort, the only one Artificial "
                "Analysis has run: 52.6 points for $1.99 a task, and 57.1 on Terminal-Bench. It "
                "takes no role today: Opus 5.5 · High scores more (53.6) for less ($1.82 a task), and "
                "Argon has not been timed yet.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "A model nobody has timed no longer takes the worker's or the scout's seat at "
                "Fast or Balanced patience: nothing says it keeps to the limit. The card names it "
                "instead. At Any pace it competes as before. Untimed, Argon briefly held both the "
                "Fast worker and the Fast scout on Heavy and Power, at 199 credits a task.",
                "where": {"panel": "budget"},
            },
        ],
    },
    {
        "version": "2.6",
        "date": "2026-10-12",
        "title": "Grok 4.7",
        "items": [
            {
                "text": "Grok 4.7 is on the board at low, high and extra high, now that our Copilot "
                "lets us start it. Grok 4.5 and 4.6 stay switched off. It takes no role today: "
                "GPT-6.1 Sol · Medium scores more (47.8 against 46.4 at extra high) for under a "
                "tenth of the cost per task, in 2.6 minutes a task instead of 16.4.",
                "where": {"panel": "map", "map": "cost"},
            },
        ],
    },
    {
        "version": "2.5",
        "date": "2026-10-09",
        "title": "The scout: cheapest that is good enough",
        "items": [
            {
                "text": "The scout is now the cheapest model that is good enough: at least 75% of the "
                "leader's score, within your patience. It used to be the best model its slice of the "
                "tier could buy. Mechanical work does not pay for quality past \"enough\", and the "
                "scout no longer changes when a tier does.",
                "where": {"panel": "budget"},
            },
            {
                "text": "The bar is a share of the leader, not a fixed score, so it rises with the "
                "market and survives a new index version. When nothing over the bar is quick enough "
                "(Fast patience, today), the card says so and names the best that is.",
                "where": {"panel": "budget"},
            },
            {
                "text": "Unused credits now go to the architect and the worker only. A tier that "
                "stops short says why: the scout stays cheap on purpose.",
                "where": {"panel": "budget"},
            },
        ],
    },
    {
        "version": "2.4",
        "date": "2026-10-08",
        "title": "Claude Haiku 5.5, and the board moving again",
        "items": [
            {
                "text": "Claude Haiku 5.5 is on the board at all five efforts, low to max. Copilot "
                "sells it, and Artificial Analysis has scored, priced and timed it.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "From 7 to 8 October the Artificial Analysis chip was amber and the board "
                "showed the 7 October reading. The site had moved its table, and Kvasir refused a "
                "half-read page rather than show it. It now reads the new layout, so newer "
                "releases and re-runs are back.",
            },
        ],
    },
    {
        "version": "2.3",
        "date": "2026-09-24",
        "title": "A light face",
        "items": [
            {
                "text": "Kvasir now has a light theme — cool paper, white panels, the same two accents "
                "darkened so cyan still means it lines up and violet still means a gap. The moon / sun "
                "button next to the BlinkNeuron name at the top left switches between them.",
            },
            {
                "text": "Until you choose, the page follows your system's light or dark setting, on a "
                "phone as on a computer. Your choice is remembered in your browser, like the tier.",
            },
        ],
    },
    {
        "version": "2.2",
        "date": "2026-09-24",
        "title": "What's new, and the changelog",
        "items": [
            {
                "text": "This window. After a deploy you have not seen, it opens once with what "
                "changed since your last visit; \"Got it\" closes it until the next one. "
                "Your browser remembers the last version it showed — nothing is sent anywhere.",
            },
            {
                "text": "The full history, every release since the first one, is behind the version "
                "button next to the name and the Changelog link at the foot of the page.",
            },
        ],
    },
    {
        "version": "2.1",
        "date": "2026-09-24",
        "title": "The map: where to use what",
        "items": [
            {
                "text": "A new first tab, Where to use what: intelligence against cost per task, "
                "against time per task, and against output tokens per task, drawn the way "
                "Artificial Analysis draws them. The top-left quadrant is the place to shop; the "
                "dotted Pareto line runs through what nothing beats. Switch charts and the dots "
                "move, so you can follow one model from cheap-but-slow to fast-but-dear.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "The time chart splits at the worker's patience limit, with the scout's as a "
                "dashed line — left of it, a model is quick enough for that role.",
                "where": {"panel": "map", "map": "time"},
            },
            {
                "text": "Show the rest of the market draws the models we cannot start behind ours, "
                "as hollow grey dots, for scale. It changes no recommendation.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "Patience now means minutes per task — the length of one loop — instead of "
                "seconds to the first answer. You iterate with the worker and the scout, so a slow "
                "loop makes the whole session slow. Fast: 3 / 1.5 minutes, Balanced: 6 / 3, Any: no "
                "limit. The bar on each card shows it.",
            },
            {
                "text": "An effort nobody has timed is shown as at least as slow as the timed effort "
                "below it (\"≥ 7.5 min\"), so it can no longer slip into a quick role unmeasured.",
            },
            {
                "text": "Links can open a chart directly: add ?map=time or ?map=tokens, and &market=1 "
                "for the rest of the market.",
            },
            {
                "text": "Artificial Analysis is read every three hours instead of twelve, so a newly "
                "priced model reaches the board the same morning. GPT-6 Luna and Sol are now priced "
                "and in the roles.",
            },
        ],
    },
    {
        "version": "2.0",
        "date": "2026-09-22",
        "title": "Scored by Artificial Analysis, and a patience switch",
        "items": [
            {
                "text": "Every model is now scored, priced and timed by Artificial Analysis — the "
                "Intelligence Index, the cost of one task and the time it takes, per effort, from "
                "the same runs. CursorBench is retired; its history stays in the archive.",
            },
            {
                "text": "Opus 5.5, GPT-6 Luna and GPT-6 Sol are on the board. GPT-6 Astra is switched "
                "off for us, like Grok and Fable.",
            },
            {
                "text": "A second switch beside the tier: how long one loop may take (Fast, Balanced, "
                "Any). The worker and the scout are chosen from models quick enough for it; the "
                "architect never is on that clock.",
            },
            {
                "text": "Each card now leads with a time bar on one scale shared by all three roles, "
                "with the patience limits marked on it.",
            },
            {
                "text": "All models: one sortable table with score, coding, credits per task, time per "
                "task, first answer, typing speed, drift and the Copilot price — and a filter by time.",
                "where": {"panel": "models"},
            },
            {
                "text": "A model Copilot sells but Artificial Analysis has not priced yet is named "
                "above the cards instead of silently missing.",
            },
        ],
    },
    {
        "version": "1.4",
        "date": "2026-09-15",
        "title": "Speed, tabs, and a tier that gets spent",
        "items": [
            {
                "text": "A fourth source, Artificial Analysis, for the clock: how fast a model types and "
                "how long it thinks before answering.",
            },
            {
                "text": "The page became tabs under the verdict instead of one long scroll; the tab you "
                "were on is remembered and can be linked.",
            },
            {
                "text": "Unused credits buy nothing, so each tier's plan now climbs until it uses most "
                "of the allowance — and says what stopped it when it does not.",
                "where": {"panel": "budget"},
            },
            {
                "text": "The drift and Copilot tables can be sorted by any column.",
                "where": {"panel": "drift"},
            },
            {
                "text": "A note appears when a benchmark re-baselines, so a board that shrank overnight "
                "does not read as a bug.",
            },
        ],
    },
    {
        "version": "1.3",
        "date": "2026-09-09",
        "title": "Only what we can start",
        "items": [
            {
                "text": "The recommendations only name models our Copilot actually sells and has not "
                "switched off. Show models we cannot run opens the full board to see what the "
                "restriction costs.",
            },
            {
                "text": "A drift veto now needs evidence — a model that is simply not measured cannot "
                "win one — and a frozen drift reading stops vetoing after two days.",
                "where": {"panel": "drift"},
            },
            {
                "text": "When AI Stupid Level went key-only, the page kept the last good scores and says "
                "which half of the drift section is frozen.",
                "where": {"panel": "drift"},
            },
        ],
    },
    {
        "version": "1.2",
        "date": "2026-08-22",
        "title": "An explorable chart, and an archived verdict",
        "items": [
            {
                "text": "The cost-against-score chart can be explored: click a dot to see every effort "
                "of that model, and draw up to three models' effort ladders to compare them.",
                "where": {"panel": "map", "map": "cost"},
            },
            {
                "text": "Every verdict the page gives is archived when it changes, so last week's "
                "answer can still be found.",
            },
        ],
    },
    {
        "version": "1.1",
        "date": "2026-08-19",
        "title": "AI-credit tiers",
        "items": [
            {
                "text": "Pick Basic, Heavy or Power and the whole page re-answers for that monthly "
                "budget: what each role can afford, what a month of ordinary work costs, and how "
                "much is left.",
                "where": {"panel": "budget"},
            },
            {
                "text": "Drift can veto a budget pick too: a model sliding on AI Stupid Level loses "
                "its role to a comparable one that holds steady.",
            },
        ],
    },
    {
        "version": "1.0",
        "date": "2026-08-19",
        "title": "Kvasir",
        "items": [
            {
                "text": "One page for one question — which agent to start for this task, today — with "
                "three roles: architect, worker, scout, each named with its effort level.",
            },
            {
                "text": "The task list maps everyday jobs to a role and a model.",
            },
            {
                "text": "Drift over time from AI Stupid Level, and every reading archived.",
                "where": {"panel": "drift"},
            },
        ],
    },
]

VERSION = CHANGELOG[0]["version"]

# The page's panel ids and map ids, which a "show me" button may open. Kept here so a test can
# hold every entry to them; the page itself defines the same ids in web/app.js.
PANELS = {"map", "budget", "agents", "models", "method"}
# Panels that were merged into another in v2.23. Older entries keep their destination; the page
# opens the panel that holds it now (Value ladder under the cost chart, Archived drift in Method).
LEGACY_PANELS = {"value": "map", "drift": "method"}
MAPS = {"cost", "time", "agentic", "tokens"}
