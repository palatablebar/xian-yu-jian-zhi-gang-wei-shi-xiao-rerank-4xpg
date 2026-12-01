from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def shift_board_distribution(records):
    snapshot = {}
    county_samples = (item['county'] for item in records)
    snapshot['county'] = categories(county_samples)
    terminal_samples = (item['terminal'] for item in records)
    snapshot['terminal'] = categories(terminal_samples)
    max_cards_samples = (item['max_cards'] for item in records)
    snapshot['max_cards'] = magnitudes(max_cards_samples)
    accepting_samples = (item['accepting'] for item in records)
    snapshot['accepting'] = toggles(accepting_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=shift_board_distribution)
    impact["prior_warnings"] = shift_board_warnings(previous)
    impact["current_warnings"] = shift_board_warnings(proposed)
    return impact


def shift_board_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['accepting'] and entry['max_cards'] <= 0:
            signals.append('active_terminal_has_empty_board')
        if entry['max_cards'] > 20:
            signals.append('display_cap_exceeds_active_profile')
        if entry['county'] == '*':
            signals.append('unscoped_work_terminal')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def shift_board_filters(record, query):
    if 'county' in query and record.get('county') != query['county']:
        return False
    if 'terminal' in query and record.get('terminal') != query['terminal']:
        return False
    if 'max_cards_minimum' in query:
        threshold = query['max_cards_minimum']
        if 'max_cards' not in record or record['max_cards'] < threshold:
            return False
    if 'max_cards_maximum' in query:
        threshold = query['max_cards_maximum']
        if 'max_cards' not in record or record['max_cards'] > threshold:
            return False
    if 'accepting' in query and record.get('accepting') != query['accepting']:
        return False
    return True


def normalize_shift_board_filters(options):
    filters = {}
    if 'county' in options:
        filters['county'] = Field('county', 'text', True).parse(options['county'])
    if 'terminal' in options:
        filters['terminal'] = Field('terminal', 'text', True).parse(options['terminal'])
    if 'max_cards_minimum' in options:
        filters['max_cards_minimum'] = Field('max_cards_minimum', 'integer', True).parse(options['max_cards_minimum'])
    if 'max_cards_maximum' in options:
        filters['max_cards_maximum'] = Field('max_cards_maximum', 'integer', True).parse(options['max_cards_maximum'])
    if 'max_cards_minimum' in filters and 'max_cards_maximum' in filters:
        if filters['max_cards_minimum'] > filters['max_cards_maximum']:
            raise ValueError('max_cards:invalid_range')
    if 'accepting' in options:
        filters['accepting'] = Field('accepting', 'flag', True).parse(options['accepting'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'county',
        'terminal',
        'max_cards_minimum',
        'max_cards_maximum',
        'accepting',
    })
    query = normalize_shift_board_filters(options)
    matching = [record for record in rows if live(record, at) and shift_board_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
