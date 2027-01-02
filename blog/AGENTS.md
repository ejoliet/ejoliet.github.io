# Blog — agent contract

This folder is Emmanuel Joliet's public blog at https://ejoliet.github.io/blog/
Any agent (Codex, Claude Code, Glint, …) updating it follows this contract.
Research happens in private lab repos; this folder holds only the curated,
public copy. Publishing = merging to `master` of `ejoliet/ejoliet.github.io`.

## Add or update a post

1. Create `blog/<slug>/index.html` — self-contained HTML (inline CSS/JS,
   embedded or post-local assets; no external dependencies). Required in
   `<head>`: `<title>`, meta description, canonical
   `https://ejoliet.github.io/blog/<slug>/`, Open Graph tags, RSS alternate
   link to `../feed.xml`. Header links back to `../` (blog index).
2. Reproducibility bundle in `blog/<slug>/code/` when the post makes
   data/code claims: scripts, small result tables, `code/README.md`
   (sources + how to run). Link it as `code/README.md` — never bare
   `code/` (GitHub Pages has no directory listing).
3. Add one entry to `blog/posts.json`:
   `{"slug", "title", "date": "YYYY-MM-DD" (publication date),
   "categories": [...], "series": "..." (optional), "summary": "..."}`
   Summary must come from the post itself — do not invent claims or numbers.
4. Regenerate: `python3 blog/build_blog.py`
   Then validate: `python3 blog/check_blog.py` — must exit 0.
5. Commit on a branch (`blog/<slug>`), open a PR, and let Emmanuel or
   Glint merge. Direct pushes to `master` only when Emmanuel explicitly
   asks for that post. Commit message: `blog: add <slug> — <title>`.

## Never publish

- Links to private repositories (e.g. `ejoliet/roman-ssc-labs`), private
  branch names, or "Draft" labels.
- Working logs, forum drafts, credentials, tokens, internal URLs, local
  paths, or unpublished/proprietary data. When in doubt, leave it in the
  lab repo and ask Emmanuel.
- Hand-edits to generated files: `blog/index.html`, `blog/feed.xml`,
  `blog/categories/**` — change `posts.json` or `build_blog.py` instead.

## Categories

Reuse existing categories from `posts.json` before inventing new ones.
Current vocabulary: `Roman`, `Datasets`, `Field notes`. A new category
needs a reason a reader would browse by it.

## After merge

Verify live: `/blog/`, `/blog/<slug>/`, its category page, `/blog/feed.xml`,
and `code/README.md` if present. Report the URLs to Emmanuel. A merged PR
is not proof Pages deployed — check the actual pages.

## Access routes (per machine)

- Public clone/read: anyone, no auth.
- Push: Emmanuel's SSH key (e.g. on obiwan), the Muse GitHub connector
  via Glint, or Codex Cloud PRs if that repo is connected there.
  Do not assume `gh` CLI auth works — check `gh auth status` first.

## Cloudflare Pages and newsletter

The standalone blog at https://blog.626733.xyz/ builds from master with
`python3 blog/build_pages.py` in a clean checkout. The output directory is
`dist/`. Retain the GitHub URLs in source and existing RSS item identifiers.
Check the new article, its assets and feed on both domains after publication.
The preprint series hub is intentionally outside the dated article list.

To prepare the latest completed Sunday through Saturday issue, run Weekly
Field Notes in GitHub Actions on master and copy the run summary. It also
runs when the digest tooling changes for verification. No weekly schedule
or subscriber delivery is configured. Local preview from the repo root:
`python3 .github/field_notes.py`.

If Git delivery is delayed, the Cloudflare Pages Function in published.mjs
refreshes the index, feed, and categories from the public GitHub Pages blog
and serves newly listed articles missing from dist/. Existing bundled posts
are served statically. After edits to an existing post, compare the Pages
production deployment against master and retry the build if needed.
Run `node --test .github/test-blog.mjs` to exercise a missed build.
