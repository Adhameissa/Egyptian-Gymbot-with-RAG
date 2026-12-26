"""Distribute working sets across scheduled sessions and purposeful movements."""
from collections import Counter
from itertools import combinations
import re


# These are project starting budgets for direct sets, subject to the volume
# table, available sessions, equipment and a per-session limit.
BUDGETS = {
    'Beginner': dict(Chest=6, Back=6, Legs=8, Shoulders=4, Arms=4, Core=4),
    'Intermediate': dict(Chest=8, Back=10, Legs=12, Shoulders=6, Arms=8, Core=6),
    'Advanced': dict(Chest=12, Back=12, Legs=16, Shoulders=8, Arms=12, Core=8),
}
SESSION_LIMITS = {'Beginner': 18, 'Intermediate': 22, 'Advanced': 24}
GROUP_LIMITS = {
    'Beginner': dict(Chest=4, Back=4, Legs=6, Shoulders=4, Arms=4, Core=4),
    'Intermediate': dict(Chest=6, Back=6, Legs=8, Shoulders=4, Arms=4, Core=4),
    'Advanced': dict(Chest=6, Back=6, Legs=8, Shoulders=6, Arms=6, Core=6),
}

# Alternate the first-choice movement across exposures. Further blocks fill
# complementary roles in the same session when weekly volume calls for them.
ORDERS = {
    'Chest': [('chest_flat', 'chest_incline', 'chest_fly'),
              ('chest_incline', 'chest_flat', 'chest_fly')],
    'Back': [('back_row', 'back_vertical', 'back_lat_row', 'back_scapular'),
             ('back_vertical', 'back_row', 'back_lat_row', 'back_scapular')],
    'Legs': [('leg_squat', 'leg_hinge', 'leg_bridge', 'leg_calf', 'leg_curl', 'leg_extension', 'leg_single'),
             ('leg_squat', 'leg_curl', 'leg_hinge', 'leg_bridge', 'leg_calf', 'leg_extension', 'leg_single')],
    'Shoulders': [('shoulder_lateral', 'shoulder_rear', 'shoulder_press'),
                  ('shoulder_rear', 'shoulder_lateral', 'shoulder_press')],
    'Arms': [('biceps', 'triceps', 'biceps_neutral', 'triceps_overhead'),
             ('triceps', 'biceps', 'triceps_overhead', 'biceps_neutral')],
    'Core': [('core_stability', 'core_flexion', 'core_lateral'),
             ('core_flexion', 'core_stability', 'core_lateral')],
}
SPLIT_TEMPLATES = {
    'PHUL': 'Upper Lower', 'Upper Lower 2': 'Upper Lower',
    'PHAT': 'Bro Split', '5 Day Split': 'Bro Split', 'Full Body 2': 'Full Body',
}
AREA_EXCLUSIONS = {
    'Knee': r'\b(?:squats?|lunges?|jumps?|hops?|step.?ups?|leg extensions?|leg press(?:es)?|hack squats?|pistols?|deadlifts?|cleans?|snatches?|jerks?|sprints?|burpees?)\b',
    'Lower back': r'deadlift|good morning|bent.?over|barbell row|barbell squat|back extension|sit.?up',
    'Shoulder': r'overhead|shoulder press|military|upright row|dip|pike|snatch|behind the neck',
}
JUMPS = r'jump|hop\b|plyo|bound|clap|sprint|burpee'
HEAVY = r'deadlift|snatch|clean|jerk|barbell squat|good morning|max'


def _allowed_exercises(engine, profile):
    rows = engine._allowed(profile).copy()
    instructions = engine.planner_exercises.set_index('exercise_name').instructions
    rows = rows[rows.exercise_name.isin(instructions.index)].copy()
    rows['instructions'] = rows.exercise_name.map(instructions)
    block = [AREA_EXCLUSIONS[a] for a in profile.get('sore', []) if a in AREA_EXCLUSIONS]
    if engine._limited(profile) or profile['weight'] / (profile['height'] / 100) ** 2 >= 32:
        block.append(JUMPS)
    if engine._limited(profile):
        block.append(HEAVY)
        rows = rows[rows.difficulty != 'Advanced']
    return rows[~rows.exercise_name.str.contains('|'.join(block), case=False)] if block else rows


