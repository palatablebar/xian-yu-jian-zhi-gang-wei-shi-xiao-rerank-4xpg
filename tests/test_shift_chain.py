from copy import deepcopy

from shiftfirst.shift_chain.service import inspect
from shiftfirst.runtime import instant

QUERY = {
    'county': 'lake',
    'person': 'w18',
    'available_from': '2026-12-01T09:00:00Z',
    'available_until': '2026-12-01T19:00:00Z',
    'limit': 4,
    'at': '2026-12-01T08:00:00Z',
    'chain_mode': 'chain',
}
AT = instant(QUERY['at'])


def job(job_id, start, finish, district='north-lake', pay=20, employer='pierworks', sector='logistics'):
    return {'id': job_id, 'county': 'lake', 'district': district, 'employer': employer,
            'sector': sector, 'pay': pay, 'posted': '2026-12-01T07:50:00.000000+00:00',
            'start': f'2026-12-01T{start}:00.000000+00:00',
            'finish': f'2026-12-01T{finish}:00.000000+00:00', 'openings': 2}


JOBS = {
    'morning': job('morning', '10:00', '12:00', pay=20),
    'afternoon': job('afternoon', '13:00', '15:00', pay=24),
    'evening': job('evening', '16:00', '18:00', district='east-lake', pay=30,
                   employer='east-co', sector='catering'),
    'overlap': job('overlap', '11:30', '13:30', pay=26),
}
ITEMS = ['morning', 'afternoon', 'evening', 'overlap']


def upstream(transfers):
    return {
        'shift_feasibility': {'county': 'lake', 'transfers': transfers,
                              'arrivals': {'north-lake': '2026-12-01T09:22:00.000000+00:00'},
                              'available_until': '2026-12-01T19:00:00.000000+00:00'},
        'employer_balance': {'items': list(ITEMS), 'reasons': {}, 'jobs': deepcopy(JOBS),
                             'county': 'lake'},
    }


def decide(request=QUERY, transfers=None):
    return inspect(deepcopy(request), upstream(transfers or {}), AT)['decision']


def test_overlapping_shifts_are_never_chainable():
    result = decide(transfers={})
    assert result['reasons']['morning>overlap'] == 'overlapping_shifts'
    chain_pairs = [plan['jobs'] for plan in result['plans'] if plan['kind'] == 'chain']
    assert ['morning', 'overlap'] not in chain_pairs


def test_same_district_chain_needs_changeover_buffer():
    # morning 12:00 下班，overlap 11:30-13:30 与它时间重叠被跳过，
    # afternoon 13:00 上班同片区车程 0，间隔 60 分钟满足缓冲。
    result = decide(transfers={})
    chain_plan = next(plan for plan in result['plans'] if plan['kind'] == 'chain')
    assert chain_plan['jobs'] == ['morning', 'afternoon']
    assert chain_plan['transfer']['status'] == 'chain_ready'
    assert chain_plan['transfer']['travel_minutes'] == 0
    assert chain_plan['transfer']['slack_minutes'] == 60
    assert chain_plan['earnings'] == 88.0


def test_tight_changeover_falls_back_to_single_shifts():
    request = dict(QUERY, changeover_minutes=90)
    result = decide(request=request, transfers={})
    assert result['reasons']['morning>afternoon'] == 'transfer_buffer_too_tight'
    morning_plan = next(plan for plan in result['plans'] if plan['jobs'] == ['morning'])
    assert morning_plan['kind'] == 'single'
    afternoon_plan = next(plan for plan in result['plans'] if plan['jobs'] == ['afternoon'])
    assert afternoon_plan['kind'] == 'single'


def test_cross_district_chain_uses_verified_travel_time():
    # 15:00 下班、16:00 上班，间隔 60 分钟；核实车程 20 分钟，余量 40 >= 15。
    jobs = {key: deepcopy(JOBS[key]) for key in ('afternoon', 'evening')}
    items = ['afternoon', 'evening']
    data = upstream({'north-lake': {'east-lake': 20}})
    data['employer_balance']['jobs'] = jobs
    data['employer_balance']['items'] = items
    result = inspect(deepcopy(QUERY), data, AT)['decision']
    ready = result['transfer_checks']['afternoon>evening']
    assert ready == {'status': 'chain_ready', 'gap_minutes': 60, 'travel_minutes': 20,
                     'slack_minutes': 40, 'buffer_minutes': 15}
    assert any(plan['jobs'] == ['afternoon', 'evening'] and plan['kind'] == 'chain'
               for plan in result['plans'])


