from math import exp, log1p

from .contracts import seconds_until
from ..semantics import outcome, ranked


def reliability(rows, at):
    selected = {}
    for signal in rows:
        age = seconds_until(at, signal['last_seen']) / 3600
        if not signal['verified'] or not 0 <= age <= 168 or not 0 <= signal['attended'] <= signal['accepted']:
            continue
        key = signal['employer']
        current = selected.get(key)
        if current is None or (signal['last_seen'], signal['id']) > (current['last_seen'], current['id']):
            selected[key] = signal
    return {employer: (event['attended'] + 2)/(event['accepted'] + 4) for employer, event in selected.items()}


def evaluate(rows, request, upstream, at):
    source = upstream['county_jobs']
    priors = reliability(rows, at)
    scores = {}
    for key, job in source['jobs'].items():
        age = seconds_until(at, job['posted']) / 3600
        trust = priors.get(job['employer'], 0.5)
        scores[key] = log1p(job['pay']) * trust * exp(-age / 36)
    return outcome(ranked(scores), reasons=source['reasons'], jobs=source['jobs'], scores=scores,
                   reliability=priors, county=source['county'])
