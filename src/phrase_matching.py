"""Resolve short, incomplete and misspelled catalog queries."""
import re
from difflib import SequenceMatcher
from .query_tools import normalize, definition_term


SHORTHAND = {
    'db': 'dumbbell', 'bb': 'barbell', 'rdl': 'romanian deadlift',
    'leg ext': 'leg extension', 'lat pull down': 'lat pulldown',
    'benching': 'bench press', 'scramble eggs': 'scrambled eggs',
}


def expand_shorthand(text):
    q = normalize(text)
    for short, full in SHORTHAND.items():
        q = re.sub(r'(?<!\w)' + re.escape(short) + r'(?!\w)', full, q)
    return q


def words(text):
    return re.findall(r'[\w]+', normalize(text))


def singular(word):
    irregular = {'eggs': 'egg', 'tomatoes': 'tomato', 'flies': 'fly', 'flyes': 'fly',
                 'presses': 'press', 'benches': 'bench', 'intensities': 'intensity'}
    if word in irregular:
        return irregular[word]
    return word[:-1] if len(word) > 3 and word.endswith('s') and not word.endswith('ss') else word


def tokens(text):
    return [singular(w) for w in words(text)]


def subject(query):
    q = definition_term(expand_shorthand(query))
    q = re.sub(r'^(?:how (?:do|to) (?:i )?(?:do|perform)|explain|show me|give me|what about)\s+', '', q)
    return re.sub(r'^(?:the|an?|some)\s+', '', q).strip(' ?.!,؟')


def token_score(a, b):
    if a == b:
        return 1.0
    if min(len(a), len(b)) >= 4 and abs(len(a) - len(b)) <= 2:
        ratio = SequenceMatcher(None, a, b).ratio()
        if ratio >= .78:
            return ratio * .85
    return 0.0


def rank_names(query, names):
    """Require every query token to match a distinct name token."""
    query_tokens = tokens(subject(query))
    if not query_tokens:
        return []
    ranked = []
    for name in names:
        name_tokens = tokens(name)
        remaining = list(name_tokens)
        score = 0
        for word in query_tokens:
            options = [(token_score(word, w), i) for i, w in enumerate(remaining)]
            if not options:
                break
            value, index = max(options)
            if not value:
                break
            score += value
            remaining.pop(index)
        else:
            # Prefer shorter canonical names while retaining useful variants.
            rank = score / len(query_tokens) - .055 * len(remaining)
            ranked.append((rank, name))
    return sorted(ranked, key=lambda item: (-item[0], len(tokens(item[1])), item[1]))


def catalog_suggestions(query, names, limit=5):
    ranked = rank_names(query, names)
    if not ranked or ranked[0][0] < .63:
        return []
    return [name for score, name in ranked if score >= max(.57, ranked[0][0] - .23)][:limit]
