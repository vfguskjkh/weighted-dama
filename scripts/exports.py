"""Regenerate the six paper policy graph exports from restored evidence."""
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from policies import CASES, CERT, export

if __name__ == '__main__':
    source, root = map(Path, sys.argv[1:])
    for cfg in CASES:
        files, hist = export(source/CERT/(cfg+'_1'))
        out = root/cfg
        out.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            (out/name).write_bytes(data)
        print(cfg, 'terminal records by cost', hist)
