# Black Wisconsin Data Project

A platform of [The Fields Institute](https://www.fieldsinstitute.org/). It measures Black Wisconsin first against itself: over time, county to county, and next to Black residents statewide and nationwide. Other groups are optional.

No Census key or other password is needed.

## On a Windows computer
- **Build the page.bat** makes `index.html` from the numbers in this folder.
- **Update everything.bat** gets the newest numbers from the official sources, then builds the page. If a source fails, its old numbers are kept.

## What each file holds
| File | What it is | How it changes |
|---|---|---|
| `census.json` | Census and home loan figures for every county | Automatic |
| `figures.csv` | School, health, business, jobs and prison figures | School, business, jobs, survey and test score rows are automatic. The rest are by hand |
| `diaspora.csv` | Identity, birthplace, ancestry, arrivals and green cards | Automatic, except the 2020 Census counts, refugee arrivals and green cards |
| `tables.csv` | Causes of death and the infant death trend | By hand, once a year |
| `more.json` | Industry, loan trend and birthplace tables | Automatic |
| `people.json` | Professions, employers, citizenship, languages and children | Automatic, from `update_people.py` |
| `trials.json` | Health studies recruiting in Wisconsin | Automatic, from `refresh_trials.py` |
| `lists.json` | Longer tables on each topic page | Automatic, from `kit_extra.py` |
| `kit/` | Pep's connection kit: 269 sources, data tables and their updater | `kit/refresh_data.py`, run by the main updater |
| `kit_merge.py` | Moves figures from `kit/data` into the files above | Run by the main updater |
| `quality-of-life/` | The Black Quality of Life Explorer: Pep's state scores, the page and its rules. World averages are kept here but not shown | `quality-of-life/build_index.py`, run by `update.py`. Publishing copies `quality-of-life/site` |
| `newest.json` | The 20 one-year Census figures and the population estimate on the home page | `update_newest.py`, which uses `pull_current.py`. Only the figures it lists reach the site |
| `more_sources.csv` | Second links, for figures that use more than one report | By hand |
| `colleges.csv` | Technical college enrollment | By hand, once a year |
| `resources.csv` | Help listings and other data sites | By hand. Update `checked` when you confirm one |
| `sources.csv` | The Sources page: links, update method, dates | Dates are automatic. Add a row for each new source |

Open the CSV files in Excel and save them as CSV. To add a figure, copy a row in `figures.csv`. The section names and the platform name are at the top of `build.py`.

Keep identity, birthplace, ancestry and arrival counts separate. They overlap, so never add them together.

## Put it online at data.fieldsinstitute.org
1. Put these files in a public GitHub repository.
2. Settings > Pages > Source: GitHub Actions.
3. Actions > Publish the platform > Run workflow. After that, every merge to `main` publishes.

On the 5th of each month, `refresh.yml` gets the newest numbers and opens a pull request, or an issue with a link to make one, listing old and new figures, including the longer tables (`review.py`). To check the report after changing it, run `python -m unittest discover tests`. **Nothing reaches the live site until a person merges it.** If a source fails, its old numbers are kept and it is listed.

To set up the address:
4. In Pages settings, set the custom domain to `data.fieldsinstitute.org`. Add the CNAME record GitHub shows wherever the domain's DNS is managed.
5. In Squarespace, add a menu link to https://data.fieldsinstitute.org/.

## IMPLAN
`implan_import.py` (from Alfred's kit) downloads IMPLAN data for organizations with a license and API access. Its output goes in `private/`, which is kept out of Git. Check the license before publishing anything from it. It has not been tested against the live service.
