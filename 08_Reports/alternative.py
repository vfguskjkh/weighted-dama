"""Check the hand-specified Section V-C policy on the M1 model.

Run from the reproduction repository with
    python 08_Reports/alternative.py NEW_OUTPUT_DIR

Only policy-reachable vertices are expanded. Graph.expand retains the complete
menu at each such vertex, so partial.json can also contain unexpanded siblings.
"""

import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(ROOT / folder)
    for folder in ("01_Model", "02_Incremental_MILP", "03_Independent_Verification")
]

from fig3 import OWNER, RSET, SSET, TARGET, Rules, check, save
from graph import Graph
from replay import replay


ALPHA = ("t",) + RSET
BETA = ("u",) + SSET


def decode(z_index, belief, event, field):
    """Read one bit, requiring agreement across the compatible Z states."""
    # The event and pre-request phase are known from the key or packet label.
    # At alpha the reference state is Qmij. At beta it is Zmijk.
    layout = "Qmij" if event in ALPHA else "Zmijk"
    offset = layout.index(field)
    bits = set()
    for z in belief:
        _, q, pending, eta = z_index[z]
        if pending == event and eta == 0:
            check(len(q) == len(layout) and q[0] == layout[0] and q[offset] in "01",
                  f"unexpected reference state for {event} at Z index {z}")
            bits.add(q[offset])
    check(len(bits) == 1, f"cannot decode {field} uniquely for {event}: {sorted(bits)}")
    return bits.pop()


def decide(key, z_index):
    """Use only the owner's local key and the static reference index."""
    owner, belief, packet, event, eta = key
    check(owner == OWNER[event] and eta in (0, 1), "invalid local key")
    if event in ALPHA:
        if not eta and decode(z_index, belief, event, "m") == "0":
            return "com"
        if event in RSET:
            return "t"
        if not eta:
            return "ro"
        check(packet is not None and packet[0] == event, "missing alpha packet")
        tag, (b1, b2, _) = packet
        return "r" + decode(z_index, b1, tag, "i") + decode(z_index, b2, tag, "j")

    if event in BETA:
        if not eta and packet is None:
            return "com"
        if event in SSET:
            return "u"
        check(packet is not None, "missing packet for u")
        tag, (_, b2, _) = packet
        check((not eta and tag in ALPHA) or (eta and tag == event),
              "unexpected packet for u")
        return "s" + decode(z_index, b2, tag, "j" if tag in ALPHA else "k")

    return event


def expand_policy(g):
    policy = {}
    while True:
        frontier, rank_cost = g.trace(policy)
        if not frontier:
            return [policy[k] for k in range(len(g.keys))], rank_cost
        g.expand(frontier)
        for i in sorted(frontier):
            if g.types[i] != "V2":
                continue
            key = g.r.key(g.V[i])
            k = g.kid[i]
            action = decide(key, g.r.Z)
            check(g.keys[key] == k and action in g.dom[k], f"invalid choice at {i}")
            check(policy.setdefault(k, action) == action, f"conflict at key {k}")


def verify(g, extension, rank_cost):
    # replay reconstructs the concrete transitions and local estimates from Z.
    upper = replay(g, extension, None)
    check(upper["policy"] == dict(enumerate(extension)), "local key mismatch")
    check(upper["rank_cost"] == rank_cost, "reachable set, rank or cost mismatch")
    check((upper["rank"], upper["cost"]) == rank_cost[0], "initial values disagree")
    terminals = sorted(i for i in rank_cost if g.types[i] == "T")
    check(terminals == upper["targets"], "terminal set mismatch")
    check(set(g.out) == set(rank_cost) - set(terminals), "incorrect expansion set")
    for i in terminals:
        check(g.V[i].Y and g.V[i].Y <= TARGET and rank_cost[i] == (0, 0),
              f"invalid terminal estimate or value at {i}")

    # Keep every environment edge and the selected edge at every decision.
    # Equality in both directions catches missing and spurious branches.
    selected = Counter(
        e for e in g.edges if e.src not in g.kid or e.a == extension[g.kid[e.src]]
    )
    check(selected == Counter(map(tuple, upper["edges"])), "policy edge mismatch")
    return upper


def summarize(g, upper):
    estimates = Counter(tuple(sorted(g.V[i].Y)) for i in upper["targets"])
    return {
        "cfg": g.r.cfg,
        "communication_fee": g.r.fee,
        "rank": upper["rank"],
        "cost": upper["cost"],
        "reachable_nodes": len(upper["rank_cost"]),
        "reachable_edges": len(upper["edges"]),
        "environment_edges": sum(len(g.out[i]) for i in g.out if g.types[i] == "V1"),
        "expanded_nodes": len(g.out),
        "partial_nodes": len(g.V),
        "partial_edges": len(g.edges),
        "local_keys": len(g.keys),
        "request_keys": upper["extension"].count("com"),
        "terminal_nodes": len(upper["targets"]),
        "terminal_estimates": [
            {"states": list(states), "count": count}
            for states, count in sorted(estimates.items())
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="NEW_OUTPUT_DIR")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error(f"refusing to write into a nonempty directory: {output}")

    rules = Rules("M1")
    check(rules.fee == 2, "unexpected communication fee for M1")
    graph = Graph(rules)
    extension, rank_cost = expand_policy(graph)
    upper = verify(graph, extension, rank_cost)
    partial = graph.export()
    partial["mask"] = None
    save(output / "partial.json", partial)
    save(output / "upper.json", upper)
    save(output / "result.json", summarize(graph, upper))


if __name__ == "__main__":
    main()
