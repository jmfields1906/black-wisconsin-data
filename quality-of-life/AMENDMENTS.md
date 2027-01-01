# Amendments to the scoring rules

## Amendment 1, December 31, 2026

Proposed by Pep, accepted by Alfred, approved by Jason M. Fields on condition of Alfred's acceptance. The marks were agreed before the official scores were rerun. Claude had posted a trial of the prison and homicide marks, with firms at 18, at Alfred's request.

| Measure | 0 and 100 marks before | After | Alfred's reason |
|---|---|---|---|
| Homicide per 100,000 | 60 and 0 | 65 and 0 | The revised scale includes Missouri's reported rate of about 62. |
| Prison per 100,000 | 2,000 and 100 | 3,100 and 50 | It separates the five states previously tied at zero. Massachusetts is 49.2 from the federal count and 51.1 from the state count. |
| Black-owned firms per 1,000 | 0 and 18 | 0 and 30 | Wyoming's 31.2 is a reasonable reference for a rounded mark of 30. |

Claude matched the firm counts to the Census Bureau's 2024 Annual Business Survey file, including Wyoming's 16,823.

**What did not change:** the shared and material scores, every place on them, which figures are scored, and the 25 places with all 12 measures.

**Combined score, before and after, for the 25 places with all 12 measures**

| Place | Before | After | Change | Place before | Place after | Range after |
|---|---|---|---|---|---|---|
| Maryland | 61.8 | 60.6 | -1.2 | 1 | 1 | 58.0 to 63.4 |
| New Jersey | 56.7 | 56.1 | -0.6 | 2 | 2 | 53.2 to 59.0 |
| Massachusetts | 56.3 | 54.8 | -1.5 | 3 | 3 | 50.8 to 58.6 |
| Virginia | 54.4 | 54.0 | -0.4 | 4 | 4 | 52.0 to 55.8 |
| New York | 53.3 | 52.3 | -1.0 | 5 | 5 | 50.1 to 54.3 |
| Georgia | 51.6 | 51.1 | -0.5 | 6 | 6 | 49.6 to 52.6 |
| California | 51.3 | 51.0 | -0.3 | 7 | 7 | 49.2 to 52.8 |
| North Carolina | 49.6 | 49.0 | -0.6 | 8 | 8 | 46.6 to 51.3 |
| Florida | 47.6 | 47.2 | -0.4 | 9 | 9 | 45.5 to 48.9 |
| Texas | 46.7 | 47.2 | +0.5 | 10 | 9 | 45.3 to 49.1 |
| Pennsylvania | 43.3 | 44.4 | +1.1 | 12 | 11 | 41.3 to 47.3 |
| South Carolina | 44.2 | 44.3 | +0.1 | 11 | 12 | 42.1 to 46.3 |
| Mississippi | 43.0 | 43.9 | +0.9 | 13 | 13 | 42.4 to 45.4 |
| Nevada | 42.9 | 43.5 | +0.6 | 14 | 14 | 39.8 to 47.1 |
| Kansas | 40.8 | 42.4 | +1.6 | 16 | 15 | 38.1 to 46.5 |
| Illinois | 41.5 | 42.0 | +0.5 | 15 | 16 | 39.0 to 44.7 |
| Michigan | 40.5 | 41.6 | +1.1 | 17 | 17 | 39.2 to 44.0 |
| Ohio | 40.0 | 41.2 | +1.2 | 18 | 18 | 38.8 to 43.5 |
| Tennessee | 39.5 | 40.1 | +0.6 | 19 | 19 | 37.3 to 42.9 |
| Alabama | 38.2 | 39.3 | +1.1 | 20 | 20 | 37.4 to 41.2 |
| Missouri | 37.7 | 37.8 | +0.1 | 21 | 21 | 34.1 to 41.4 |
| Kentucky | 35.5 | 37.0 | +1.5 | 24 | 22 | 32.7 to 41.1 |
| Louisiana | 35.6 | 37.0 | +1.4 | 23 | 22 | 35.2 to 38.8 |
| Indiana | 36.0 | 36.9 | +0.9 | 22 | 24 | 32.1 to 40.2 |
| Arkansas | 28.4 | 31.1 | +2.7 | 25 | 25 | 27.4 to 34.4 |

Equal scores share a place. These come from a full run of `build_index.py` on fresh downloads, December 31, 2026.

**Robustness, 5,000 random changes of up to 25 percent of each scale:** Maryland stayed first on the combined score every time, as before. Arkansas stayed last in at least 9 of 10. Wisconsin stayed last on the material score every time. No place sits at 0 points on homicide or prison now. Wisconsin is still at 0 on infant deaths.

## Amendment 2, January 1, 2027

Proposed by Alfred, built by Claude, approved by Jason M. Fields. Pep also tested three and four elections and found they give no more places than two.

**The change:** turnout becomes the equal average of the November 2020 and November 2024 presidential elections, for Black alone citizens age 18 and over. The label is "Average reported turnout, 2020 and 2024 presidential elections." Both elections must be published. The 12-measure rule, the 12.5-point limit, the scoring marks and every other measure stay the same. The limit is checked before rounding.

**When this was decided:** the two-election test was written into `test_plan.json` before it was run. This proposal came after the results were known, including Wisconsin's.

**Result:** 30 places have all 12 measures, up from 25. Arizona, Minnesota, Oklahoma, Washington and Wisconsin join. None are lost. Iowa clears turnout and still has no firms figure.

