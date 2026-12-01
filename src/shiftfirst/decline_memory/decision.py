from collections import Counter

from ..semantics import outcome, ranked, text


def read_engagement(rows, person, at):
    suppressions, fatigue = set(), Counter()
    for event in rows:
        if event['person'] != person or not event['observed'] <= at < event['expires']:
            continue
        job = event['job']
        if event['kind'] == 'decline':
            suppressions.add(job)
        elif event['kind'] == 'seen' and event['repetitions'] > 0:
            fatigue[job] += event['repetitions']
    return suppressions, fatigue


def evaluate(rows, request, upstream, at):
    signal = upstream['visit_features']
    ignored, fatigue = read_engagement(rows, text(request, 'person'), at)
    ranks, reasons = {}, dict(signal['reasons'])
    for key, score in signal['scores'].items():
        if key in ignored:
            reasons[key] = 'declined_by_worker'
        else:
            ranks[key] = score / (1 + min(fatigue[key], 30) * 0.15)
    return outcome(ranked(ranks), reasons=reasons, scores=ranks, jobs=signal['jobs'], county=signal['county'])
