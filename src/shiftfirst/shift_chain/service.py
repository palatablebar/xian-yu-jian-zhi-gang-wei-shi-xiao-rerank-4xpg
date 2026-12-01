from .decision import evaluate

# 连班规划是纯计算阶段：没有独立发布渠道，换场车程复用 shift_feasibility 的已发布版本。
UPSTREAM = ('shift_feasibility', 'employer_balance')
PURE = True


def run(rows, request, context, at):
    dependencies = {name: context[name] for name in UPSTREAM}
    return evaluate(rows, request, dependencies, at)


def inspect(request, upstream, at):
    known = {key: upstream[key] for key in UPSTREAM}
    decision = run([], request, known, at)
    return {'evaluated': 0, 'rejected': [], 'decision': decision}
