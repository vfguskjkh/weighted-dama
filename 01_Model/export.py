"""Export Fig. 3 transition tables, a graph source and the Table I menu."""
import csv
import json
from pathlib import Path
import sys


def write(path, header, rows):
    with path.open('x', encoding='utf8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def generate(model, target):
    target.mkdir(exist_ok=False, parents=True)
    for name, initial in [('G','x'), ('R','Q')]:
        arcs = [(v, a, w) for v, edges in model[name].items() for a, w in edges.items()]
        write(target/(name+'.csv'), ['source','event','destination'], arcs)
        dot = ['digraph '+name+' {', '  rankdir=LR;', '  start [shape=point]; start -> '+initial+';']
        for v in model[name]:
            dot.append('  '+v+' [shape='+('doublecircle' if v in model['X_d'] else 'circle')+'];')
        for v, a, w in arcs:
            style = 'dashed' if a in model['tau'] else 'solid'
            dot.append(f'  {v} -> {w} [label="{a}",style={style}];')
        (target/(name+'.dot')).write_text('\n'.join(dot)+'\n',encoding='utf8',newline='\n')
        print(name, len(model[name]), len(arcs))
    facts = []
    for s in sorted(set(model['owner']) | set(model['protected']) | set(model['tau'])):
        kind = 'protected' if s in model['protected'] else 'hidden' if s in model['tau'] else 'owned'
        seen = ' '.join(k for k, obs in model['observation'].items() if s in obs)
        for rho, price in model['reports'].get(s, {'':''}).items():
            facts.append([s,kind,model['owner'].get(s,''),int(s not in model['tau']),seen,rho,price])
    write(target/'table_I.csv',['event','class','owner','controllable','observed_by','report','edit_cost'],facts)


if __name__ == '__main__':
    generate(json.loads(Path(sys.argv[1]).read_bytes()),Path(sys.argv[2]))
