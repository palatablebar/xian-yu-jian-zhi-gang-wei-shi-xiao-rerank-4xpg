from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def visit_features_distribution(records):
    snapshot = {}
    employer_samples = (item['employer'] for item in records)
    snapshot['employer'] = categories(employer_samples)
    last_seen_samples = (item['last_seen'] for item in records)
    snapshot['last_seen'] = magnitudes(last_seen_samples)
    attended_samples = (item['attended'] for item in records)
    snapshot['attended'] = magnitudes(attended_samples)
    accepted_samples = (item['accepted'] for item in records)
    snapshot['accepted'] = magnitudes(accepted_samples)
    verified_samples = (item['verified'] for item in records)
    snapshot['verified'] = toggles(verified_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=visit_features_distribution)
    impact["prior_warnings"] = visit_features_warnings(previous)
    impact["current_warnings"] = visit_features_warnings(proposed)
    return impact


def visit_features_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if not 0 <= entry['attended'] <= entry['accepted']:
            signals.append('attended_gt_accepted_offer')
        if not entry['verified'] and entry['accepted'] > 0:
            signals.append('unverified_employer_observations_exist')
        if 'ends' in entry and entry['last_seen'] >= entry['ends']:
            signals.append('attendance_signal_after_source_end')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def visit_features_filters(record, query):
    if 'employer' in query and record.get('employer') != query['employer']:
        return False
    if 'last_seen_minimum' in query:
        threshold = query['last_seen_minimum']
        if 'last_seen' not in record or record['last_seen'] < threshold:
            return False
    if 'last_seen_maximum' in query:
        threshold = query['last_seen_maximum']
        if 'last_seen' not in record or record['last_seen'] > threshold:
            return False
    if 'attended_minimum' in query:
        threshold = query['attended_minimum']
        if 'attended' not in record or record['attended'] < threshold:
            return False
    if 'attended_maximum' in query:
        threshold = query['attended_maximum']
        if 'attended' not in record or record['attended'] > threshold:
            return False
    if 'accepted_minimum' in query:
        threshold = query['accepted_minimum']
        if 'accepted' not in record or record['accepted'] < threshold:
            return False
    if 'accepted_maximum' in query:
        threshold = query['accepted_maximum']
        if 'accepted' not in record or record['accepted'] > threshold:
            return False
    if 'verified' in query and record.get('verified') != query['verified']:
        return False
    return True


def normalize_visit_features_filters(options):
    filters = {}
    if 'employer' in options:
        filters['employer'] = Field('employer', 'text', True).parse(options['employer'])
    if 'last_seen_minimum' in options:
        filters['last_seen_minimum'] = Field('last_seen_minimum', 'instant', True).parse(options['last_seen_minimum'])
    if 'last_seen_maximum' in options:
        filters['last_seen_maximum'] = Field('last_seen_maximum', 'instant', True).parse(options['last_seen_maximum'])
    if 'last_seen_minimum' in filters and 'last_seen_maximum' in filters:
        if filters['last_seen_minimum'] > filters['last_seen_maximum']:
            raise ValueError('last_seen:invalid_range')
    if 'attended_minimum' in options:
        filters['attended_minimum'] = Field('attended_minimum', 'integer', True).parse(options['attended_minimum'])
    if 'attended_maximum' in options:
        filters['attended_maximum'] = Field('attended_maximum', 'integer', True).parse(options['attended_maximum'])
    if 'attended_minimum' in filters and 'attended_maximum' in filters:
        if filters['attended_minimum'] > filters['attended_maximum']:
            raise ValueError('attended:invalid_range')
    if 'accepted_minimum' in options:
        filters['accepted_minimum'] = Field('accepted_minimum', 'integer', True).parse(options['accepted_minimum'])
    if 'accepted_maximum' in options:
        filters['accepted_maximum'] = Field('accepted_maximum', 'integer', True).parse(options['accepted_maximum'])
    if 'accepted_minimum' in filters and 'accepted_maximum' in filters:
        if filters['accepted_minimum'] > filters['accepted_maximum']:
            raise ValueError('accepted:invalid_range')
    if 'verified' in options:
        filters['verified'] = Field('verified', 'flag', True).parse(options['verified'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'employer',
        'last_seen_minimum',
        'last_seen_maximum',
        'attended_minimum',
        'attended_maximum',
        'accepted_minimum',
        'accepted_maximum',
        'verified',
    })
    query = normalize_visit_features_filters(options)
    matching = [record for record in rows if live(record, at) and visit_features_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
