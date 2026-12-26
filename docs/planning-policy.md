# Training planning policy

The planner provides general fitness education for adults. It selects from
the curated exercises and movement patterns in `data/planner_exercises.csv`,
filtered by the catalog's equipment and difficulty. The full exercise catalog
remains searchable. The curated list has not received independent clinical review.

## Weekly distribution

The planner starts with weekly direct-set budgets by experience and goal,
bounded by the ranges in `data/muscle_group_volume.csv`. It allocates two
working sets per exercise across the sessions that train the muscle group.
Each session has a total-set limit and a per-group limit. For example, an
intermediate four-day Upper/Lower plan can allocate two sets of a flat press
and two of an incline press on Upper A, then repeat those movement patterns
on Upper B. The individual exercise may differ with available equipment.

The planner favors complementary patterns such as horizontal and vertical
pulls, or a knee-dominant movement and a hip hinge. It avoids adding a bridge
when an appropriate hinge is available. Exercises remain stable across repeated
plan builds with the same profile. When the split provides only one exposure,
the planner can use complementary movements within the session. Equipment,
level, soreness filters and session limits can leave a muscle below target.
The plan reports shortfalls against the volume table.

The suggested weekdays reduce adjacent overlap in the planned primary muscle
groups where possible. Actual recovery and indirect work can differ. Compound
work comes before isolation and core work. Warm-up sets are separate from the
working-set totals. The weekly report counts each exercise toward its primary
group only, although compound exercises also involve other muscles.

Rest is at least 120 seconds for compound exercises and 75 seconds for other
exercises. The plan shows repetitions or timed holds, rest and an effort
suggestion for each exercise. RIR means repetitions in reserve. Increase load
gradually when the prescribed repetitions remain controlled. PHUL and PHAT
strength sessions use a lower repetition range for compound lifts. Circuit and
HIIT interval timing is outside this resistance-set planner.

## Evidence and limitations

The approach draws on the
[ACSM resistance training position stand](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/),
the [review of exercise variation](https://pubmed.ncbi.nlm.nih.gov/35438660/)
and the [volume and frequency meta-regression](https://pubmed.ncbi.nlm.nih.gov/41343037/).
Weekly volume matters, and the evidence suggests diminishing returns as volume
increases. Systematic variation can help cover different movement demands.
The exact two-set blocks, budgets and scheduling rules are project heuristics.
Research does not establish them as universally superior.

Personalized plans are withheld in the interface for users under 18 or who
report a medical condition, pregnancy, breastfeeding or an eating disorder
history. The interface directs them to a qualified healthcare professional.
The planner does not measure technique, recovery or medical status. Reported
pain requires appropriate professional advice.

Before public deployment, have qualified exercise professionals review the
catalog, rules and representative plans. Automated tests verify allocation
and constraints, and cannot establish clinical safety or effectiveness.

## Nutrition data

The merged food catalog has 199 entries with unrecorded sources among 265
distinct food names. Food values and inferred dietary tags remain estimates
and cannot verify allergens or cross-contact. Establish preparation-specific
provenance and ingredient information before public nutrition guidance.
