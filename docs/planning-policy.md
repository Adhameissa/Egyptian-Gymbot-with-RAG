# Planning policy

The planner is intended for general fitness education for adults. It uses a
curated starter list in `data/planner_exercises.csv` and the equipment and
difficulty fields in the exercise catalog. The larger catalog remains available
for lookup. The starter list has not received independent clinical review.

The app limits direct sets per muscle group to the configured weekly ranges.
The beginner, intermediate and advanced caps are 8, 12 and 16 direct sets
respectively, with a lower cap for advanced core work. It limits sets per
exercise and provides at least 120 seconds of rest for compound moves and
60 seconds for other moves. These are conservative project defaults and
planning heuristics. Indirect work is not counted in these totals.

The app prioritizes compound movements before isolation and core work, offers
an example weekly schedule, and suggests gradual progression. Users should
adjust load and schedule to their ability and recovery. The app does not
measure technique, effort, recovery or medical status.

The policy draws on the general principles in the
[ACSM resistance training position stand](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)
and [WHO physical activity guidance](https://www.ncbi.nlm.nih.gov/sites/books/NBK566046/).
Those sources do not establish these exact caps for every individual.

Personalized plans are withheld in the interface for users under 18 or who
report a medical condition, pregnancy, breastfeeding or an eating disorder
history. The interface directs them to a qualified healthcare professional.
Food values and dietary tags remain estimates and cannot verify allergens.
The merged catalog has 199 entries with unrecorded sources among 265 distinct
food names. Establish preparation-specific provenance and ingredient information
before relying on these entries for public nutrition guidance.

Before public production deployment, have qualified nutrition and exercise
professionals review the catalog, policies, limitations and representative
plans. Validate with independent users and held-out bilingual questions.
Monitor failures, maintain source records, and repeat the checks after data
changes. The included automated tests provide regression coverage and cannot
establish clinical safety or effectiveness.
