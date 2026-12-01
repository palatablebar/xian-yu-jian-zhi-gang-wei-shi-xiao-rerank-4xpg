from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def decline_memory_distribution(records):
    snapshot = {}
    person_samples = (item['person'] for item in records)
    snapshot['person'] = categories(person_samples)
    job_samples = (item['job'] for item in records)
    snapshot['job'] = categories(job_samples)
    kind_samples = (item['kind'] for item in records)
    snapshot['kind'] = categories(kind_samples)
    observed_samples = (item['observed'] for item in records)
    snapshot['observed'] = magnitudes(observed_samples)
    expires_samples = (item['expires'] for item in records)
    snapshot['expires'] = magnitudes(expires_samples)
    repetitions_samples = (item['repetitions'] for item in records)
    snapshot['repetitions'] = magnitudes(repetitions_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=decline_memory_distribution)
    impact["prior_warnings"] = decline_memory_warnings(previous)
    impact["current_warnings"] = decline_memory_warnings(proposed)
    return impact


def decline_memory_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['kind'] not in {'seen','decline'}:
            signals.append('unknown_interaction_label')
        if entry['expires'] <= entry['observed']:
            signals.append('bad_interaction_retention')
        if entry['repetitions'] < 0:
            signals.append('negative_opportunity_repetition')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def decline_memory_filters(record, query):
    if 'person' in query and record.get('person') != query['person']:
        return False
    if 'job' in query and record.get('job') != query['job']:
        return False
    if 'kind' in query and record.get('kind') != query['kind']:
        return False
    if 'observed_minimum' in query:
        threshold = query['observed_minimum']
        if 'observed' not in record or record['observed'] < threshold:
            return False
    if 'observed_maximum' in query:
        threshold = query['observed_maximum']
        if 'observed' not in record or record['observed'] > threshold:
            return False
    if 'expires_minimum' in query:
        threshold = query['expires_minimum']
        if 'expires' not in record or record['expires'] < threshold:
            return False
    if 'expires_maximum' in query:
        threshold = query['expires_maximum']
        if 'expires' not in record or record['expires'] > threshold:
            return False
    if 'repetitions_minimum' in query:
        threshold = query['repetitions_minimum']
        if 'repetitions' not in record or record['repetitions'] < threshold:
            return False
    if 'repetitions_maximum' in query:
        threshold = query['repetitions_maximum']
        if 'repetitions' not in record or record['repetitions'] > threshold:
            return False
    return True


def normalize_decline_memory_filters(options):
    filters = {}
    if 'person' in options:
        filters['person'] = Field('person', 'text', True).parse(options['person'])
    if 'job' in options:
        filters['job'] = Field('job', 'text', True).parse(options['job'])
    if 'kind' in options:
        filters['kind'] = Field('kind', 'text', True).parse(options['kind'])
    if 'observed_minimum' in options:
        filters['observed_minimum'] = Field('observed_minimum', 'instant', True).parse(options['observed_minimum'])
    if 'observed_maximum' in options:
        filters['observed_maximum'] = Field('observed_maximum', 'instant', True).parse(options['observed_maximum'])
    if 'observed_minimum' in filters and 'observed_maximum' in filters:
        if filters['observed_minimum'] > filters['observed_maximum']:
            raise ValueError('observed:invalid_range')
    if 'expires_minimum' in options:
        filters['expires_minimum'] = Field('expires_minimum', 'instant', True).parse(options['expires_minimum'])
    if 'expires_maximum' in options:
        filters['expires_maximum'] = Field('expires_maximum', 'instant', True).parse(options['expires_maximum'])
    if 'expires_minimum' in filters and 'expires_maximum' in filters:
        if filters['expires_minimum'] > filters['expires_maximum']:
            raise ValueError('expires:invalid_range')
    if 'repetitions_minimum' in options:
        filters['repetitions_minimum'] = Field('repetitions_minimum', 'integer', True).parse(options['repetitions_minimum'])
    if 'repetitions_maximum' in options:
        filters['repetitions_maximum'] = Field('repetitions_maximum', 'integer', True).parse(options['repetitions_maximum'])
    if 'repetitions_minimum' in filters and 'repetitions_maximum' in filters:
        if filters['repetitions_minimum'] > filters['repetitions_maximum']:
            raise ValueError('repetitions:invalid_range')
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'person',
        'job',
        'kind',
        'observed_minimum',
        'observed_maximum',
        'expires_minimum',
        'expires_maximum',
        'repetitions_minimum',
        'repetitions_maximum',
    })
    query = normalize_decline_memory_filters(options)
    matching = [record for record in rows if live(record, at) and decline_memory_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
