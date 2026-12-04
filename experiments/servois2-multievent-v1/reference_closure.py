"""Supplement initial manifest with nested modules pinned in the prior AE1 run."""
from types import ModuleType
from pathlib import Path
import json
import sys

from audit import decode, read, sha
from run import ROOT, OUT, load, save


def main():
    folder = OUT / 'reference-closure'
    folder.mkdir(exist_ok=False)
    candidate = load('sv2_closure_candidate', 'experiments/binding-semantics-v2/model.py')
    oracle = load('sv2_closure_reference', 'experiments/binding-semantics-v2/oracle.py')
    pending, visited, paths = [candidate, oracle], set(), set()
    while pending:
        module = pending.pop()
        if id(module) in visited: continue
        visited.add(id(module))
        path = Path(module.__file__).resolve()
        if ROOT / 'experiments' not in path.parents: continue
        paths.add(path)
        pending.extend(value for value in vars(module).values() if isinstance(value, ModuleType) and getattr(value, '__file__', None))
    prior_folder = ROOT / 'results/active-entry-v1/2026-12-03/validated'
    prior_receipt = read(prior_folder.parent / 'delivery-verification.json')
    lock_path = prior_folder / 'plan.lock.json'
    assert sha(lock_path) == prior_receipt['artifacts'][lock_path.relative_to(ROOT).as_posix()]
    lock = read(lock_path)
    main_sources = read(OUT / 'validated/source-manifest.json')
    manifest = {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT).as_posix()
        digest = sha(path)
        old_snapshot = prior_folder / 'source-snapshot' / relative
        assert digest == lock['sources'][relative] == sha(old_snapshot), relative
        assert digest == prior_receipt['artifacts'][old_snapshot.relative_to(ROOT).as_posix()], relative
        snapshot = folder / 'snapshot' / relative
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(path.read_bytes())
        manifest[relative] = dict(sha256=digest, prior_snapshot=old_snapshot.relative_to(ROOT).as_posix(),
                                 listed_in_initial_manifest=relative in main_sources)
    save(folder / 'source-closure.json', dict(scope='post-run supplement; nested modules match pre-existing AE1 frozen sources',
        sources=manifest, prior_plan=lock_path.relative_to(ROOT).as_posix(), prior_plan_sha256=sha(lock_path),
        script_sha256=sha(Path(__file__)), python=sys.version))
    inputs = decode(read(OUT / 'validated/inputs.json'))
    records = decode(read(OUT / 'validated/records.json'))
    repeated = []
    for index, (case, old) in enumerate(zip(inputs, records)):
        a, b = candidate.assess(**case['query']), oracle.assess(**case['query'])
        assert a['status'] == b['status'] == old['full']
        if a['status'] == 'SAFE':
            assert a['state'] == b['state'] == old['hc2']['state'] == old['reference']['state']
        contexts = decode(read(OUT / 'validated' / f'{index:03d}' / 'prefixes.json'))
        events = {event['id']: event for event in case['query']['proposals']}
        for context in contexts:
            prefix = context['prefix']
            fresh = oracle.assess(initial=case['query']['initial'], history=[],
                proposals=[events[key] for key in prefix], edges=list(zip(prefix, prefix[1:])))
            assert fresh['status'] == context['reference']['status']
            if fresh['status'] == 'SAFE': assert fresh['state'] == context['reference']['state']
        repeated.append(dict(index=index, status=a['status'], prefixes=len(contexts)))
    for relative, entry in manifest.items(): assert sha(ROOT / relative) == entry['sha256']
    save(folder / 'records.json', repeated)
    result = dict(status='pass', source_paths=len(manifest),
        initially_unlisted=sum(not row['listed_in_initial_manifest'] for row in manifest.values()),
        repeated_inputs=len(repeated), repeated_model_calls=2 * len(repeated), repeated_prefixes=sum(r['prefixes'] for r in repeated),
        new_inputs=0, new_author_calls=0, scope='provenance supplement and reference rerun; not additional experimental samples')
    save(folder / 'summary.json', result)
    print(result)


if __name__ == '__main__': main()
