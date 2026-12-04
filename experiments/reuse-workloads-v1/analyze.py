"""Descriptive paired stream costs; no significance or independent-query claim."""
from collections import Counter,defaultdict
import statistics

from support import OUT,read,save,decode,encode


def main():
    validation=OUT/'validation-initial';measured=OUT/'benchmark-with-partition'
    assert read(validation/'summary.json')['status']==read(measured/'summary.json')['status']=='pass'
    inputs=read(validation/'inputs.json')
    fixtures={f['id']:f for f in inputs['fixtures']}
    checks=[decode(line) for line in (validation/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    checked=defaultdict(list)
    for row in checks:
        checked[row['stream']].append(row)
    repeats=read(measured/'stream-repeats.json')
    times={(r['stream'],r['repeat'],r['mode']):r['total_ms'] for r in repeats}
    modes=['full','exact_memo','fresh_partition','certificate']
    details=[];buckets=defaultdict(list)
    for stream in inputs['streams']:
        name=stream['id'];f=fixtures[stream['fixture']]
        pairs=[]
        for repeat in range(3):
            cost={mode:times[name,repeat,mode] for mode in modes}
            pairs.append(dict(certificate_over_full=cost['certificate']/cost['full'],
                              certificate_over_partition=cost['certificate']/cost['fresh_partition'],
                              partition_over_full=cost['fresh_partition']/cost['full'],
                              memo_over_full=cost['exact_memo']/cost['full']))
        rows=checked[name]
        record=dict(stream=name,axes=f['axes'],profile=stream['profile'],queries=len(rows),
                    certificate_hits=sum(r['results']['certificate']['cache_hit'] for r in rows),
                    memo_hits=sum(r['results']['exact_memo']['cache_hit'] for r in rows),
                    actual_region_min=min(r['region_size'] for r in rows),actual_region_max=max(r['region_size'] for r in rows),
                    median_total_ms={mode:statistics.median(times[name,repeat,mode] for repeat in range(3)) for mode in modes},
                    paired_ratios=pairs,median_paired_ratios={k:statistics.median(p[k] for p in pairs) for k in pairs[0]})
        details.append(record)
        buckets[('all' if f['axes']['region']=='all' else 'split',stream['profile'])].append(record)
    groups=[]
    for (connectivity,profile),records in buckets.items():
        ratios=[p for row in records for p in row['paired_ratios']]
        groups.append(dict(seed_connectivity=connectivity,profile=profile,streams=len(records),
                           queries=sum(r['queries'] for r in records),certificate_hits=sum(r['certificate_hits'] for r in records),
                           memo_hits=sum(r['memo_hits'] for r in records),
                           median_paired_ratios={k:statistics.median(p[k] for p in ratios) for k in ratios[0]},
                           certificate_slower_than_full_streams=sum(r['median_paired_ratios']['certificate_over_full']>1 for r in records),
                           certificate_slower_than_partition_streams=sum(r['median_paired_ratios']['certificate_over_partition']>1 for r in records)))
    summary=dict(status='pass',streams=len(details),matrix_queries=len(checks),
                 certificate_hits=sum(r['certificate_hits'] for r in details),memo_hits=sum(r['memo_hits'] for r in details),
                 certificate_slower_than_full_streams=sum(r['median_paired_ratios']['certificate_over_full']>1 for r in details),
                 certificate_slower_than_partition_streams=sum(r['median_paired_ratios']['certificate_over_partition']>1 for r in details),
                 partition_slower_than_full_streams=sum(r['median_paired_ratios']['partition_over_full']>1 for r in details),
                 label_counts=Counter(r['reference']['status'] for r in checks),
                 scope='Descriptive medians of paired 12-query stream costs, three repeats; no statistical significance or real-world workload claim')
    save(OUT/'analysis.json',dict(summary=summary,groups=groups,streams=details))
    print(encode(summary),flush=True)
    for group in groups:
        print(encode(group),flush=True)


if __name__=='__main__':
    main()
