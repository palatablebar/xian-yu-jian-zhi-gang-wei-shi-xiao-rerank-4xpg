from collections import Counter

from ..semantics import count, outcome


def slate(pool, policies, size):
    employers, sectors = Counter(), Counter()
    caps = {(row['kind'], row['target']): max(0,row['cap']) for row in policies}
    novelty = {row['target']: min(2,max(0,row['distinct_bonus'])) for row in policies if row['kind']=='sector'}
    remaining, order, reasons = set(pool['items']), [], dict(pool['reasons'])
    while remaining and len(order) < size:
        eligible = {}
        for key in sorted(remaining):
            job = pool['jobs'][key]
            group, employer = job['sector'], job['employer']
            if employers[employer] >= caps.get(('employer',employer),size) or sectors[group] >= caps.get(('sector',group),size):
                reasons[key] = 'exposure_cap'
                continue
            eligible[key] = pool['scores'][key] + (novelty.get(group,0) if not sectors[group] else 0)
        if not eligible:
            break
        chosen = min(eligible,key=lambda key:(-eligible[key],key))
        order.append(chosen)
        remaining.remove(chosen)
        employers[pool['jobs'][chosen]['employer']] += 1
        sectors[pool['jobs'][chosen]['sector']] += 1
    return order, reasons


def evaluate(rows, request, upstream, at):
    pool = upstream['decline_memory']
    size = count(request,'limit',4,upper=20)
    ranking, reasons = slate(pool, rows, size)
    return outcome(ranking, reasons=reasons, jobs=pool['jobs'], county=pool['county'])
