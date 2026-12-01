from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def shift_feasibility_distribution(records):
    snapshot = {}
    county_samples = (item['county'] for item in records)
    snapshot['county'] = categories(county_samples)
    district_samples = (item['district'] for item in records)
    snapshot['district'] = categories(district_samples)
    travel_minutes_samples = (item['travel_minutes'] for item in records)
    snapshot['travel_minutes'] = magnitudes(travel_minutes_samples)
    allowed_samples = (item['allowed'] for item in records)
    snapshot['allowed'] = toggles(allowed_samples)
    transfer_samples = (1 if item.get('from_district') else 0 for item in records)
    snapshot['transfer_lanes'] = toggles(transfer_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=shift_feasibility_distribution)
    impact["prior_warnings"] = shift_feasibility_warnings(previous)
    impact["current_warnings"] = shift_feasibility_warnings(proposed)
    return impact


def shift_feasibility_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if not 0 <= entry['travel_minutes'] <= 180:
            signals.append('estimated_travel_time_invalid')
        if entry['district'] == '*':
            signals.append('unscoped_shift_district')
        if entry['county'] == '*':
            signals.append('unscoped_shift_county')
        if entry.get('from_district') == entry['district']:
            signals.append('transfer_lane_starts_and_ends_in_same_district')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def shift_feasibility_filters(record, query):
    if 'county' in query and record.get('county') != query['county']:
        return False
    if 'district' in query and record.get('district') != query['district']:
        return False
    if 'from_district' in query and record.get('from_district') != query['from_district']:
        return False
    if 'transfer_only' in query:
        is_transfer = 'from_district' in record
        if is_transfer != query['transfer_only']:
            return False
    if 'travel_minutes_minimum' in query:
        threshold = query['travel_minutes_minimum']
        if 'travel_minutes' not in record or record['travel_minutes'] < threshold:
            return False
    if 'travel_minutes_maximum' in query:
        threshold = query['travel_minutes_maximum']
        if 'travel_minutes' not in record or record['travel_minutes'] > threshold:
            return False
    if 'allowed' in query and record.get('allowed') != query['allowed']:
        return False
    return True


def normalize_shift_feasibility_filters(options):
    filters = {}
    if 'county' in options:
        filters['county'] = Field('county', 'text', True).parse(options['county'])
    if 'district' in options:
        filters['district'] = Field('district', 'text', True).parse(options['district'])
    if 'from_district' in options:
        filters['from_district'] = Field('from_district', 'text', True).parse(options['from_district'])
    if 'transfer_only' in options:
        filters['transfer_only'] = Field('transfer_only', 'flag', True).parse(options['transfer_only'])
    if 'travel_minutes_minimum' in options:
        filters['travel_minutes_minimum'] = Field('travel_minutes_minimum', 'integer', True).parse(options['travel_minutes_minimum'])
    if 'travel_minutes_maximum' in options:
        filters['travel_minutes_maximum'] = Field('travel_minutes_maximum', 'integer', True).parse(options['travel_minutes_maximum'])
    if 'travel_minutes_minimum' in filters and 'travel_minutes_maximum' in filters:
        if filters['travel_minutes_minimum'] > filters['travel_minutes_maximum']:
            raise ValueError('travel_minutes:invalid_range')
    if 'allowed' in options:
        filters['allowed'] = Field('allowed', 'flag', True).parse(options['allowed'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'county',
        'district',
        'from_district',
        'transfer_only',
        'travel_minutes_minimum',
        'travel_minutes_maximum',
        'allowed',
    })
    query = normalize_shift_feasibility_filters(options)
    matching = [record for record in rows if live(record, at) and shift_feasibility_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
