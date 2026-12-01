from ..semantics import number, outcome


def fit(job, arrival, latest, at, compensation):
    if arrival is None or not arrival <= job['start'] < job['finish'] <= latest:
        return 'work_window_mismatch'
    if job['posted'] > at:
        return 'not_yet_public'
    if job['openings'] <= 0:
        return 'no_openings'
    if job['pay'] < compensation:
        return 'below_wage_floor'
    return None


def evaluate(rows, request, upstream, at):
    window = upstream['shift_feasibility']
    minimum = number(request, 'minimum_wage', 12, upper=5000)
    eligible, reasons = {}, {}
    for job in sorted(rows, key=lambda row: (row['start'], row['id'])):
        if job['county'] != window['county']:
            continue
        issue = fit(job, window['arrivals'].get(job['district']), window['available_until'], at, minimum)
        if issue:
            reasons[job['id']] = issue
        else:
            eligible[job['id']] = job
    return outcome(eligible, reasons=reasons, jobs=eligible, county=window['county'])
