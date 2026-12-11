---
title: "Run the MaiPai for StackChan site"
type: how-to
audience: developer
---

# Run the MaiPai for StackChan site

This folder is the public site for MaiPai for StackChan: a landing page, a docs site, an About page and a Legal notice, built from the shared `@maipai/docs-kit`. Build it with `bun install` and `bun run build`; the static site lands in `out/`.

## Build and preview

1. Run `bun install`.
2. Run `bun run dev` to preview on port 3030, or `bun run build` for the static export in `out/`.
3. Run `bun run serve` to open the built site on port 3031.

You know it worked when `out/index.html` exists and the build prints no star-check errors.

## Edit the landing page

- Change `features.json`: the hero text and one card per feature. Replace every `TODO` before publishing.
- The "Latest release" block comes from the newest released section of the repo's `CHANGELOG.md`. Nothing to edit.
- Replace `public/brand/logo-light.svg` and `logo-dark.svg` with the real logo from `brand/`. Never redraw it.
- Change `src/app/about/page.tsx` so the checks list matches the repo's `docs/VERIFICATION.md`.

## Publish docs pages

`bun run sync` copies pages from the repo's `docs/` folder. A file is a page only when its front matter has `type:` and `audience:`. A file with no front matter (a log, plan or bench note) is never published. A file with only one of the two fails the sync.

Before it copies anything the sync runs the docs gate from the org standards core, `std-v0.4.2`: the gate on this repo, the gate on each repo that owns a shared source folder, then the publish check on every file copied. A new violation stops the build and prints the page and the rule.

- The core is found through `MAIPAI_STANDARDS_DIR` (default: the `.github` checkout next to this repo). Without it the sync warns and continues for a local preview; add `--require-gate` (`bun scripts/sync-docs.ts --require-gate`) before publishing.
- A repo that already has old pages writes its baseline once: `bun "$STANDARDS_DIR/standards/bin/docs-gate.ts" . --write-baseline`, where `STANDARDS_DIR` comes from `bash ../.github/standards/bin/ensure-tag.sh std-v0.4.2`. Commit `docs/.docs-gate-baseline.json`. A new site has none.
- Fix a page, then run the gate with `--shrink` to drop its baseline entry. The baseline only shrinks.

## Include pages shared from another repo

Pages that several repos need live once, in one repo, and each site includes them at build time without copying them. Declare each shared folder in `docs-sources.json` next to `package.json`:

```json
{ "sources": [ { "from": "../bot/docs/user/shared", "into": "user/shared" } ] }
```

- `from` is a folder relative to this repo's root, so the other repo must be checked out beside this one.
- `into` is where the pages appear under `/docs`. Pages keep their folder shape and get a section in the sidebar.
- Shared pages follow the same rules as your own: front matter with `type:` and `audience:`. The gate runs on the repo that owns them (its own baseline applies), and the publish check runs on every shared file. The `from` folder must be inside a git checkout.
- A relative link from a shared page to another published page becomes a site link. A relative link to anything unpublished stops the sync; use a full web address.
- Two sources that publish the same address stop the sync. Change `into`.
- A missing `from` folder stops the sync with the path it looked for.

## Keep the chrome standard

The nav has one Docs link, a Sponsor link and a "View on GitHub" link. The footer has the legal notice link and the license line. The build fails if any source here contains a star count, a star button or code that reads star data from GitHub. Do not add per-site nav links; put extra links in `footerLinks` in `src/lib/site.ts`.

## Publish the site

Publishing is a local build and a push to the `gh-pages` branch. There is no workflow. For a project site set `DOCS_BASE_PATH=/<repo>` before building.

## Update the kit

The kit comes from `getmaipai/commons`, tag `docs-kit-vX.Y.Z`. Change the `file:` path in `package.json` to the new tag's worktree (`scripts/ensure-tag.sh docs-kit <tag>` in commons prints it), then run `bun install --force`. Every build copies the pinned kit into `.kit/` (git-ignored, never edited).
