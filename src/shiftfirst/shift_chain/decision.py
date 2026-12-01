from datetime import datetime

from ..semantics import count, outcome, optional_choice

SINGLE = 'single'
CHAIN = 'chain'
MODES = (SINGLE, CHAIN)
DEFAULT_BUFFER_MINUTES = 15

# 换场校验结论
OVERLAP = 'overlapping_shifts'
UNVERIFIED = 'transfer_unverified'
TOO_TIGHT = 'transfer_buffer_too_tight'
CHAIN_READY = 'chain_ready'


def changeover_minutes(request):
    return count(request, 'changeover_minutes', DEFAULT_BUFFER_MINUTES, lower=0, upper=120)


def transfer_minutes(first, second, transfers):
    """返回核实到的换场车程；同片区为 0，跨片区无核实记录时为 None。"""
    if first['district'] == second['district']:
        return 0
    return transfers.get(first['district'], {}).get(second['district'])


def transfer_check(first, second, transfers, buffer_minutes):
    """连班换场依据，供首屏展示与回执复现。"""
    first_finish = datetime.fromisoformat(first['finish'])
    second_start = datetime.fromisoformat(second['start'])
    gap = (second_start - first_finish).total_seconds() / 60
    # 半开区间：下班时刻与上班时刻相等不算重叠；second 早于 first 下班才是时间重叠。
    if second_start < first_finish:
        return {'status': OVERLAP, 'gap_minutes': gap, 'travel_minutes': None, 'slack_minutes': None}
    travel = transfer_minutes(first, second, transfers)
    if travel is None:
        return {'status': UNVERIFIED, 'gap_minutes': gap, 'travel_minutes': None, 'slack_minutes': None}
    slack = gap - travel
    status = CHAIN_READY if slack >= buffer_minutes else TOO_TIGHT
    return {'status': status, 'gap_minutes': gap, 'travel_minutes': travel,
            'slack_minutes': slack, 'buffer_minutes': buffer_minutes}


def earnings(job):
    hours = (datetime.fromisoformat(job['finish']) - datetime.fromisoformat(job['start'])).total_seconds() / 3600
    return round(hours * job['pay'], 2)


def pair_earnings(first, second):
    return round(earnings(first) + earnings(second), 2)


def build_plans(pool, transfers, buffer_minutes, size):
    """按时间序贪心组连班，连班优先且每岗最多出现一次。"""
    jobs = pool['jobs']
    slate = list(pool['items'])
    rank = {key: index for index, key in enumerate(slate)}
    # 雇主平衡给出的是分数序；连班衔接必须遵循当天时间先后，分数仅作同时刻并列的次序。
    ordered = sorted((key for key in slate if key in jobs),
                     key=lambda key: (jobs[key]['start'], rank[key]))
    reasons = dict(pool.get('reasons', {}))
    # 先对全部有序对评估换场依据，确保即便某岗位被前一个连班占用，
    # 其余连班失效原因（重叠/未核实/余量不足）仍完整进入回执。
    checks = {}
    for index, key in enumerate(ordered):
        for other in ordered[index + 1:]:
            checks[f'{key}>{other}'] = transfer_check(jobs[key], jobs[other],
                                                       transfers, buffer_minutes)
    used = set()
    plans = []
    for index, key in enumerate(ordered):
        if key in used or len(plans) >= size:
            break
        first = jobs[key]
        # 按时间序向后取第一个换场校验通过的空闲岗位：重叠/未核实/余量不足的
        # 中间岗位只记录原因，不阻断与更晚岗位的合法连班。
        successor = next((other for other in ordered[index + 1:]
                          if other not in used and checks[f'{key}>{other}']['status'] == CHAIN_READY), None)
        if successor is not None:
            other = successor
            plans.append({'kind': 'chain', 'jobs': [key, other],
                          'start': first['start'], 'finish': jobs[other]['finish'],
                          'earnings': pair_earnings(first, jobs[other]),
                          'transfer': checks[f'{key}>{other}']})
            used.add(key)
            used.add(other)
        else:
            plans.append({'kind': 'single', 'jobs': [key],
                          'start': first['start'], 'finish': first['finish'],
                          'earnings': earnings(first)})
            used.add(key)
    for other in ordered:
        if other not in used and len(plans) < size:
            job = jobs[other]
            plans.append({'kind': 'single', 'jobs': [other],
                          'start': job['start'], 'finish': job['finish'],
                          'earnings': earnings(job)})
            used.add(other)
    for pair, check in checks.items():
        if check['status'] != CHAIN_READY:
            reasons[pair] = check['status']
    return plans, reasons, checks


def evaluate(rows, request, upstream, at):
    pool = upstream['employer_balance']
    feasibility = upstream['shift_feasibility']
    mode = optional_choice(request, 'chain_mode', MODES, SINGLE)
    transfers = feasibility.get('transfers', {})
    if mode == SINGLE:
        return outcome(pool['items'], reasons=pool.get('reasons', {}), jobs=pool['jobs'],
                       county=pool['county'], chain_mode=SINGLE, plans=[], transfers=transfers)
    buffer_minutes = changeover_minutes(request)
    plans, reasons, checks = build_plans(pool, transfers, buffer_minutes,
                                         count(request, 'limit', 4, upper=20))
    items = [key for plan in plans for key in plan['jobs']]
    return outcome(items, reasons=reasons, jobs=pool['jobs'], county=pool['county'],
                   chain_mode=CHAIN, changeover_minutes=buffer_minutes,
                   plans=plans, transfers=transfers, transfer_checks=checks)
