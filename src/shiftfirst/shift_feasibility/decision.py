from datetime import datetime, timedelta

from ..runtime import instant
from ..semantics import outcome, text


def safe_arrivals(rows, county, now, until):
    banned = {row['district'] for row in rows if row['county'] == county and not row['allowed']}
    arrivals = {}
    for transit in rows:
        key = transit['district']
        if key in banned or transit['county'] != county or not 0 <= transit['travel_minutes'] <= 180:
            continue
        arrival = datetime.fromisoformat(now) + timedelta(minutes=transit['travel_minutes'])
        cutoff = arrival.isoformat(timespec='microseconds')
        if cutoff < until:
            arrivals[key] = max(arrivals.get(key, cutoff), cutoff)
    return arrivals


def evaluate(rows, request, upstream, at):
    county = text(request, 'county')
    earliest = instant(request['available_from'])
    latest = instant(request['available_until'])
    if earliest >= latest:
        raise ValueError('shift availability must have positive duration')
    arrivals = safe_arrivals(rows, county, max(earliest, at), latest)
    return outcome(sorted(arrivals), arrivals=arrivals, available_until=latest, county=county)