def _schedule(engine, split, count):
    template = SPLIT_TEMPLATES.get(split, split)
    rows = engine.plan_days[engine.plan_days.split_name == template].copy()
    rows['_day'] = rows.day_number.astype(int)
    focuses = list(rows.sort_values('_day').focus)
    if not focuses:
        focuses = ['Total Body']
    if split == 'PHAT':
        focuses = ['Upper Body Strength', 'Lower Body Strength', 'Chest Back',
                   'Shoulders Arms', 'Legs']
    result = []
    for i in range(count):
        if split in ('Upper Lower', 'Upper Lower 2', 'PHUL') and i >= len(focuses):
            focus = 'Total Body' if count == 5 else ('Upper Body' if i % 2 == 0 else 'Lower Body')
        else:
            focus = focuses[i % len(focuses)]
        if split == 'PHUL':
            focus += ' Strength' if i < 2 else ' Hypertrophy'
        result.append({'focus': focus, 'rows': []})
    repeats = Counter(day['focus'] for day in result)
    seen = Counter()
    for i, day in enumerate(result, 1):
        focus = day['focus']
        suffix = chr(65 + seen[focus]) if repeats[focus] > 1 else ''
        seen[focus] += 1
        day['title'] = f"Day {i} · {focus}" + (f' {suffix}' if suffix else '')
    return result


def _weekdays(days):
    """Suggest calendar days that reduce adjacent overlapping primary work."""
    names = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
    count = len(days)

    def score(indices):
        gaps = [(indices[(i + 1) % count] - indices[i]) % 7 for i in range(count)]
        overlap = sum(len(days[i]['muscles'] & days[(i + 1) % count]['muscles'])
                      for i, gap in enumerate(gaps) if gap == 1)
        uneven = sum((gap - 7 / count) ** 2 for gap in gaps)
        return (overlap, uneven, indices)

    options = (indices for indices in combinations(range(7), count) if indices[0] == 0)
    return [names[i] for i in min(options, key=score)]


def _role_allowed(role, focus):
    focus = focus.lower()
    if 'push' in focus and role.startswith(('biceps',)):
        return False
    if 'push' in focus and role == 'shoulder_rear':
        return False
    if 'pull' in focus and role.startswith(('triceps',)):
        return False
    if 'pull' in focus and role.startswith('shoulder_') and role != 'shoulder_rear':
        return False
    return True


def _needs_bench(name):
    return any(part in name for part in (
        'Bench Press', 'Incline Dumbbell Press', 'Dumbbell Incline Row',
        'Incline Dumbbell Curl', 'Dumbbell Flyes', 'Bulgarian Split Squat',
    ))


def _prescription(row, profile, strength):
    kind = row['exercise_type']
    if kind == 'Isometric':
        reps = '20–40 s'
    elif strength and kind == 'Compound' and profile['level'] != 'Beginner':
        reps = '5-8'
    elif profile['level'] == 'Beginner':
        reps = '10-15'
    elif kind == 'Compound':
        reps = '6-10' if profile['goal'] == 'Build muscle' else '8-12'
    else:
        reps = '10-15'
    rest = (150 if strength else 120) if kind == 'Compound' else 75
    return reps, rest


