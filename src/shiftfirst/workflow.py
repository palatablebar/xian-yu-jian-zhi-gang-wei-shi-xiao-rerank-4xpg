from collections.abc import Mapping
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .runtime import Registry
from .shift_feasibility import service as shift_feasibility
from .county_jobs import service as county_jobs
from .visit_features import service as visit_features
from .decline_memory import service as decline_memory
from .employer_balance import service as employer_balance
from .shift_chain import service as shift_chain
from .shift_board import service as shift_board

TITLE = '县域兼职岗位时效重排'
CHANNELS = {
    'shift_feasibility': shift_feasibility,
    'county_jobs': county_jobs,
    'visit_features': visit_features,
    'decline_memory': decline_memory,
    'employer_balance': employer_balance,
    'shift_chain': shift_chain,
    'shift_board': shift_board,
}
SAMPLE = Path(__file__).resolve().parents[2] / 'sample_data' / 'operations.json'


def fixture():
    source = Path(os.environ.get('SERVICE_FIXTURE', SAMPLE))
    return json.loads(source.read_text(encoding='utf-8'))


def open_store(path=None):
    target = path or os.environ.get('SERVICE_DB', 'var/state.sqlite3')
    store = Registry(target, CHANNELS)
    store.provision(fixture())
    return store


def summarize(result):
    if result['status'] != 'served':
        return result
    return {'receipt': result.get('receipt'), 'result': result['result'],
            'versions': {stage['channel']: stage['revision'] for stage in result['trace']},
            'quarantined': {stage['channel']: stage['quarantined'] for stage in result['trace'] if stage['quarantined']}}


def demonstration():
    sample = fixture()
    with TemporaryDirectory(prefix='service-demo-') as directory:
        database = Path(directory) / 'decisions.sqlite'
        store = open_store(database)
        change = sample['change']
        channel = change['channel']
        baseline = store.decide(sample['request'])
        update = store.publish(channel, change['publication'])
        changed = open_store(database).decide(dict(sample['request'], at=change['after']))
        reversal = store.rollback(channel, change['rollback'])
        restored = open_store(database).decide(dict(sample['request'], at=change['restored']))
        dirty_request = sample['degraded']
        if not isinstance(dirty_request, Mapping):
            raise ValueError('degraded fixture must be a request object')
        degraded = store.decide(dirty_request)
        chain_request = sample['chain_request']
        chain_baseline = store.decide(chain_request)
        traffic = sample['traffic_change']
        traffic_update = store.publish(traffic['channel'], traffic['publication'])
        chain_after_traffic = open_store(database).decide(dict(chain_request, at=traffic['after']))
        traffic_reversal = store.rollback(traffic['channel'], traffic['rollback'])
        chain_restored = open_store(database).decide(dict(chain_request, at=traffic['restored']))
        return {'service': TITLE, 'baseline': summarize(baseline), 'publication': update,
                'changed': summarize(changed), 'rollback': reversal,
                'restored': summarize(restored), 'degraded': summarize(degraded),
                'chain_baseline': summarize(chain_baseline),
                'traffic_publication': traffic_update,
                'chain_after_traffic': summarize(chain_after_traffic),
                'traffic_rollback': traffic_reversal,
                'chain_restored': summarize(chain_restored)}
