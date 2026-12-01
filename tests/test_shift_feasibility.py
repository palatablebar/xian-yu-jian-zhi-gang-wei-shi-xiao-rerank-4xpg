from copy import deepcopy

from shiftfirst.shift_feasibility.service import inspect, materialize, run
from shiftfirst.runtime import instant


ROWS = [{'id': 'north', 'county': 'lake', 'district': 'north-lake', 'travel_minutes': 22, 'allowed': True},
 {'id': 'cross', 'county': 'lake', 'district': 'across-lake', 'travel_minutes': 65, 'allowed': False},
 {'id': 'north-to-east', 'county': 'lake', 'from_district': 'north-lake', 'district': 'east-lake',
  'travel_minutes': 20, 'allowed': True}]
UPSTREAM = {}
QUERY = {'county': 'lake',
 'person': 'w18',
 'available_from': '2026-12-01T09:00:00Z',
 'available_until': '2026-12-01T19:00:00Z',
 'limit': 2,
 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['north-lake']}


def test_current_shift_feasibility_decision_matches_reference():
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
    accepted, rejected = materialize([], [dict(ROWS[0], county=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('county:')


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


def test_departure_lower_bound_considers_both_now_and_availability():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    request["available_from"] = "2026-12-01T06:00:00Z"
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["arrivals"]["north-lake"] == "2026-12-01T08:22:00.000000+00:00"


def test_transfer_records_feed_the_transfer_matrix_not_first_arrivals():
    decision = inspect(deepcopy(ROWS), QUERY, UPSTREAM, AT)['decision']
    # 换场记录不能被当成从出发点到 east-lake 的到岗时间。
    assert 'east-lake' not in decision['arrivals']
    assert decision['transfers'] == {'north-lake': {'east-lake': 20}}


def test_disallowed_and_unscoped_transfers_are_not_verified():
    rows = deepcopy(ROWS)
    rows.append({'id': 'blocked-lane', 'county': 'lake', 'from_district': 'north-lake',
                 'district': 'across-lake', 'travel_minutes': 40, 'allowed': False})
    rows.append({'id': 'other-county-lane', 'county': 'forest', 'from_district': 'north-lake',
                 'district': 'east-lake', 'travel_minutes': 10, 'allowed': True})
    decision = inspect(rows, QUERY, UPSTREAM, AT)['decision']
    assert decision['transfers'] == {'north-lake': {'east-lake': 20}}


def test_duplicate_transfer_lane_keeps_the_conservative_longer_travel_time():
    rows = deepcopy(ROWS)
    rows.append({'id': 'north-to-east-slow', 'county': 'lake', 'from_district': 'north-lake',
                 'district': 'east-lake', 'travel_minutes': 35, 'allowed': True})
    decision = inspect(rows, QUERY, UPSTREAM, AT)['decision']
    assert decision['transfers'] == {'north-lake': {'east-lake': 35}}