| Place | Before | After | Change | Place before, of 25 | Place after, of 30 | Range after |
|---|---|---|---|---|---|---|
| Maryland | 60.6 | 61.5 | +0.9 | 1 | 1 | 59.9 to 63.1 |
| New Jersey | 56.1 | 56.4 | +0.3 | 2 | 2 | 54.6 to 58.2 |
| Virginia | 54.0 | 54.0 | +0.0 | 4 | 3 | 52.6 to 55.4 |
| New York | 52.3 | 52.7 | +0.4 | 5 | 4 | 51.5 to 53.9 |
| Minnesota | none | 52.6 | new | none | 5 | 49.5 to 55.5 |
| Massachusetts | 54.8 | 51.8 | -3.0 | 3 | 6 | 48.8 to 54.5 |
| Georgia | 51.1 | 51.6 | +0.5 | 6 | 7 | 50.6 to 52.6 |
| California | 51.0 | 51.1 | +0.1 | 7 | 8 | 49.9 to 52.2 |
| Washington | none | 50.9 | new | none | 9 | 46.8 to 54.7 |
| Arizona | none | 50.5 | new | none | 10 | 47.2 to 53.8 |
| North Carolina | 49.0 | 49.4 | +0.4 | 8 | 11 | 47.9 to 50.8 |
| Florida | 47.2 | 47.9 | +0.7 | 9 | 12 | 46.8 to 49.0 |
| Texas | 47.2 | 47.7 | +0.5 | 9 | 13 | 46.5 to 48.9 |
| Pennsylvania | 44.4 | 45.1 | +0.7 | 11 | 14 | 43.2 to 46.8 |
| Mississippi | 43.9 | 44.2 | +0.3 | 13 | 15 | 43.1 to 45.3 |
| South Carolina | 44.3 | 44.0 | -0.3 | 12 | 16 | 42.4 to 45.5 |
| Nevada | 43.5 | 43.8 | +0.3 | 14 | 17 | 41.1 to 46.3 |
| Tennessee | 40.1 | 43.3 | +3.2 | 19 | 18 | 41.6 to 45.0 |
| Illinois | 42.0 | 42.4 | +0.4 | 16 | 19 | 40.7 to 44.1 |
| Kansas | 42.4 | 42.2 | -0.2 | 15 | 20 | 38.5 to 45.6 |
| Michigan | 41.6 | 41.8 | +0.2 | 17 | 21 | 40.2 to 43.3 |
| Ohio | 41.2 | 40.9 | -0.3 | 18 | 22 | 39.4 to 42.3 |
| Missouri | 37.8 | 40.1 | +2.3 | 21 | 23 | 37.8 to 42.3 |
| Alabama | 39.3 | 39.8 | +0.5 | 20 | 24 | 38.2 to 41.2 |
| Kentucky | 37.0 | 39.7 | +2.7 | 22 | 25 | 36.4 to 42.8 |
| Indiana | 36.9 | 38.8 | +1.9 | 24 | 26 | 35.7 to 40.8 |
| Louisiana | 37.0 | 37.8 | +0.8 | 22 | 27 | 36.5 to 39.2 |
| Oklahoma | none | 33.4 | new | none | 28 | 29.7 to 36.8 |
| Arkansas | 31.1 | 31.5 | +0.4 | 25 | 29 | 29.0 to 34.0 |
| Wisconsin | none | 28.7 | new | none | 30 | 22.4 to 31.0 |

Equal scores share a place. These come from a full run of `build_index.py` on fresh downloads, December 31, 2026. No other figure changed, and no shared or material score changed. Some ranges moved slightly because the random draws start over.

**Is it fair to treat the two surveys as separate samples?**

- Both tables use 90 percent margins.
- A Census [accuracy statement](https://www2.census.gov/library/publications/2017/demo/p60-259sa.pdf) for income reports from the same survey says to assume zero correlation between years that are not back to back. The [voting survey's own document](https://www2.census.gov/programs-surveys/cps/techdocs/cpsnov24.pdf) gives no number for 2020 and 2024. So this is a reasonable assumption, not a confirmed one.
- How much correlation each new place could have before it went over the limit: Arizona 0.97, Minnesota 0.86, Oklahoma 0.81, Wisconsin 0.65, Washington 0.33. Iowa's is only 0.06, but Iowa is not scored.
- At a correlation of 0.50, Washington drops out (margin 13.2) and the other 29 places stay, including Wisconsin (margin 11.9). Alfred checked this separately.
- Kansas has a score now and would lose it above 0.55, sooner than Wisconsin.
- The page states this assumption under "How it works."

**What to weigh**

- **Wisconsin's 28.7 is a ceiling.** Race was not recorded for 3,831 of 22,418 people in its prisons, so the true prison rate is likely higher and the score lower. Indiana has the same problem on a smaller scale. The page says so beside both scores.
- **Wisconsin is lowest of 30, but not clearly apart.** Its range overlaps those of Arkansas and Oklahoma. Under one of the other sets of marks tested, Arkansas is lowest instead.
- **An average can hide a real change.** Turnout moved by more than its margin of error between the two elections in Connecticut, D.C., Massachusetts, Missouri, Oregon and Tennessee. Massachusetts loses 3.0 points and Tennessee gains 3.2.
- **It is not one larger survey.** It is two published rates averaged. People also tend to over-report voting.

**Still missing a measure:** the other 21 places. Each one's missing measures are in `state_inputs.csv`.
