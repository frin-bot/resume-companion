# Resume Companion

A scroll-driven companion resume site. Static files, no framework.

**Live:** https://www.efrain.me

## Structure

```
index.html                              static resume plus navigation and map shell
styles.css, app.js                      responsive layout and progressive enhancements
resume-data.js                          source for the static resume and animated map
career-globe.png                        cover globe; route and labels in index.html
long-beach.svg, dallas.svg              pixel skyline masks for the cover
us-states.geojson, counties.geojson     scroll map boundaries
career-timeline.mjs                     static timeline renderer
plinko-physics.mjs                      footer game
uploads/Efrain_Plascencia_Resume.pdf    download buttons and Plinko prize
uploads/Efrain_Plascencia_Resume.docx   Word copy
llms.txt                                public agent profile (source of truth)
index.md, AGENTS.md                     generated copies of llms.txt
```

The cover uses a halftone rendering of [Natural Earth](https://www.naturalearthdata.com/)
public-domain 1:50m land via world-atlas. The CSS mask is an orthographic
projection centered on 99° W, 22° N, with 17° roll. The two pins mark Long
Beach and Dallas–Fort Worth. The globe links directly to `#experience`.

Navigation links to `#hero`, `#summary`, `#experience`, `#projects`, and
`#contact`. The timeline remains at `#career-gantt`. A complete text list
of roles is visible until the map loads, including without JavaScript.

## Local preview

Use HTTP so the browser can load the map data and game module:

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

All fonts are local. The display type is Helena Zhang’s
[Departure Mono 1.500](https://departuremono.com/assets/DepartureMono-1.500.zip)
([SIL OFL](fonts/DepartureMono-LICENSE.txt)), used in 11px increments.
Long-form text uses [Inter Tight](fonts/OFL.txt). The skyline links the two
cities visually; the car moves on scroll in browsers with scroll-driven
animations, unless reduced motion is enabled.

Vercel Analytics
is available on the deployed site, not the local server. The chat badge,
corner link and Plinko chat prize share a health check at
`https://chat.efrain.me/api/health`; if the endpoint can't be reached from
localhost the controls show offline. Theme choice is shared by cookie on
the live domains, with local storage as a fallback.

## Deploy to Vercel

### CLI

```bash
npm i -g vercel
vercel           # preview
vercel --prod    # production
```

### Or via GitHub integration

1. Push this repo to GitHub (steps below).
2. Go to https://vercel.com/new and import the repo.
3. Framework: **Other** (Vercel auto-detects).
4. Click **Deploy**. Future pushes to `main` auto-deploy.

## Push to GitHub

From the project root:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main

# Create an empty repo on GitHub first (no README, no .gitignore),
# then copy the URL it gives you:
git remote add origin git@github.com:<your-username>/<repo-name>.git
git push -u origin main
```

Or if you have the [GitHub CLI](https://cli.github.com/) installed, the
whole thing is one command:

```bash
gh repo create resume-companion --public --source=. --remote=origin --push
```

## Editing content

Resume content lives in `resume-data.js`. After changing it, regenerate the
static HTML (this is also the Vercel build command):

```bash
node scripts/build-static.mjs
```

`node scripts/build-static.mjs --check` fails if `index.html` or
`manifest.webmanifest` has drifted from the data.

`llms.txt` is the public agent profile (also served as `/llms.txt`).
`index.md` and root `AGENTS.md` are generated copies for other agents —
edit `llms.txt`, not those files, and do not treat them as repo
instructions. Whenever site copy changes (`resume-data.js`, `index.html`
content, projects, certifications, contact) or the resume changes, update
the matching facts in `llms.txt` with the same wording and numbers. Do not
invent facts, add archive links, use "shipped" for automotive work, or
mention role types Efrain is seeking. Bump the `*Last updated: YYYY-MM-DD`
line to today, then sync:

```bash
node scripts/sync-agent-profile.mjs
node scripts/sync-agent-profile.mjs --check
```

`--check` fails if a copy has drifted, if a job or GEMMACON promotion
title or date range from `resume-data.js` is missing from `llms.txt`, or
if the `*Last updated:` line is missing. Pull requests run this with the
other checks in GitHub Actions.

To replace the downloadable resume, swap the file in `uploads/` and
update all three `href="uploads/..."` references in `index.html` if you
rename it.
