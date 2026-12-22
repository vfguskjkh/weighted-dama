"""Check and export retained graphs, using only serialized evidence and the standard library."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import io
import json


ROOT = Path(__file__).resolve().parents[1]

CERT = '05_Optimality_Certificates'
EXP = '04_Experiments'
MODEL = ROOT / '01_Model'
CASES = [f'M{i}' for i in range(1, 7)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    with path.open(encoding='utf8', newline='') as stream:
        return list(csv.DictReader(stream))


def read(path):
    return json.loads(path.read_bytes())


def as_csv(header, data):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(data)
    return stream.getvalue().encode('utf8')


def replay(folder, model_dir=MODEL):
    """Follow actual concrete transitions; retain the true and reported words separately."""
    graph, upper = [read(folder / f) for f in ('partial.json', 'upper.json')]
    cfg = graph['cfg']
    model = read(model_dir / 'model.json')
    zname = 'M3' if cfg == 'M3' else 'M1'
    z = rows(model_dir / (zname + '_Z.csv'))
    adj = defaultdict(list)
    for a in rows(model_dir / (zname + '_Z_edges.csv')):
        adj[int(a['src'])].append((a['sigma'], a['action'], int(a['eta']), int(a['dst'])))
    nodes, keys = graph['nodes'], graph['keys']
    policy = {int(k): a for k, a in upper['policy'].items()}
    rc = {int(i): pair for i, pair in upper['rank_cost'].items()}
    retained = defaultdict(dict)
    for i, a, c, j in upper['edges']:
        require(a not in retained[i], 'duplicate action')
        retained[i][a] = (c, j)
    require(graph['initial'] == upper['initial'] == 0 and 0 in rc, 'initial state')
    require(len(set(map(str, keys))) == len(keys), 'split local key')
    require(len(upper['extension']) == len(keys), 'partial selector coverage')
    arcs = set()
    by_stage = {s: k for k, block in enumerate(model['rounds']) for s in block}
    groups = {}
    for k, key in enumerate(keys):
        owner, b, h, s, eta = key
        a = upper['extension'][k]
        require(a in graph['menus'][k] and policy.get(k, a) == a, 'selector')
        if cfg in ('M5', 'M6') and not eta:
            stage = by_stage[s]
            tag = (stage, s if cfg == 'M6' else None)
            require(groups.setdefault(tag, a == 'com') == (a == 'com'), 'request rule')
            if graph['mask'] is not None:
                require((a == 'com') == (graph['mask'][stage] == '1'), 'wrong mask')
    for i, a, c, j in graph['edges']:
        if i not in rc:
            continue
        key = nodes[i][-1]
        if key is None or policy[key] == a:
            arcs.add((i, a, c, j))
    require(arcs == set(map(tuple, upper['edges'])), 'retained graph differs')
    require(set(policy) == {nodes[i][-1] for i in rc if nodes[i][4]}, 'reachable keys')
    targets = {i for i in rc if nodes[i][-2] == 'T'}
    require(targets == set(upper['targets']) and targets, 'targets')
    for i, (r, v) in rc.items():
        Y, q, Bs, H, s, t, kind, k = nodes[i]
        require(Y and q in model['R'] and kind in ('V1', 'V2', 'T'), 'failure')
        if s:
            owner = model['owner'][s]
            require(keys[k] == [owner, Bs[owner-1], H, s, t], 'key')
        else:
            require(k is None, 'spurious key')
        if i in targets:
            require(not retained[i] and set(Y) <= set(model['X_d']) and (r, v) == (0, 0), 'target')
        else:
            pairs = list(retained[i].values())
            require(pairs and (not s or len(pairs) == 1), 'deadlock or multiple choices')
            require(r == max(1+rc[j][0] for c, j in pairs), 'rank')
            require(v == max(c+rc[j][1] for c, j in pairs), 'cost')
    seen = defaultdict(set)
    records = {}
    taken = set()

    def walk(p, i, word, plant, out, vertices, costs, calls):
        x = z[p]
        Y, q, B, H, s, eta, kind, k = nodes[i]
        require((x['q'], x['pending'], int(x['eta'])) == (q, s, eta), 'phase')
        require(x['x'] in Y and all(p in graph['beliefs'][b] for b in B), 'belief')
        seen[i].add(x['x'])
        if not adj[p]:
            require(i in targets and x['x'] in model['X_d'], 'uncertified termination')
            rec = (plant, out, vertices, costs, calls)
            desc, ends = records.setdefault(word, (rec, set()))
            require(rec == desc and x['x'] not in ends, 'ambiguous record or duplicate path')
            ends.add(x['x'])
            return
        kept = 0
        for f, a, t, dest in adj[p]:
            if f in model['tau']:
                require(not s and not a, 'hidden transition')
                walk(dest, i, word, plant, out, vertices, costs, calls)
                kept += 1
                continue
            if s and a != policy[k]:
                continue
            label = a or f
            cost, j = retained[i][label]
            taken.add((i, label, cost, j))
            paid = (13 if cfg == 'M2' else 2) if a == 'com' else model['reports'][f][a] if a else 0
            require(paid == cost and (not a or (s, eta) == (f, t)), 'event or fee')
            if a == 'com':
                require(not eta and cfg != 'M3' and nodes[j][4:6] == [s, 1], 'communication')
                if cfg == 'M4':
                    require(nodes[j][3] is None, 'payload')
                else:
                    require(graph['packets'][nodes[j][3]] == [s, B], 'pre-session snapshot')
            else:
                require(nodes[j][3] == H, 'unpaid packet change')
            rho = f if f in model['protected'] else a if a not in ('', 'com', '-') else ''
            require(nodes[j][1] == (model['R'][q][rho] if rho else q), 'output prefix')
            token = f if not a else f'com({f})' if a == 'com' else f'rep{eta}({f},{a})'
            walk(dest, j, word+(token,), plant+(() if a else (f,)), out+((rho,) if rho else ()),
                 vertices+(j,), costs+(costs[-1]+cost,), calls+((s,) if a == 'com' else ()))
            kept += 1
        require(kept > 0, 'missing concrete transition')

    walk(0, 0, (), (), (), (0,), (0,), ())
    require(set(seen) == set(rc) and taken == arcs, 'disconnected graph')
    require(all(v == set(nodes[i][0]) for i, v in seen.items()), 'inexact plant estimate')
    require(all(ends == set(model['X_d']) for desc, ends in records.values()), 'incomplete record')
    hist = Counter(d[3][-1] for d, ends in records.values())
    require(max(hist) == upper['cost'] == rc[0][1] and upper['rank'] == rc[0][0], 'root')
    require(len(records) == 144 and sum(len(ends) for d, ends in records.values()) == 288, 'path counts')
    return graph, upper, rc, arcs, policy, records, hist


def crosscheck(base, model_dir=MODEL):
    """Compute physical path histograms for the six cases and all fixed plans."""
    main = []
    fixed_paths = fixed_count = 0
    for name in CASES + [f'M5_{i:06b}' for i in range(64)]:
        trial = name+'_1'
        g, u, rc, arcs, policy, records, hist = replay(base/CERT/trial, model_dir)
        result = read(base/EXP/trial/'result.json')
        sizes = (len(rc), len(arcs), len(policy), len(u['targets']), max(hist), rc[0][0])
        require(sizes == tuple(result[k] for k in
                ('policy_states','policy_edges','policy_keys','targets','upper','rank')), 'summary '+trial)
        paths = sum(len(ends) for desc, ends in records.values())
        if name not in CASES:
            fixed_count += 1
            fixed_paths += paths
            continue
        costs, requests, modes = Counter(), Counter(), Counter()
        for (plant, _, _, paid, calls), ends in records.values():
            call = ' '.join(calls) or 'none'
            costs[str(paid[-1])] += len(ends)
            requests[call] += len(ends)
            modes[plant[0]+' / '+call] += len(ends)
        main.append(dict(run=trial, paths=paths, records=len(records), states=len(rc), edges=len(arcs),
                         keys=len(policy), cost_histogram=costs, requests=requests, mode_requests=modes,
                         optimum=max(hist), targets=len(u['targets'])))
    return dict(main=main, fixed64_matches=fixed_count, fixed_paths=fixed_paths)


def export(folder, model_dir=MODEL):
    graph, upper, rc, arcs, policy, records, hist = replay(folder, model_dir)
    vs = graph['nodes']
    files = {}
    files['nodes.csv'] = as_csv(
        ['id', 'Y', 'q', 'B1', 'B2', 'B3', 'H', 'sigma', 'eta', 'kind', 'key', 'rank', 'cost_to_go'],
        ([i, ' '.join(vs[i][0]), vs[i][1], *vs[i][2], *vs[i][3:], *rc[i]] for i in sorted(rc)))
    files['edges.csv'] = as_csv(['src', 'event_or_action', 'cost', 'dst'], sorted(arcs))
    files['decisions.csv'] = as_csv(['key', 'owner', 'belief', 'packet', 'sigma', 'eta', 'choice'],
                                    ([k, *graph['keys'][k], a] for k, a in sorted(policy.items())))
    files['records.csv'] = as_csv(
        ['id', 'plant_observable', 'nominal_output', 'record', 'requests', 'cost', 'terminal_Y', 'vertex_trace', 'cumulative_cost'],
        ([i, ' '.join(plant), ' '.join(out), ' '.join(word), ' '.join(calls), paid[-1],
          ' '.join(sorted(ends)), ' '.join(map(str, ids)), ' '.join(map(str, paid))]
         for i, (word, ((plant, out, ids, paid, calls), ends)) in enumerate(sorted(records.items()))))
    dot = ['digraph policy {', '  rankdir=LR;', '  node [shape=box,fontname="Helvetica"];',
           '  start [shape=point]; start -> v0;']
    for i in sorted(rc):
        shape = 'doublecircle' if i in upper['targets'] else 'ellipse' if vs[i][4] else 'box'
        dot.append(f'  v{i} [shape={shape},label="{i} / {vs[i][-2]}\\nr={rc[i][0]}, C={rc[i][1]}"];')
    for i, a, c, j in sorted(arcs):
        dot.append(f'  v{i} -> v{j} [label="{a} / {c}"];')
    files['policy.dot'] = ('\n'.join(dot)+'\n').encode()
    return files, dict(hist)
