from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def county_jobs_distribution(records):
    snapshot = {}
    county_samples = (item['county'] for item in records)
    snapshot['county'] = categories(county_samples)
    district_samples = (item['district'] for item in records)
    snapshot['district'] = categories(district_samples)
    employer_samples = (item['employer'] for item in records)
    snapshot['employer'] = categories(employer_samples)
    sector_samples = (item['sector'] for item in records)
    snapshot['sector'] = categories(sector_samples)
    pay_samples = (item['pay'] for item in records)
    snapshot['pay'] = magnitudes(pay_samples)
    posted_samples = (item['posted'] for item in records)
    snapshot['posted'] = magnitudes(posted_samples)
    start_samples = (item['start'] for item in records)
    snapshot['start'] = magnitudes(start_samples)
    finish_samples = (item['finish'] for item in records)
    snapshot['finish'] = magnitudes(finish_samples)
    openings_samples = (item['openings'] for item in records)
    snapshot['openings'] = magnitudes(openings_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=county_jobs_distribution)
    impact["prior_warnings"] = county_jobs_warnings(previous)
    impact["current_warnings"] = county_jobs_warnings(proposed)
    return impact


def county_jobs_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['finish'] <= entry['start']:
            signals.append('shift_end_not_after_start')
        if entry['posted'] > entry['start']:
            signals.append('posting_after_shift_start')
        if entry['openings'] < 0 or entry['pay'] < 0:
            signals.append('job_data_below_minimum_range')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def county_jobs_filters(record, query):
    if 'county' in query and record.get('county') != query['county']:
        return False
    if 'district' in query and record.get('district') != query['district']:
        return False
    if 'employer' in query and record.get('employer') != query['employer']:
        return False
    if 'sector' in query and record.get('sector') != query['sector']:
        return False
    if 'pay_minimum' in query:
        threshold = query['pay_minimum']
        if 'pay' not in record or record['pay'] < threshold:
            return False
    if 'pay_maximum' in query:
        threshold = query['pay_maximum']
        if 'pay' not in record or record['pay'] > threshold:
            return False
    if 'posted_minimum' in query:
        threshold = query['posted_minimum']
        if 'posted' not in record or record['posted'] < threshold:
            return False
    if 'posted_maximum' in query:
        threshold = query['posted_maximum']
        if 'posted' not in record or record['posted'] > threshold:
            return False
    if 'start_minimum' in query:
        threshold = query['start_minimum']
        if 'start' not in record or record['start'] < threshold:
            return False
    if 'start_maximum' in query:
        threshold = query['start_maximum']
        if 'start' not in record or record['start'] > threshold:
            return False
    if 'finish_minimum' in query:
        threshold = query['finish_minimum']
        if 'finish' not in record or record['finish'] < threshold:
            return False
    if 'finish_maximum' in query:
        threshold = query['finish_maximum']
        if 'finish' not in record or record['finish'] > threshold:
            return False
    if 'openings_minimum' in query:
        threshold = query['openings_minimum']
        if 'openings' not in record or record['openings'] < threshold:
            return False
    if 'openings_maximum' in query:
        threshold = query['openings_maximum']
        if 'openings' not in record or record['openings'] > threshold:
            return False
    return True


def normalize_county_jobs_filters(options):
    filters = {}
    if 'county' in options:
        filters['county'] = Field('county', 'text', True).parse(options['county'])
    if 'district' in options:
        filters['district'] = Field('district', 'text', True).parse(options['district'])
    if 'employer' in options:
        filters['employer'] = Field('employer', 'text', True).parse(options['employer'])
    if 'sector' in options:
        filters['sector'] = Field('sector', 'text', True).parse(options['sector'])
    if 'pay_minimum' in options:
        filters['pay_minimum'] = Field('pay_minimum', 'decimal', True).parse(options['pay_minimum'])
    if 'pay_maximum' in options:
        filters['pay_maximum'] = Field('pay_maximum', 'decimal', True).parse(options['pay_maximum'])
    if 'pay_minimum' in filters and 'pay_maximum' in filters:
        if filters['pay_minimum'] > filters['pay_maximum']:
            raise ValueError('pay:invalid_range')
    if 'posted_minimum' in options:
        filters['posted_minimum'] = Field('posted_minimum', 'instant', True).parse(options['posted_minimum'])
    if 'posted_maximum' in options:
        filters['posted_maximum'] = Field('posted_maximum', 'instant', True).parse(options['posted_maximum'])
    if 'posted_minimum' in filters and 'posted_maximum' in filters:
        if filters['posted_minimum'] > filters['posted_maximum']:
            raise ValueError('posted:invalid_range')
    if 'start_minimum' in options:
        filters['start_minimum'] = Field('start_minimum', 'instant', True).parse(options['start_minimum'])
    if 'start_maximum' in options:
        filters['start_maximum'] = Field('start_maximum', 'instant', True).parse(options['start_maximum'])
    if 'start_minimum' in filters and 'start_maximum' in filters:
        if filters['start_minimum'] > filters['start_maximum']:
            raise ValueError('start:invalid_range')
    if 'finish_minimum' in options:
        filters['finish_minimum'] = Field('finish_minimum', 'instant', True).parse(options['finish_minimum'])
    if 'finish_maximum' in options:
        filters['finish_maximum'] = Field('finish_maximum', 'instant', True).parse(options['finish_maximum'])
    if 'finish_minimum' in filters and 'finish_maximum' in filters:
        if filters['finish_minimum'] > filters['finish_maximum']:
            raise ValueError('finish:invalid_range')
    if 'openings_minimum' in options:
        filters['openings_minimum'] = Field('openings_minimum', 'integer', True).parse(options['openings_minimum'])
    if 'openings_maximum' in options:
        filters['openings_maximum'] = Field('openings_maximum', 'integer', True).parse(options['openings_maximum'])
    if 'openings_minimum' in filters and 'openings_maximum' in filters:
        if filters['openings_minimum'] > filters['openings_maximum']:
            raise ValueError('openings:invalid_range')
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'county',
        'district',
        'employer',
        'sector',
        'pay_minimum',
        'pay_maximum',
        'posted_minimum',
        'posted_maximum',
        'start_minimum',
        'start_maximum',
        'finish_minimum',
        'finish_maximum',
        'openings_minimum',
        'openings_maximum',
    })
    query = normalize_county_jobs_filters(options)
    matching = [record for record in rows if live(record, at) and county_jobs_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
