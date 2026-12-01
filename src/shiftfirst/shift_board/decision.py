from collections import Counter

from ..semantics import outcome


def display(rows, county):
    profiles = [row for row in rows if row['county'] == county]
    if not profiles or any(not row['accepting'] for row in profiles):
        return None
    if len({row['terminal'] for row in profiles}) != 1:
        return None
    return min(profiles, key=lambda row: (row['max_cards'], row['id']))


def card_for(jobs, key):
    shift = jobs[key]
    return {'job': key, 'sector': shift['sector'], 'employer': shift['employer'],
            'start': shift['start'], 'finish': shift['finish'], 'hourly': shift['pay']}


def evaluate(rows, request, upstream, at):
    page = upstream['shift_chain']
    outlet = display(rows, page['county'])
    reasons = dict(page['reasons'])
    if outlet is None:
        reasons['terminal'] = 'county_display_unavailable'
        return outcome(reasons=reasons, cards=[], sectors={}, plans=[])
    picked = page['items'][:max(0, outlet['max_cards'])]
    cards = [card_for(page['jobs'], key) for key in picked]
    plans = []
    for plan in page.get('plans', []):
        if not plan['jobs'] or not all(key in page['jobs'] for key in plan['jobs']):
            continue
        rendered = dict(plan)
        rendered['cards'] = [card_for(page['jobs'], key) for key in plan['jobs']]
        plans.append(rendered)
    return outcome(picked, reasons=reasons, terminal=outlet['terminal'], cards=cards,
                   chain_mode=page.get('chain_mode', 'single'), plans=plans,
                   sectors=dict(Counter(row['sector'] for row in cards)))
