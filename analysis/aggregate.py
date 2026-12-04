"""Reproduce the de-identified tables from accepted SQLite observations."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
import os
from pathlib import Path
from functools import partial as bind

from accept import CORE, FEATURES, SUPPORT, ASSERTIONS, RESPONSES, check
from ledger import BASE, STATE, open_db

RESULTS = BASE / 'results'
CLASS_LABELS = {
    'beta blockers':'beta blockers', 'beta blocker':'beta blockers',
    'selective serotonin reuptake inhibitors':'selective serotonin reuptake inhibitors',
    'ssri':'selective serotonin reuptake inhibitors', 'ssris':'selective serotonin reuptake inhibitors',
    'antidepressant':'antidepressants', 'antidepressants':'antidepressants', 'antibiotics':'antibiotics',
    'antibiotic':'antibiotics', 'benzodiazepines':'benzodiazepines', 'benzodiazepine':'benzodiazepines',
    'antihistamines':'antihistamines', 'antihistamine':'antihistamines',
    'steroids':'steroids', 'corticosteroids':'corticosteroids', 'supplements':'unnamed supplements',
}
SYMPTOMS = set("""
pounding_heartbeat rapid_heartbeat normal_rate_during_symptoms air_hunger breathing_awareness
head_pressure head_burning exaggerated_startle external_awareness sound_intolerance light_intolerance
touch_discomfort dizziness postural_symptoms heat_symptoms heaviness fatigue pem cognitive_complaint
sleep_disturbance cognitive_anxiety alarm_without_worry secondary_distress initiating_worry
""".split())


def csv_file(directory, name, columns, rows):
    path = directory / (name + '.csv')
    temp = path.with_suffix('.tmp')
    with temp.open('w', encoding='utf-8', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(columns)
        writer.writerows(rows)
    temp.replace(path)


def coverage(db, collection):
    rows = [('collection', k, v) for k, v in sorted(collection.items()) if k != 'batches']
    rows.extend(('collection_documented', k, v) for k, v in (
        ('archive_post_records_scanned', 123510), ('subreddit_posts_retained', 102510)))
    grouped = dict(db.execute('SELECT status,COUNT(*) FROM message GROUP BY status'))
    for s in ('findings','no_finding','unavailable','failed','pending'):
        rows.append(('message', s, grouped.get(s, 0) +
                     (collection.get('unreadable_thread_messages_from_index',0) if s == 'unavailable' else 0)))
    rows.extend(('batch', k, v) for k, v in db.execute('SELECT status,COUNT(*) FROM batch GROUP BY status'))
    rows.append(('batch', 'planned_total', db.execute('SELECT COUNT(*) FROM batch').fetchone()[0]))
    for k, v in db.execute("""SELECT status,COUNT(*) FROM (
            SELECT CASE WHEN t.read_error IS NOT NULL THEN 'unavailable'
                        WHEN SUM(m.status='pending' OR m.status='failed')=0 THEN 'terminal'
                        WHEN SUM(m.status='findings' OR m.status='no_finding')>0 THEN 'partial'
                        ELSE 'pending' END AS status
            FROM thread t LEFT JOIN message m ON m.thread=t.id GROUP BY t.id)
            GROUP BY status"""):
        rows.append(('thread', k, v))
    for k, v in db.execute('SELECT query,COUNT(*) FROM membership GROUP BY query'):
        rows.append(('query_membership', k, v))
    check(sum(grouped.values()) == collection['posts'] + collection['comments'], 'Message partition mismatch')
    return rows, grouped


def presentations(observations, links, allowed):
    parents = {}

    def root(key):
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    for obs in observations:
        if obs['episode'] is not None and obs['account'] is not None:
            key = (obs['n'], obs['episode'])
            parents[key] = key
    unresolved = 0
    for link in links:
        if link['support'] not in allowed:
            continue
        a, b = (link['n'], link['episode']), (link['other_n'], link['other_episode'])
        if a in parents and b in parents:
            parents[root(a)] = root(b)
        else:
            unresolved += 1

    groups = defaultdict(set)
    ever = defaultdict(set)
    for o in observations:
        if o['assertion'] not in allowed or o['account'] is None:
            continue
        account, feat = o['account'], o['feature']
        key = (o['n'], o['episode'])
        # Isolate observations with unresolved episode continuity.
        group = root(key) if key in parents else ('isolated', o['id'])
        groups[account, group].add(feat)
        ever[account].add(feat)
    coherent = defaultdict(set)
    for (account, _), reported in groups.items():
        coherent[account].add(frozenset(reported))
    return coherent, ever, unresolved


def aggregate(db, partial, *, collection=None, output=RESULTS):
    if collection is None:
        collection = json.loads((STATE / 'inventory.json').read_text())
    rows, counts = coverage(db, collection)
    if not partial:
        check(not (counts.get('pending', 0) or counts.get('failed', 0)),
              'Unresolved messages remain. Use --partial for a deliberately labelled coverage snapshot.')
    check(db.execute('PRAGMA quick_check').fetchone()[0] == 'ok', 'SQLite integrity check failed')
    check(not db.execute("""
        SELECT 1 FROM message m JOIN batch b ON m.batch=b.id
        WHERE (b.status='accepted') != (m.status IN ('findings','no_finding')) LIMIT 1
        """).fetchone(), 'Accepted batch and message status disagree')
    check(not db.execute("""
        SELECT 1 FROM message m LEFT JOIN observation o ON m.n=o.n
        WHERE m.status='findings' AND o.n IS NULL OR m.status!='findings' AND o.n IS NOT NULL LIMIT 1
        """).fetchone(), 'Message and evidence disagree')
    directory = output / 'partial' if partial else output
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    write = bind(csv_file, directory)

    observations = list(db.execute('SELECT o.*,m.account FROM observation o JOIN message m USING(n)'))
    links = list(db.execute('SELECT * FROM episode_link'))
    accounted = {r[0] for r in db.execute(
        "SELECT DISTINCT account FROM message WHERE account IS NOT NULL AND status IN ('findings','no_finding')")}
    fully_reviewed_accounts = db.execute("""
        SELECT COUNT(*) FROM (
            SELECT account FROM message WHERE account IS NOT NULL GROUP BY account
            HAVING SUM(status IN ('pending','failed'))=0 AND SUM(status IN ('findings','no_finding'))>0
        )""").fetchone()[0]
    relevant = {o['account'] for o in observations if o['account'] is not None}
    check(relevant <= accounted, 'Relevant account lacks a processed message')
    write('reporting_units', ('measure','count'), (
        ('processed_distinct_accounts',len(accounted)), ('fully_reviewed_distinct_accounts',fully_reviewed_accounts),
        ('relevant_distinct_accounts',len(relevant)),
        ('relevant_messages',len({o['n'] for o in observations})), ('observations',len(observations)),
        ('unattributable_messages_with_findings',len({o['n'] for o in observations if o['account'] is None})),
        ('unattributable_observations',sum(o['account'] is None for o in observations)),
        ('episode_links',len(links))))

    coherent, ever, unresolved = presentations(observations, links, SUPPORT)
    clear, ever_clear, unresolved_clear = presentations(observations, links, {'clear'})
    scores = {}
    overlap_rows = []
    combinations_rows = []
    composition_rows = []
    patterns = [combo for k in (1,2,3) for combo in combinations('ABC', k)]
    for label, presentations_by_account, by_account, missing in (
            ('inclusive', coherent, ever, unresolved), ('clear', clear, ever_clear, unresolved_clear)):
        scores[label] = {a: max((len(fs & CORE) for fs in presentations_by_account.get(a, [])), default=0)
                         for a in relevant}
        distribution = Counter(scores[label].values())
        ever_distribution = Counter(len(by_account.get(a, set()) & CORE) for a in relevant)
        check(sum(distribution.values()) == len(relevant) == sum(ever_distribution.values()),
              'Overlap categories do not partition relevant accounts')
        for k in range(4):
            overlap_rows.append((label,k,distribution[k],ever_distribution[k],len(relevant)))
        highest_patterns = {}
        composition_counts = Counter()
        for account, score in scores[label].items():
            groups = presentations_by_account.get(account, ())
            patterns_at_maximum = sorted({''.join(sorted(fs & CORE)) for fs in groups
                                          if len(fs & CORE) == score and score})
            highest_patterns[account] = patterns_at_maximum
            ever_pattern = ''.join(sorted(by_account.get(account,set()) & CORE))
            check(score <= len(ever_pattern), 'Coherent overlap exceeds account-ever overlap')
            composition_counts[score, '+'.join(patterns_at_maximum) or 'none', ever_pattern or 'none'] += 1
        composition_rows.extend((label,*key,value) for key,value in sorted(composition_counts.items()))
        for combo in patterns:
            need = set(combo)
            account_ever = {a for a, feats in by_account.items() if need <= feats}
            coherent_any = {a for a, groups in presentations_by_account.items() if any(need <= fs for fs in groups)}
            exact = {a for a, groups in presentations_by_account.items() if any(need == fs & CORE for fs in groups)}
            check(exact <= coherent_any <= account_ever, 'Core combination subset mismatch')
            highest = sum(''.join(combo) in highest_patterns[a] for a in exact)
            combinations_rows.append((label,''.join(combo),len(account_ever),len(coherent_any),len(exact),highest))
        rows.append(('link', f'unresolved_{label}', missing))
    check(all(scores['clear'][a] <= scores['inclusive'][a] for a in relevant), 'Clear exceeds inclusive overlap')
    write('coverage', ('domain','measure','count'), rows)
    write('overlap', ('support','core_count','highest_coherent_accounts','account_ever_accounts',
                          'distinct_relevant_accounts_denominator'), overlap_rows)
    write('core_combinations', ('support','core_features','account_ever','coherent_contains',
                                    'coherent_exact_presentation','coherent_exact_at_highest'), combinations_rows)
    write('overlap_composition', ('support','highest_core_count','highest_coherent_patterns',
                                       'account_ever_pattern','accounts'), composition_rows)

    grouped_features = defaultdict(list)
    treatments = defaultdict(list)
    modifiers = defaultdict(list)
    for o in observations:
        a, feat, assertion = o['account'], o['feature'], o['assertion']
        group = scores['inclusive'][a] if a is not None else 'unattributable'
        grouped_features[feat,'all'].append(o)
        grouped_features[feat,group].append(o)
        if assertion in SUPPORT and feat == 'treatment_use':
            detail = json.loads(o['detail'])
            name = ' '.join(detail['name'].casefold().split())
            # Known aliases are specific to the intervention name.
            name = {'ldn':'low-dose naltrexone','lyrica':'pregabalin','klonopin':'clonazepam',
                    'sgb':'stellate ganglion block','intravenous immunoglobulin':'ivig'}.get(name,name)
            substance = name.removesuffix(' (agent unspecified)')
            scope = 'class_only' if substance in CLASS_LABELS or substance != name else 'named'
            name = CLASS_LABELS.get(substance,substance)
            if name[0] in '=+-@':
                name = "'" + name
            for grouping in ('all',group):
                treatments[grouping,scope,name,'actual_use'].append(o)
                treatments[grouping,scope,name,detail['response']].append(o)
                if detail.get('adverse'):
                    treatments[grouping,scope,name,'adverse_reported'].append(o)
        if assertion in SUPPORT and feat.endswith('_modifier'):
            effect = json.loads(o['detail']).get('effect','unclear')
            for grouping in ('all',group):
                modifiers[grouping,feat,effect].append(o)

    def totals(os):
        return (len({o['account'] for o in os if o['account'] is not None}),
                len({o['n'] for o in os}),
                len(os), len({o['n'] for o in os if o['account'] is None}))

    feature_rows = []
    for feat in sorted(FEATURES):
        for group in ('all', 0, 1, 2, 3, 'unattributable'):
            entries = grouped_features[feat,group]
            for assertion in ('inclusive',*sorted(ASSERTIONS)):
                for provenance in ('any','direct','endorsement'):
                    es = [o for o in entries
                          if (o['assertion'] in SUPPORT if assertion == 'inclusive' else o['assertion'] == assertion)
                          and (provenance == 'any' or o['provenance'] == provenance)]
                    feature_rows.append((feat,group,assertion,provenance,*totals(es)))
    statistics = ('distinct_accounts','relevant_messages','observations','unattributable_messages')
    write('feature_counts', ('feature','highest_inclusive_overlap','support','provenance',*statistics), feature_rows)
    write('treatment_response', ('highest_inclusive_overlap','name_scope','treatment','response_or_actual_use',*statistics),
             [(*key,*totals(os)) for key,os in sorted(treatments.items(), key=lambda item: tuple(map(str,item[0])))])
    write('modifier_effects', ('highest_inclusive_overlap','modifier','effect',*statistics),
             [(*key,*totals(os)) for key,os in sorted(modifiers.items(), key=lambda item: tuple(map(str,item[0])))])

    pairs, triples, extensions, multi_extensions, matrix = (Counter() for _ in range(5))
    for groups in coherent.values():
        ps, ts, additions, joint_additions, ms = (set() for _ in range(5))
        for fs in groups:
            symptom_set = sorted(fs & SYMPTOMS)
            ps.update(combinations(symptom_set, 2))
            ts.update(combinations(symptom_set, 3))
            if CORE <= fs:
                additions.update(fs - CORE - {'treatment_use'})
                joint_additions.update(combinations(symptom_set, 2))
                joint_additions.update(combinations(symptom_set, 3))
            matrix_features = sorted(fs & (SYMPTOMS | CORE))
            ms.update((f,f) for f in matrix_features)
            ms.update(combinations(matrix_features, 2))
        pairs.update(ps)
        triples.update(ts)
        extensions.update(additions)
        multi_extensions.update(joint_additions)
        matrix.update(ms)
    write('associated_combinations', ('feature_1','feature_2','feature_3','coherent_accounts'),
             [(a,b,'',num) for (a,b),num in sorted(pairs.items())] +
             [(*combo,num) for combo,num in sorted(triples.items())])
    write('three_core_extensions', ('additional_feature','coherent_accounts'),
             [(f,extensions[f]) for f in sorted(FEATURES-CORE-{'treatment_use'})])
    write('three_core_extension_combinations', ('additional_features','coherent_accounts'),
          [('+'.join(combo),count) for combo,count in sorted(multi_extensions.items())])
    labels = sorted(SYMPTOMS | CORE)
    check(all(matrix[a,b] <= min(matrix[a,a],matrix[b,b]) for a,b in combinations(labels,2)),
          'Pair count exceeds a marginal')
    write('coreporting_matrix', ('feature',*labels),
             [(a,*(matrix[tuple(sorted((a,b)))] for b in labels)) for a in labels])
    print(f"{sum(counts.get(k,0) for k in ('findings','no_finding')):,} processed messages, "
          f"{len(relevant):,} relevant accounts and {len(observations):,} observations")


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--partial', action='store_true')
    parser.add_argument('--research-db', type=Path, help='Read an unpacked research database and write to work/recomputed/')
    args = parser.parse_args()
    if args.research_db and args.partial:
        parser.error('The research database contains the completed review.')
    with (open_db(args.research_db) if args.research_db else open_db()) as database:
        database.execute('BEGIN')
        if args.research_db:
            inventory = dict(database.execute('SELECT measure, count FROM inventory'))
            aggregate(database, False, collection=inventory, output=BASE.parent / 'work/recomputed')
        else:
            aggregate(database, args.partial)
