# Why each scoring mark was chosen

**Status:** the three changes below were accepted by Alfred and adopted on December 31, 2026. See `AMENDMENTS.md` for the results. The rest of this file is as Pep wrote it beforehand.

Written by Pep on December 31, 2026, for Alfred and Jason to approve or change. This is the third version. It corrects the business benchmark after Alfred's review.

**What I can honestly say about the original choice.** I set the marks as round numbers before scoring any state. I recorded no reason for each one, and I used no outside standard. The reasons below were written after the results were known. They test the marks; they are not the original reasoning.

**One rule for all 12 measures**

- **100 points** is a round number near the best level White residents reach in any of the 50 states. It means conditions some Americans already live in. Washington, D.C. is left out because its White residents are far above every state on several measures.
- **0 points** is a round number at or beyond the worst figure for Black residents in any state, so no state falls off the scale.

Nine marks pass as they are. Three need a change.

| Measure | 0 and 100 marks | Reason | Recommendation |
|---|---|---|---|
| Income, price-adjusted | $20,000 and $100,000 | 100 is near the best White state figure, $110,619 in Maryland. 0 is well below the lowest Black state figure, $44,373. | Keep |
| Poverty | 40% and 5% | 100 is near the best White state figure, 6.3% in Connecticut. 0 is just beyond the worst Black state figure, 34.4%. | Keep |
| Jobs, age 16 to 64 | 40% and 85% | 100 is near the best White state figure, 81.5% in South Dakota. 0 is below the lowest Black state figure, 52.9%. | Keep |
| Homeownership | 10% and 80% | 100 is near the best White state figure, 81.5% in Delaware. 0 is just below the lowest Black state figure, 12.7%. | Keep |
| Bachelor's degree | 5% and 50% | 100 is near the best White state figure, 52.3% in Colorado. 0 is below the lowest Black state figure, 16.7%. | Keep |
| Life expectancy | 65 and 85 years | 100 is a little above the best White state figure, 81.8 years in Hawaii. 0 is below the lowest Black state figure, 68.8 years. | Keep |
| Infant deaths per 1,000 births | 15 and 2 | 100 is near the best White state figure, 2.7 in New Jersey. 0 sits at the worst Black state figure, 15.0 in Wisconsin. | Keep |
| No health insurance | 30% and 0% | 100 is near the best White state figure, 1.8% in Massachusetts. 0 is beyond the worst Black state figure, 20.6%. | Keep |
| Voted | 30% and 80% | 100 is near the best White state figure, 78.9% in Oregon. 0 is below the lowest Black state figure, 38.1%. | Keep |
| Homicide per 100,000 | 60 and 0 | 100 is near the best White state figure, 1.0 in Massachusetts. Missouri, at 62, falls past the 0 mark. | **Change 0 mark to 65** |
| Prison per 100,000 | 2,000 and 100 | Five states fall past the 0 mark, and the worst is Montana at 3,045. The best White state figures are 47 in New Jersey and 49 in Massachusetts. | **Change to 3,100 and 50** |
| Black-owned firms per 1,000 residents | 0 and 18 | 18 fails the rule. On matching definitions, the best White state figure is 31.2, in Wyoming, and the White rate nationally is about 19.7. The 0 mark is the lowest possible value. | **Change 100 mark to 30** |

**What the changes would touch.** Only the explorer's matches and the combined score use these three measures. The shared and material scores do not. I have not run the new marks, so the choice can be made on the rule and not on who moves up or down. By arithmetic alone, scores on prison and homicide would generally rise, and scores on Black-owned firms would fall in every state.

**What changed from 35 to 30.** The earlier version divided White-owned firms by people who are White alone, which gave California 34.4. The Black rate divides by people who are Black alone or with another race. The business survey also counts a firm under every race its owner chose ([Census Bureau methodology](https://www.census.gov/programs-surveys/abs/technical-documentation/methodology/2024.html)), so that wider definition is the right match. On it, California is 23.7 and Wyoming is highest at 31.2, then Montana at 29.6.

**How solid is 50 for prison?** New Jersey's 47 is not confirmed. The state's [own January 1, 2024 report](https://www.nj.gov/corrections/pdf/offender_statistics/2024/By_Race-Ethnicity_2024.pdf) counts 2,908 White people, which would be 61 per 100,000. That count does not separate Hispanic people, and 16 percent of records have another race or none. Massachusetts supports the mark without New Jersey: the federal count gives 49, and the state's [own January 1, 2024 count](https://www.mass.gov/doc/institutional-fact-cards-january-2024/download) of 2,395 White people, with Hispanic people counted separately, gives 51.

**One thing to know about 18.** It equals Wyoming's recorded figure for Black-owned firms, which is too imprecise to score. I have no record of whether that is where it came from.

**How to adopt.** Agree the marks first, record them as a dated amendment, then run the scores and publish the results before and after.

**Limits of the new benchmarks**

- Prison: White, not Hispanic people in state and federal prison on December 31, 2023 ([Bureau of Justice Statistics](https://bjs.ojp.gov/document/p23st.zip)), divided by White, not Hispanic residents in the 2020-2024 Census survey. People with no race recorded are not counted.
- Firms: White-owned firms with employees from the [2024 Annual Business Survey](https://www2.census.gov/programs-surveys/abs/data/2024/AB2400CSA01.zip), divided by residents who are White alone or with another race ([Census table B02008](https://data.census.gov/table/ACSDT5Y2024.B02008)). Black figures use the matching table, B02009.
- State-by-state prison and business figures are in `white_benchmarks.csv`.
- All other White figures use the same tables and years as the Black figures in `state_inputs.csv`, for White, not Hispanic residents.
- These benchmarks need Alfred's independent check.