def build_plan(engine, p, intensity=None, split=None):
    limited = engine._limited(p)
    split = split or engine._choose_split(p['days'], p['level'])
    guide = (engine._named_intensity(intensity) if intensity and not limited
             else engine._intensity_row(p['level'], p['goal']))
    label = 'Low Intensity' if limited else str(guide['intensity_guideline'])
    strength = label in ('High Intensity', 'Very High Intensity')
    days = _schedule(engine, split, p['days'])
    for day in days:
        day['muscles'] = engine._day_focus_muscles(day['title'])
        if 'pull' in day['focus'].lower():
            day['muscles'].add('Shoulders')
    weekdays = _weekdays(days)

    allowed = _allowed_exercises(engine, p)
    if 'Bench' not in p['equipment']:
        allowed = allowed[~allowed.exercise_name.map(_needs_bench)]
    patterns = engine.planner_exercises.set_index('exercise_name').pattern
    candidates = {}
    for row in allowed.to_dict('records'):
        role = patterns.get(row['exercise_name'])
        if role:
            candidates.setdefault(role, []).append(row)
    # Prefer the catalog's curated order within each movement role.
    order = {name: i for i, name in enumerate(engine.planner_exercises.exercise_name)}
    for rows in candidates.values():
        rows.sort(key=lambda row: order[row['exercise_name']])

    targets = engine._volume_targets(p['level'])
    budget = BUDGETS[p['level']].copy()
    if p['goal'] != 'Build muscle' or limited:
        budget = {m: max(2, n - 2) for m, n in budget.items()}
    budget = {m: min(n, targets[m]['max']) for m, n in budget.items()}
    total_limit = 16 if limited else SESSION_LIMITS[p['level']]
    allocated, by_day, by_group = Counter(), Counter(), Counter()
    roles_used = [set() for _ in days]
    exposures = {m: [i for i, d in enumerate(days) if m in d['muscles']] for m in budget}

    # Allocate two working sets at a time. Each pass gives every muscle a
    # chance to receive work before adding more to a session.
    muscles = ('Legs', 'Chest', 'Back', 'Shoulders', 'Arms', 'Core')
    while True:
        progress = False
        for muscle in muscles:
            if allocated[muscle] + 2 > budget[muscle]:
                continue
            eligible = exposures[muscle]
            ranked = sorted(eligible, key=lambda i: (by_group[i, muscle], by_day[i], i))
            for i in ranked:
                if (by_day[i] + 2 > total_limit
                        or by_group[i, muscle] + 2 > GROUP_LIMITS[p['level']][muscle]):
                    continue
                exposure = eligible.index(i)
                roles = ORDERS[muscle][exposure % 2]
                if muscle == 'Legs' and 'Total Body' in days[i]['focus'] and exposure % 2:
                    roles = ('leg_hinge', 'leg_bridge', 'leg_squat', 'leg_curl',
                             'leg_calf', 'leg_extension', 'leg_single')
                role = next((r for r in roles if r not in roles_used[i] and r in candidates
                             and not (r == 'leg_bridge' and 'leg_hinge' in candidates)
                             and _role_allowed(r, days[i]['focus'])), None)
                if not role:
                    continue
                options = candidates[role]
                # Keep movements stable within a session and vary equivalent
                # options across exposures for experienced lifters.
                offset = exposure if p['level'] != 'Beginner' else 0
                row = options[offset % len(options)]
                day_strength = (strength and split not in ('PHUL', 'PHAT')) or 'Strength' in days[i]['focus']
                reps, rest = _prescription(row, p, day_strength)
                effort = ('Comfortable hold' if row['exercise_type'] == 'Isometric' else
                          '3–4 RIR' if limited or p['level'] == 'Beginner' or label == 'Low Intensity' else
                          '1–3 RIR' if label in ('High Intensity', 'Very High Intensity') else '2–3 RIR')
                if limited:
                    reps = '20–30 s' if row['exercise_type'] == 'Isometric' else '10-15'
                    rest = max(rest, 90)
                days[i]['rows'].append({
                    'Exercise': row['exercise_name'], 'Muscle': muscle,
                    'Equipment': row['equipment'], 'Type': row['exercise_type'],
                    'Pattern': role.replace('_', ' ').title(), 'Sets': 2,
                    'Reps': reps, 'Rest s': rest, 'Tempo': 'Controlled', 'Effort': effort,
                    'How': row['instructions'],
                })
                roles_used[i].add(role)
                allocated[muscle] += 2
                by_day[i] += 2
                by_group[i, muscle] += 2
                progress = True
                break
        if not progress:
            break

    for day in days:
        day.pop('muscles')
        day['rows'].sort(key=lambda r: (r['Type'] != 'Compound', r['Muscle'] == 'Core'))
        day.pop('focus')
    volume = engine._volume_report(days, p['level'])
    notes = [
        'Working sets are distributed across eligible sessions in blocks of two. Warm-up sets are separate.',
        'Use the same movements long enough to track progress. Increase load gradually when all reps stay controlled.',
        'RIR means repetitions in reserve. Finish with the indicated number of controlled repetitions still possible.',
        'Weekly totals count the primary muscle group only. Compound exercises also train other muscles.',
    ]
    if limited:
        notes.insert(0, "Use a gentle approach and get appropriate professional guidance before training.")
    if label in ('Circuit Training', 'HIIT Style'):
        notes.append('This plan uses standard resistance sets. Circuit or interval timing is not prescribed.')
    if p.get('sore'):
        notes.insert(0, f"Common moves loading the reported {', '.join(p['sore']).lower()} were excluded. This is not a rehabilitation plan.")
    if set(p['equipment']) == {'Bodyweight'}:
        notes.append('Floor-only back work is limited. A suitable pulling setup can expand your options.')
    short = [r['Muscle'] for r in volume if r['Sets'] < r['Min']]
    if short:
        notes.append('Available sessions and equipment leave weekly sets below target for '
                     + ', '.join(short) + ' compared with the volume table.')
    all_rows = [r for day in days for r in day['rows']]
    rests = sorted({r['Rest s'] for r in all_rows}) or [75]
    rep_summary = '10-15' if limited or p['level'] == 'Beginner' or p['goal'] != 'Build muscle' else '6-10'
    return {
        'split': split, 'intensity': label, 'style': 'Gentle' if limited else 'Distributed resistance sets',
        'tempo': 'Controlled', 'reps': rep_summary, 'sets': 2,
        'rest': str(rests[0]) if len(rests) == 1 else f'{rests[0]}-{rests[-1]}',
        'notes': notes, 'days': days, 'volume': volume, 'weekdays': weekdays,
    }
