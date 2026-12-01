from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def employer_balance_distribution(records):
    snapshot = {}
    kind_samples = (item['kind'] for item in records)
    snapshot['kind'] = categories(kind_samples)
    target_samples = (item['target'] for item in records)
    snapshot['target'] = categories(target_samples)
    cap_samples = (item['cap'] for item in records)
    snapshot['cap'] = magnitudes(cap_samples)
    distinct_bonus_samples = (item['distinct_bonus'] for item in records)
    snapshot['distinct_bonus'] = magnitudes(distinct_bonus_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=employer_balance_distribution)
    impact["prior_warnings"] = employer_balance_warnings(previous)
    impact["current_warnings"] = employer_balance_warnings(proposed)
    return impact


def employer_balance_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['kind'] not in {'sector','employer'}:
            signals.append('unknown_card_cap_scope')
        if not 0 <= entry['distinct_bonus'] <= 2:
            signals.append('bonus_not_bounded_by_board')
        if not 0 <= entry['cap'] <= 20:
            signals.append('no_valid_exposure_budget')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def employer_balance_filters(record, query):
    if 'kind' in query and record.get('kind') != query['kind']:
        return False
    if 'target' in query and record.get('target') != query['target']:
        return False
    if 'cap_minimum' in query:
        threshold = query['cap_minimum']
        if 'cap' not in record or record['cap'] < threshold:
            return False
    if 'cap_maximum' in query:
        threshold = query['cap_maximum']
        if 'cap' not in record or record['cap'] > threshold:
            return False
    if 'distinct_bonus_minimum' in query:
        threshold = query['distinct_bonus_minimum']
        if 'distinct_bonus' not in record or record['distinct_bonus'] < threshold:
            return False
    if 'distinct_bonus_maximum' in query:
        threshold = query['distinct_bonus_maximum']
        if 'distinct_bonus' not in record or record['distinct_bonus'] > threshold:
            return False
    return True


def normalize_employer_balance_filters(options):
    filters = {}
    if 'kind' in options:
        filters['kind'] = Field('kind', 'text', True).parse(options['kind'])
    if 'target' in options:
        filters['target'] = Field('target', 'text', True).parse(options['target'])
    if 'cap_minimum' in options:
        filters['cap_minimum'] = Field('cap_minimum', 'integer', True).parse(options['cap_minimum'])
    if 'cap_maximum' in options:
        filters['cap_maximum'] = Field('cap_maximum', 'integer', True).parse(options['cap_maximum'])
    if 'cap_minimum' in filters and 'cap_maximum' in filters:
        if filters['cap_minimum'] > filters['cap_maximum']:
            raise ValueError('cap:invalid_range')
    if 'distinct_bonus_minimum' in options:
        filters['distinct_bonus_minimum'] = Field('distinct_bonus_minimum', 'decimal', True).parse(options['distinct_bonus_minimum'])
    if 'distinct_bonus_maximum' in options:
        filters['distinct_bonus_maximum'] = Field('distinct_bonus_maximum', 'decimal', True).parse(options['distinct_bonus_maximum'])
    if 'distinct_bonus_minimum' in filters and 'distinct_bonus_maximum' in filters:
        if filters['distinct_bonus_minimum'] > filters['distinct_bonus_maximum']:
            raise ValueError('distinct_bonus:invalid_range')
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'kind',
        'target',
        'cap_minimum',
        'cap_maximum',
        'distinct_bonus_minimum',
        'distinct_bonus_maximum',
    })
    query = normalize_employer_balance_filters(options)
    matching = [record for record in rows if live(record, at) and employer_balance_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
