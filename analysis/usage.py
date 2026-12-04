"""Record available native-worker usage from local Codex rollout metadata."""
import argparse
import json
import os
from pathlib import Path

from ledger import STATE

SESSION_ROOT = Path.home() / '.codex' / 'sessions'


def capture(parent, workers):
    run = json.loads((STATE/'run.json').read_text())
    target = STATE / 'worker_usage.jsonl'
    if target.exists():
        workers.difference_update(row['worker'] for row in map(json.loads,target.read_text().splitlines()))
    if not workers:
        return
    for path in sorted(SESSION_ROOT.rglob('rollout-*.jsonl'), reverse=True):
        # The rollout filename carries the UTC date and launch hour.
        if path.name[8:21] < run['start_utc'][:13]:
            continue
        with path.open() as stream:
            try:
                meta = json.loads(next(stream))['payload']
            except (StopIteration, ValueError, KeyError):
                continue
            source = meta.get('source')
            if not isinstance(source, dict):
                continue
            spawn = source.get('subagent',{}).get('thread_spawn',{})
            worker = spawn.get('agent_path')
            if spawn.get('parent_thread_id') != parent or worker not in workers:
                continue
            model = reasoning = usage = terminal = None
            for line in stream:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                payload = record.get('payload')
                if not isinstance(payload,dict):
                    continue
                if record['type'] == 'turn_context':
                    model,reasoning = payload.get('model'),payload.get('effort')
                if record['type'] == 'event_msg':
                    if payload.get('type') == 'token_count':
                        usage = (payload.get('info') or {}).get('total_token_usage') or usage
                    if payload.get('type') in ('task_complete','turn_aborted'):
                        terminal = record['timestamp']
            if terminal:
                with target.open('a') as out:
                    out.write(json.dumps({'worker':worker,'start_utc':meta.get('timestamp'),
                                          'terminal_utc':terminal,'model':model,'reasoning':reasoning,
                                          'usage':usage}) + '\n')
                workers.remove(worker)
                if not workers:
                    break
    if workers:
        print('Terminal rollout usage unavailable for',sorted(workers))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent_thread')
    parser.add_argument('workers',nargs='+')
    opts=parser.parse_args()
    capture(opts.parent_thread,set(opts.workers))
