from copy import deepcopy

from shiftfirst.employer_balance.service import inspect, materialize, run
from shiftfirst.runtime import instant


ROWS = [{'id': 'logistic', 'kind': 'sector', 'target': 'logistics', 'cap': 2, 'distinct_bonus': 0.18},
 {'id': 'food', 'kind': 'sector', 'target': 'catering', 'cap': 2, 'distinct_bonus': 0.2},
 {'id': 'pier-cap', 'kind': 'employer', 'target': 'pierworks', 'cap': 1, 'distinct_bonus': 0}]
UPSTREAM = {'decline_memory': {'items': ['van-pack', 'dock-load', 'kitchen'],
                    'reasons': {},
                    'scores': {'dock-load': 2.0601324799699454,
                               'kitchen': 1.7316914305634246,
                               'van-pack': 2.316462585778743},
                    'jobs': {'dock-load': {'id': 'dock-load',
                                           'county': 'lake',
                                           'district': 'north-lake',
                                           'employer': 'pierworks',
                                           'sector': 'logistics',
                                           'pay': 27,
                                           'posted': '2026-12-01T07:50:00.000000+00:00',
                                           'start': '2026-12-01T13:00:00.000000+00:00',
                                           'finish': '2026-12-01T17:00:00.000000+00:00',
                                           'openings': 2},
                             'kitchen': {'id': 'kitchen',
                                         'county': 'lake',
                                         'district': 'north-lake',
                                         'employer': 'pot-street',
                                         'sector': 'catering',
                                         'pay': 20,
                                         'posted': '2026-12-01T07:50:00.000000+00:00',
                                         'start': '2026-12-01T13:15:00.000000+00:00',
                                         'finish': '2026-12-01T17:15:00.000000+00:00',
                                         'openings': 4},
                             'van-pack': {'id': 'van-pack',
                                          'county': 'lake',
                                          'district': 'north-lake',
                                          'employer': 'pierworks',
                                          'sector': 'logistics',
                                          'pay': 25,
                                          'posted': '2026-12-01T07:50:00.000000+00:00',
                                          'start': '2026-12-01T13:20:00.000000+00:00',
                                          'finish': '2026-12-01T17:30:00.000000+00:00',
                                          'openings': 3}},
                    'county': 'lake'}}
QUERY = {'county': 'lake',
 'person': 'w18',
 'available_from': '2026-12-01T09:00:00Z',
 'available_until': '2026-12-01T19:00:00Z',
 'limit': 2,
 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['van-pack', 'kitchen']}


def test_current_employer_balance_decision_matches_reference():
    receipt = inspect(deepcopy(ROWS), QUERY, UPSTREAM, AT)
    assert receipt['evaluated'] == len(ROWS)
    assert receipt['rejected'] == []
    for key, value in EXPECTED.items():
        assert receipt['decision'][key] == value


def test_duplicate_identifiers_leave_previous_revision_intact():
    accepted, rejected = materialize(ROWS, [ROWS[0], dict(ROWS[0], operation='remove')], allow_remove=True)
    assert sorted(row['id'] for row in accepted) == sorted(row['id'] for row in ROWS)
    assert [item['reason'] for item in rejected] == ['ambiguous_identifier', 'ambiguous_identifier']


def test_invalid_supplier_value_is_quarantined_at_its_row():
    accepted, rejected = materialize([], [dict(ROWS[0], kind=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('kind:')


def test_temporal_window_is_half_open():
    effective, _ = materialize([], [dict(row, ends=QUERY['at']) for row in ROWS], allow_remove=False)
    assert len(effective) == len(ROWS)
    assert run(effective, QUERY, UPSTREAM, AT) == run([], QUERY, UPSTREAM, AT)


def test_delta_withdrawal_removes_only_its_object():
    baseline, _ = materialize([], ROWS, allow_remove=False)
    removed = ROWS[0]['id']
    accepted, rejected = materialize(baseline, [{'id': removed, 'operation': 'remove'}], allow_remove=True)
    assert [row['id'] for row in accepted] == sorted(row['id'] for row in baseline if row['id'] != removed)
    unchanged, duplicate = materialize(accepted, [{'id': removed, 'operation': 'remove'}], allow_remove=True)
    assert rejected == []
    assert duplicate[0]['reason'] == 'unknown_withdrawal'
    assert unchanged == accepted


def test_lower_ranked_new_employer_fills_slot_instead_of_duplicate():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows[2]["cap"] = 0
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["items"] == ["kitchen"]
    assert decision["reasons"]["dock-load"] == "exposure_cap"
