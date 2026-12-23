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

The [org profile](profile/README.md) links to humanfia.ai. Its `<picture>` chooses a light or dark
`humanfia-portfolio-*.svg`. For reduced motion it selects a matching `humanfia-poster-*.svg`
first: some browsers do not pass the preference through to SVGs embedded as images.

The 60-second loop follows the green dot from the H into a Python flow. A task fans out to
agents that build, test and review. A flat ribbon unfolds into three execution environments,
one budget splits across subflows, and a trace rewinds to a checkpoint before continuing on a
new branch. The camera pulls back from one worker to a network of machines. Eight short
project scenes follow before the green dot returns to the H.

The generator projects the 3D geometry into SVG polygons. The scenes share one SMIL clock
and overlap during transitions: a signal expands into the next scene or a panel sweeps across
on the mark's one-in-three diagonal. There are no scripts, web fonts or external assets.

The copy describes mechanisms, not results. It draws on
[Humanize 2: Flows as Programs for Large-Scale Agentic Work](https://github.com/humanfia/papers/blob/main/humanize-paper-v2.pdf).
Each subsequent scene illustrates one idea from its project's public documentation:

- [Flowverse](https://github.com/humanfia/flowverse): browse a catalogue of reusable Humanize flows.
- [RLCR](https://github.com/humanfia/humanize-rlcr): plan, build and review in a loop.
- [Flame-Chase](https://github.com/humanfia/flame-chase): pass work between fresh sessions through a shared repository.
- [HMA](https://github.com/humanfia/hma): alternate agents in a shared machine-learning workspace.
- [KDA](https://github.com/humanfia/papers/blob/main/kernel-design-agents.pdf): design and tune GPU kernels.
- [QDA](https://github.com/humanfia/qda): design quantization recipes for language models.
- [HOA](https://github.com/humanfia/hoa): reason about math and science Olympiad problems.
- [Humanize Proof Agents](https://github.com/humanfia/papers/blob/main/humanize-proof-agents.pdf): construct formal proofs in Lean.

Only add a project with a public paper or public main repository. Cite the source here and
review the wording in [the generator](tools/gen_portfolio.py); a paper alone does not imply open-source code.

The only live input is [the logo](https://humanfia.ai/logo.svg). If the mark or dot is missing,
generation stops before changing the profile. The [profile workflow](.github/workflows/profile.yml)
checks the site's latest deployment against `profile/.source-sha` every half hour and on manual
runs. It rebuilds unconditionally once a day, on a `humanfia-ai-deployed` dispatch or with `force`.

### Usage

```bash
python3 tools/gen_portfolio.py                    # both banners, posters and profile README
THEME=dark python3 tools/gen_portfolio.py         # one colour scheme (light|dark)
SITE=http://localhost:4173 python3 tools/gen_portfolio.py   # preview with a local logo.svg
python3 -m unittest discover -s tools -p 'test_*.py'
```

No secret is needed anywhere: the profile catches up with a deploy of humanfia.ai within about 40 minutes (the
half-hourly check, after the ten minutes it gives GitHub Pages to serve the deploy).

The `banner` workflow runs the generator's tests on every change to it.

## License

[Apache-2.0](LICENSE).
