"""Check which exact production source records were visible in a native worker's tools."""
import argparse
from collections import defaultdict
import json
import os

from ledger import STATE, open_db, render_batch
from usage import SESSION_ROOT


def tool_records(output):
    """Decode plain JSONL output and execution results that wrap it."""
    if isinstance(output, list):
        full = len(output) == 7 and output[0] in ('P','C')
        fragment = len(output) == 5 and output[0] == 'F'
        if full or fragment:
            yield output
        else:
            for item in output:
                yield from tool_records(item)
        return
    if isinstance(output, dict):
        if output.get('type') in ('input_text','text'):
            yield from tool_records(output.get('text'))
        if isinstance(output.get('output'), str):
            yield from tool_records(output['output'])
        if output.get('status') == 'fulfilled':
            yield from tool_records(output.get('value'))
        return
    if not isinstance(output,str):
        return
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped.startswith(('[','{')):
            continue
        try:
            value = json.loads(stripped)
        except ValueError:
            continue
        if isinstance(value, (list,dict)):
            yield from tool_records(value)


def check_workers(db, parent, batches):
    target = STATE / 'source_visibility.jsonl'
    already = set()
    if target.exists():
        already = {(row['batch'],row['worker']) for row in map(json.loads,target.read_text().splitlines())}
    assignments = STATE / 'assignments.jsonl'
    names = {bid:f'/root/batch_{bid:06}' for bid in batches}
    if assignments.exists():
        for line in assignments.read_text().splitlines():
            event = json.loads(line)
            if event['batch'] in names:
                names[event['batch']] = event['worker']
    remaining = {worker:bid for bid,worker in names.items() if (bid,worker) not in already}
    mismatches = 0
    for path in sorted(SESSION_ROOT.rglob('rollout-*.jsonl'),reverse=True) if remaining else ():
        with path.open() as stream:
            try:
                meta = json.loads(next(stream))['payload']
            except (StopIteration, ValueError, KeyError):
                continue
            src = meta.get('source')
            if not isinstance(src,dict):
                continue
            spawn = src.get('subagent',{}).get('thread_spawn',{})
            worker = spawn.get('agent_path')
            if spawn.get('parent_thread_id') != parent or worker not in remaining:
                continue
            bid = remaining.pop(worker)
            expected = {r[1]:r for r in render_batch(db,bid)}
            seen = set()
            spans = defaultdict(set)
            for line in stream:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if record['type'] != 'response_item':
                    continue
                p = record['payload']
                if p.get('type') not in ('custom_tool_call_output','function_call_output'):
                    continue
                output = p.get('output')
                for r in tool_records(output):
                    original = expected.get(r[1])
                    if original == r:
                        seen.add(r[1])
                    elif r[0]=='F' and original and isinstance(r[-1],str):
                        offset,length = r[2:4]
                        end = offset+len(r[-1])
                        if length==len(original[-1]) and 0<=offset<end<=length and original[-1][offset:end]==r[-1]:
                            spans[r[1]].add((offset,end))
            for n,intervals in spans.items():
                end = 0
                for start,last in sorted(intervals):
                    if start > end:
                        break
                    end = max(end,last)
                if end == len(expected[n][-1]):
                    seen.add(n)
            missing_p = sorted(n for n, r in expected.items() if r[0]=='P' and n not in seen)
            missing_c = sorted(n for n, r in expected.items() if r[0]=='C' and n not in seen)
            if not missing_p and not missing_c:
                with target.open('a') as out:
                    out.write(json.dumps({'batch':bid,'worker':worker,'records':len(expected),
                                          'primaries':sum(r[0]=='P' for r in expected.values())})+'\n')
            else:
                print(f'{bid:06} trace mismatch on {len(missing_p)} primary and {len(missing_c)} context rows')
                print('Rows requiring verification', (missing_p+missing_c)[:20])
                mismatches += 1
            if not remaining:
                break
    if remaining:
        print('Missing matching logs for', sorted(remaining.values()))
    return not (mismatches or remaining)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent')
    parser.add_argument('batches', type=int, nargs='+')
    opts = parser.parse_args()
    with open_db() as db:
        if not check_workers(db, opts.parent, opts.batches):
            raise SystemExit(1)