def test_unverified_cross_district_travel_keeps_solo_reachable_shifts():
    # 无 north-lake -> east-lake 的核实车程：不组跨片区连班，两班各自单班可到岗。
    jobs = {key: deepcopy(JOBS[key]) for key in ('afternoon', 'evening')}
    data = upstream({})
    data['employer_balance']['jobs'] = jobs
    data['employer_balance']['items'] = ['afternoon', 'evening']
    result = inspect(deepcopy(QUERY), data, AT)['decision']
    assert result['reasons']['afternoon>evening'] == 'transfer_unverified'
    assert result['transfer_checks']['afternoon>evening']['travel_minutes'] is None
    rendered = {tuple(plan['jobs']): plan['kind'] for plan in result['plans']}
    assert rendered[('afternoon',)] == 'single'
    assert rendered[('evening',)] == 'single'
    assert all(plan['kind'] != 'chain' for plan in result['plans'])


def test_updated_travel_rule_can_invalidate_a_previously_ready_chain():
    # 同一路径车程从 20 涨到 55 分钟：余量 5 < 15，连班失效，两班退回单班。
    jobs = {key: deepcopy(JOBS[key]) for key in ('afternoon', 'evening')}
    data = upstream({'north-lake': {'east-lake': 55}})
    data['employer_balance']['jobs'] = jobs
    data['employer_balance']['items'] = ['afternoon', 'evening']
    result = inspect(deepcopy(QUERY), data, AT)['decision']
    assert result['reasons']['afternoon>evening'] == 'transfer_buffer_too_tight'
    check = result['transfer_checks']['afternoon>evening']
    assert check['travel_minutes'] == 55 and check['slack_minutes'] == 5
    assert all(plan['kind'] != 'chain' for plan in result['plans'])


def test_chain_prefers_higher_pair_earnings_and_uses_each_job_once():
    jobs = deepcopy(JOBS)
    jobs['afternoon']['pay'] = 80
    data = upstream({})
    data['employer_balance']['jobs'] = jobs
    result = inspect(deepcopy(QUERY), data, AT)['decision']
    chain = next(plan for plan in result['plans'] if plan['kind'] == 'chain')
    # 时间序上 morning(10:00) 的下一空闲岗位是 overlap(11:30)，但两者重叠，
    # 因而顺延到 afternoon(13:00)，连班收入按提价后的时薪计算。
    assert chain['jobs'] == ['morning', 'afternoon']
    assert chain['earnings'] == 200.0
    chained = [key for plan in result['plans'] if plan['kind'] == 'chain' for key in plan['jobs']]
    assert len(chained) == len(set(chained))


def test_single_mode_passes_the_balanced_slate_through_without_plans():
    request = dict(QUERY, chain_mode='single')
    result = inspect(request, upstream({'north-lake': {'east-lake': 20}}), AT)['decision']
    assert result['chain_mode'] == 'single'
    assert result['plans'] == []
    assert result['items'] == ITEMS


def test_invalid_chain_mode_and_buffer_are_rejected():
    import pytest

    with pytest.raises(ValueError, match='chain_mode'):
        inspect(dict(QUERY, chain_mode='banana'), upstream({}), AT)
    with pytest.raises(ValueError, match='changeover_minutes'):
        inspect(dict(QUERY, changeover_minutes=999), upstream({}), AT)


def test_every_plan_respects_the_requested_plan_limit():
    request = dict(QUERY, limit=2)
    result = inspect(request, upstream({'north-lake': {'east-lake': 20}}), AT)['decision']
    assert len(result['plans']) <= 2


def test_default_buffer_rejects_a_few_minute_changeover_on_the_first_screen():
    # 换场只留 10 分钟、车程 0：默认 15 分钟缓冲不达标，首屏宁可推单班也不冒险连班。
    jobs = {
        'first': job('first', '09:00', '11:50', pay=20),
        'second': job('second', '12:00', '14:00', pay=22),
    }
    data = upstream({})
    data['employer_balance']['jobs'] = jobs
    data['employer_balance']['items'] = ['first', 'second']
    result = inspect(deepcopy(QUERY), data, AT)['decision']
    assert result['changeover_minutes'] == 15
    assert result['reasons']['first>second'] == 'transfer_buffer_too_tight'
    assert [plan['kind'] for plan in result['plans']] == ['single', 'single']
    # 求职者显式接受 10 分钟缓冲后，同一对班次才允许连成班。
    permissive = inspect(dict(QUERY, changeover_minutes=10), data, AT)['decision']
    assert any(plan['kind'] == 'chain' and plan['jobs'] == ['first', 'second']
               for plan in permissive['plans'])


def test_back_to_back_handover_with_zero_gap_is_not_an_overlap():
    jobs = {
        'first': job('first', '09:00', '12:00', pay=20),
        'second': job('second', '12:00', '14:00', pay=22),
    }
    data = upstream({})
    data['employer_balance']['jobs'] = jobs
    data['employer_balance']['items'] = ['first', 'second']
    result = inspect(dict(QUERY, changeover_minutes=0), data, AT)['decision']
    check = result['transfer_checks']['first>second']
    assert check['status'] == 'chain_ready' and check['gap_minutes'] == 0
