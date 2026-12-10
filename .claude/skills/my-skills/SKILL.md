---
name: my-skills
description: Cheat sheet of the skills this user installed and when each one helps. Use when the user asks "which skills do I have", "what can you do", "my skills", "skill list", "which skill should I use", or seems unsure which skill fits a task.
---

# My skills

Show the user the part of this sheet that fits their question, then name the one or two skills that fit what they are doing right now, with the exact words to say. Keep it short. Do not switch any skill on by yourself: the user decides. For "show me everything", show the tables below in order.

## Style and visuals (every Claude chat)

| Skill | Use it when | Say |
|---|---|---|
| caveman | You want short answers with every fact kept | "caveman mode" · off: "normal mode" |
| ultracave | You want the shortest possible answers | "ultracave" · off: "normal mode" |
| i-have-adhd | Long replies lose you; you want the next step first, numbered steps, real time estimates | "use i-have-adhd" · off: "stop adhd mode" |
| visual-explainer | A topic, plan or comparison would be clearer as a page with pictures, or you want slides | "explain … visually" · "make slides about …" |
| apple-design | You design an app or web page and want Apple-style feel and motion | "use apple-design" |
| caveman-commit / caveman-review | You work on code and want a short commit message or a one-line-per-issue review | "caveman commit" · "caveman review" |
| caveman-help | You forget the caveman commands | "caveman help" |

Caveman and i-have-adhd stack: say both for short replies you can act on right away.

## Guided journeys (every Claude chat)

Pick the row by stage and the column by what you have. Each journey asks questions step by step and saves notes in a `docs/` folder so it can continue later.

| Stage | Business | App | Website |
|---|---|---|---|
| Nothing yet | create-business | create-app | create-website |
| Exists, works badly | improve-business | improve-app | improve-website |
| Works, needs more | grow-business | grow-app | grow-website |

Code journeys: design-code-architecture (plan a new app's structure), improve-code-quality (harden a vibe-coded prototype), remove-technical-debt (old code safe to change), architecture-optimization (slow app fast), conversion-optimization (fix one leaking signup or checkout flow).

Say: "run create-business" or describe the situation.

## Book frameworks (every Claude chat)

Describe the problem in plain words, or name the skill.

| Shelf | Skills (book) |
|---|---|
| UX and design | design-everyday-things (Norman), ux-heuristics (Nielsen, Krug), refactoring-ui, web-typography, microinteractions, ios-hig-design (Apple HIG), top-design (Awwwards-level), steve-jobs-design-review, hooked-ux (Hooked), improve-retention (Tiny Habits) |
| Code craft | clean-code, refactoring-patterns (Fowler), working-with-legacy-code (Feathers), pragmatic-programmer, software-design-philosophy (Ousterhout), domain-driven-design (Evans), technical-documentation (Google style), harness-audit (AI-agent setup audit) |
| Systems | clean-architecture, system-design, ddia-systems (Designing Data-Intensive Applications), release-it (Nygard), high-perf-browser (Grigorik), team-topologies |
| Strategy and growth | good-strategy-bad-strategy (Rumelt), blue-ocean-strategy, obviously-awesome (positioning), crossing-the-chasm (Moore), cold-start-problem (network effects), traction-eos (EOS) |
| Product strategy | jobs-to-be-done (Christensen), mom-test (customer interviews), lean-analytics (metrics), monetizing-innovation (pricing), negotiation (Never Split the Difference) |
| Product discovery | lean-startup (MVPs), design-sprint (5-day test), continuous-discovery (Torres), inspired-product (Cagan), lean-ux, 37signals-way (Getting Real, Shape Up) |
| Marketing | one-page-marketing (whole plan), storybrand-messaging (website copy), cro-methodology (landing page conversion), scorecard-marketing (quiz funnels), contagious (word of mouth) |
| Sales and influence | hundred-million-offers (Hormozi offers), influence-psychology (Cialdini), made-to-stick (memorable pitches), predictable-revenue (outbound sales) |
| Team and leadership | high-output-management (Grove: 1:1s, OKRs), drive-motivation (Pink) |

Common asks: salary or deal talk, negotiation · pricing, monetizing-innovation · landing page not selling, cro-methodology · website copy, storybrand-messaging · new idea, create-business · ugly UI, refactoring-ui.

## Only in Claude Code sessions (repo lhuliro/claude)

| Skill | Use it when | Say |
|---|---|---|
| watch | You have a Reel, TikTok or YouTube link and want to know what is in it | paste the link + your question |
| archify | You want an exact diagram: flowchart, timeline, tree, states | "make a diagram of …" |
| archify-pr | You want a visual walkthrough of code changes | "explain this PR visually" |
| understand (plugin) | You want to learn how a code project fits together | "/understand", then "/understand-chat" |

If the user is in a normal chat and needs one of these, say it only works in a Claude Code session.
