from collections import Counter

from ..semantics import outcome


def display(rows, county):
    profiles = [row for row in rows if row['county'] == county]
    if not profiles or any(not row['accepting'] for row in profiles):
        return None
    if len({row['terminal'] for row in profiles}) != 1:
        return None
    return min(profiles,key=lambda row:(row['max_cards'],row['id']))


def evaluate(rows, request, upstream, at):
    page = upstream['employer_balance']
    outlet = display(rows, page['county'])
    reasons = dict(page['reasons'])
    if outlet is None:
        reasons['terminal'] = 'county_display_unavailable'
        return outcome(reasons=reasons,cards=[],sectors={})
    picked = page['items'][:max(0,outlet['max_cards'])]
    cards = []
    for key in picked:
        shift = page['jobs'][key]
        cards.append({'job':key,'sector':shift['sector'],'employer':shift['employer'],
                      'start':shift['start'],'finish':shift['finish'],'hourly':shift['pay']})
    return outcome(picked,reasons=reasons,terminal=outlet['terminal'],cards=cards,
                   sectors=dict(Counter(row['sector'] for row in cards)))
