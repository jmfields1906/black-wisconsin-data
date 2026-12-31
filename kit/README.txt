BLACK WISCONSIN DATA PACKAGE
Checked December 31, 2026

START HERE
Black_Wisconsin_Data_Inventory.xlsx   everything in one workbook
sources.csv                           269 sources with links, API addresses, keys and test results
data/                                 the extracted tables, one CSV each

TO UPDATE THE FIGURES
1. Install Python 3 from python.org if it is not already on the computer.
2. Open a command window in this folder.
3. Run:  python refresh_data.py
It rewrites the files in data/. No keys are needed. A full run takes several minutes. The unemployment service has a daily limit; if it is reached, run  python refresh_data.py bls  the next day. If a source does not answer, the old file is kept and the name is listed at the end.
To update one part, name it:  python refresh_data.py hmda
To check every link:          python refresh_data.py links
The workbook does not change by itself. It is a copy as of the date above.

HOW EACH TABLE CONNECTS
black_wisconsin_measures.csv      acs         bulk download   yearly
diaspora_census_survey.csv        acs         bulk download   yearly
diaspora_black_by_birthplace.csv  people      bulk download   yearly
diaspora_2020_census.csv          census2020  bulk download   once a decade
black_owned_businesses.csv        business    bulk download   yearly
home_loans.csv                    hmda        API             yearly
adult_health_survey.csv           brfss       API             yearly
school_reading_math.csv           naep        API             every two years
wisconsin_unemployment_monthly    bls         API             monthly, all residents
refugee_arrivals.csv              by hand     published PDF   monthly
green_cards.csv                   by hand     published Excel yearly
births_and_infant_deaths.csv      births      bulk download   yearly
deaths.csv                        deaths      bulk + API      yearly
chronic_disease.csv               disease     API             yearly
cancer.csv                        cancer      published export yearly
asthma_lung_lead.csv              tracking    bulk download   yearly
vaccination.csv                   vaccines    API             yearly
clinical_trials_open.csv          trials      API             daily
clinical_trials_race.csv          trials      API             daily
child_care.csv                    childcare   bulk download   yearly
child_care_supply.csv             supply      bulk download   state directory, any time
child_care_subsidy.csv            supply      published table monthly
child_care_prices.csv             by hand     published PDF   yearly
citizenship_ancestry_language.csv nationality bulk download   yearly
jobs_and_careers.csv              work        bulk download   yearly
job_levels_large_employers.csv    joblevels   bulk download   yearly
families_and_couples.csv          families    bulk download   yearly
homelessness.csv                  homeless    bulk download   yearly
churches_and_faiths.csv           churches    bulk download   once a decade
adult_sexual_orientation.csv      orientation bulk download   yearly, large files
published_health_family_figures   by hand     reports         as each report comes out
link_check.csv                    links       check           any time

WHAT EACH ROW CARRIES
Every figure row has its period, place, source link, source_id, kind of measure, population counted, connection and last successful update.
The updater changes the last-update date only when a source answers.
Links go to the exact table where the publisher has one; otherwise to the release page plus the exact data file or API address.

MATCHING LISTS
source_id is permanent. match_key is the cleaned web address; use it to find repeats across lists.
submitted_by shows whose list a row came from.

RULES FOR PUBLISHING
Identity, birthplace, ancestry, arrivals and green cards are separate counts. Do not add them.
Do not publish rows marked "not reliable." Add a note to rows marked "use with care."
Refugee and green card tables do not state race.
Child care supply, prices and subsidy totals do not state race. The state directory also lists programs in other states; they have their own row and are not in the Wisconsin total. Church counts do not state members' race.
Trial rows are Wisconsin counts only where "all sites in Wisconsin" is Yes.

ADDING TO THE EXISTING PROJECT
resources_new_rows.csv     244 new listings in the resources.csv layout
figures_candidate_rows.csv 114 figures in the figures.csv layout, not already covered by build.py
figures_for_platform_2.csv 32 newer figures in the figures.csv layout
tables_for_platform.csv    64 rows in the tables.csv layout: caresupply, careprices, churches
make_platform_rows.py      remakes those two files; run it after refresh_data.py
sources_alfred.csv         Alfred's source list, unchanged; the platform build needs it
notes_for_platform.txt     wording corrections and figures where two sources differ
Older file names and columns did not change. The new tables are additions.
Review these, then paste the rows you want. The project files were not changed.
