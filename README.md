# humanfia/.github

The organization's own repository: the profile on [github.com/humanfia](https://github.com/humanfia),
and what every humanfia repository inherits rather than copies.

## What is here

| Path | What it is |
| --- | --- |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md) | The default community health files. GitHub shows them for any repository of the organization that has no file of the same name. |
| [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/), [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md) | The default issue forms and pull request template, for any repository without an `ISSUE_TEMPLATE` folder or a template of its own. |
| [`profile/`](profile/) | The page GitHub shows on the organization's overview tab, with its banner. |
| [`tools/gen_portfolio.py`](tools/gen_portfolio.py) | Generates the profile from humanfia.ai, as below. |

A repository keeps its own copy of a health file only when what it says is particular to that
repository. A LICENSE, a README, a CODEOWNERS, a `dependabot.yml` and a `CITATION.cff` are not
inherited: each repository has its own.

## The banner

- `profile/README.md` is the page GitHub shows on the org's overview tab. It holds only the banner, a `<picture>`
  that picks the light or dark SVG with `prefers-color-scheme`, linked to humanfia.ai.
- `profile/humanfia-portfolio-{light,dark}.svg` is a film of about a minute, one per colour scheme, in flat
  constructivist planes: discs, wedges and bars on the logo's one-in-three diagonal, and block capitals, coloured the
  way humanfia.ai is: paper and ink almost everywhere, green as the one loud colour, cyan as its quiet second, and
  pink only for the NEW stamp. The dark banner stays dark from start to end. There is no 3D. Words are kept to names and
  numbers, and everything else is shown in motion. The green ball, the dot of the H, runs through every shot. Its sections:
  1. the mark and the headline
  2. the Humanize runtime: a stair of bars the ball falls through
  3. the flows: a counter, then each kind of loop acted out by shapes
  4. the projects
  5. the achievements: a counter, then each number spun onto a counter and drawn as shapes, new ones stamped
     NEW; the rest stamped onto a wall
  6. the people, on turning rings
  7. the address

  The browser plays it on one SMIL clock. There is no JavaScript and no web font, and the avatars are inlined.
- `profile/achievements.json` is the ledger of achievements. Every run adds each news post and home-page tile it
  has not seen, keeps those the site only stopped featuring, and drops one only when its post is gone (a 404
  or 410). So a new result reaches the banner with the next build, and no list of what to track is kept anywhere.
  Anything published in the last 14 days is broadcast first and stamped NEW. Those and the home page's tiles get
  a shot each, at least eight in all, and the rest go up on walls.
- `tools/gen_portfolio.py` reads the live sites and writes both SVGs and the README:
  - from humanfia.ai: the logo; the home page's headline and achievement tiles; the Projects menu and each
    project's page; the `/flows/` catalogue; `/news/feed.rss`, every post of which is an achievement; and About (and
    Team) for the people
  - from humanfia.ai/humanize/ (Humanize's own site, built from humanfia/humanize): the "how it fits together" bands

  A chapter whose source is missing (a 404 or 410, or markup without the parts it needs) is left out. Any other
  failure exits non-zero and changes nothing.
- `.github/workflows/profile.yml` checks every half hour whether humanfia.ai has deployed a commit the profile was
  not built from (`profile/.source-sha`), reading the site's public `deploy` runs with its own token, and runs the
  generator only if so. A run by hand checks the same way unless `force` is set. It runs the generator regardless
  daily and on a `humanfia-ai-deployed` `repository_dispatch`. It commits only when something under `profile/` changed, the ledger included.

### Usage

```bash
python3 tools/gen_portfolio.py                    # both banners
THEME=dark python3 tools/gen_portfolio.py         # one banner (light|dark)
SITE=http://localhost:4173 DOCS=http://localhost:5173/humanize python3 tools/gen_portfolio.py   # local previews
python3 -m unittest discover -s tools -p 'test_*.py'
```

No secret is needed anywhere: the profile catches up with a deploy of humanfia.ai within about 40 minutes (the
half-hourly check, after the ten minutes it gives GitHub Pages to serve the deploy).

The `banner` workflow runs the generator's tests on every change to it.

## License

[Apache-2.0](LICENSE).
