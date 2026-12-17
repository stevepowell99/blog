---
name: blog-news
description: Refresh the News page on pogol.net with what Steve has been working on since the last entry, roughly every four months. Use when Steve says /blog-news, "update the blog news", "refresh the news page", "what's new for the blog", or when the xkTODO tracker in this repo comes due.
---

# Refresh the blog News page

**House style.** Prose this skill writes for a human reader is a deliverable. Apply the Writing Rules in `C:\Users\Zoom\.claude\CLAUDE.md` before saving or sending. Those rules do nothing unless the prompt asks for them (measured 5 September 2026), which makes this line the switch. Detail in memory `reference_testing_hub_rules`.

`content/news.md` carries one dated section every four months, newest first. This skill writes the next one. Nothing here is automatic: a session runs it, Steve approves the text, and the push publishes it.

## 1. Find the window

Read `content/news.md` and take the date of the top section. Everything after that date is the window. If the page is missing a section for the current period, write one even when the window is thin; a short entry beats a stale page.

## 2. Gather

Only from these sources, and only what is already public or plainly safe to publish:

| Source | What to look for |
|---|---|
| `C:\dev\causal-map-extension\webapp\blog\whats-new.md` | the app's public changelog, one dated entry per user-facing change: read this before the git log, which runs to thousands of commits in four months |
| `C:\dev\qualia-edit-multi`, `C:\dev\qualia-client-multi`, `C:\dev\qsocial` (Qualia Workshops) | user-facing Qualia changes, new apps, launches; the README or recent commits say whether Workshops has launched |
| `content/publications.md` in this repo, or Zotero My Publications | papers, chapters and talks with their dates; already public |
| `C:\dev\causal-map-extension\rubicon\` and `C:\Users\Zoom\.claude\projects.md` (Rubicon row) | Rubicon's state |
| `C:\dev\causalmap-zotero` releases | plugin releases worth a sentence |
| `...\12 Papers and articles and conferences\` | accepted papers, conference dates, published articles |
| `...\19aCMgarden\content\` | new Garden pages and working papers worth linking |
| `C:\dev\IFRC26-dev\CLAUDE.md` and any other live consultancy `CLAUDE.md` | the current engagement, role and dates |
| `content/projects.md` in this repo | new rows since the last entry, which are already public |

Use `git log --since=<date> --no-merges --pretty="%ad %s" --date=short`.

## 3. Judge what goes in

- Public or safe only. Client findings, unannounced client names, revenue, staffing, anything from the CRM or a private client folder stay out. A project already listed on `content/projects.md` is public.
- Say nothing about a product feature Steve has not shipped to users, unless it is described as in testing.
- No invented numbers, dates or titles. Every fact traces to a source above, and anything you cannot trace gets dropped rather than softened.
- Four to seven items. Each one gets a bold lead-in and a short paragraph.

## 4. Write

Add a new `## Month Year` section directly under the intro paragraph, above the previous section. Keep the last six sections and delete anything older, so the page stays about two years long.

House style applies: British English, no em dashes, no boosterism, verbs over nominalisations, no rule-of-three lists, no closing sentence that ties a bow. Run the global `style-review` skill over the new section before showing it to Steve.

What Steve changed in the December 2026 draft, to get right first time:

- **Give each co-author's role, lead author first.** Not "with Jutta Engelhardt and me as authors" but Jutta as lead author and Steve as senior analyst. This is a personal page, so a light self-deprecating touch fits ("yours truly").
- **Leave out admin the reader does not need**, such as when a contract ended.
- **Date Steve's own projects from when he started work on them, and frame them as his work in progress** ("Since September I have been working on Rubicon"), never from a release commit as if it were a product launch.
- **Report; do not recruit.** He cut a "here is how to join" link to an event page. Link a page when it is the thing reported, not as a call to action.
- **Upcoming events take the future tense** ("I will run").

## 5. Build, show, push

1. `npx quartz build` and check the page renders and the sidebar entry is there (`news` is first in the `sortFn` order array in `quartz.layout.ts`).
2. Show Steve the new section in chat as bullets and name every claim he should check.
3. Commit. Push only once he has said yes, since this publishes to pogol.net.

## 6. Reset the tracker

Rename the tracker file in this repo root so its `xh-` date is four months after today, for example `xkTODO refresh the blog news page xpCLAUDE xh-2027-04-16.md`. That hide-until date is the whole schedule: the SessionStart hook surfaces the file in this repo once the date passes, and hides it before then. Commit the rename with the news entry.
