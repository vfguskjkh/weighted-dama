"""Fetch a named asset only from a supplied HTTPS URL, or restore a local archive."""
from pathlib import Path
import argparse
import hashlib
import urllib.request
import urllib.parse
import zipfile
from shutil import copyfileobj

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / '08_Reports'


def manifest(path):
    lines = path.read_text(encoding='utf8').splitlines()
    result = {}
    for line in lines:
        h, name = line.split('  ', 1)
        if name in result or len(h)!=64 or any(c in name for c in ('\\',':')) or any(x in ('','..','.') for x in name.split('/')):
            raise ValueError('Invalid manifest entry')
        result[name] = h
    return result


def verify_list(path, base):
    for name, digest in manifest(path).items():
        if hashlib.sha256((base/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Checksum mismatch for ' + name)


def restore(bundle, target, kind):
    expected = manifest(REPORTS/'ASSET_SHA256SUMS')['weighted-dama-v1.0.0-'+kind+'.zip']
    if hashlib.sha256(bundle.read_bytes()).hexdigest() != expected:
        raise ValueError('Unexpected asset hash')
    match = 'FROZEN' if kind == 'frozen-210' else 'CONTROL'
    index = manifest(REPORTS/(match+'_SHA256SUMS'))
    with zipfile.ZipFile(bundle) as z:
        if sorted(z.namelist()) != sorted(index):
            raise ValueError('Unexpected archive contents')
        for name, digest in index.items():
            data = z.read(name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(name)
            dest = target/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            with dest.open('xb') as f:
                f.write(data)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('source', help='Local ZIP or confirmed HTTPS release asset address')
    cli.add_argument('output', type=Path)
    cli.add_argument('--kind',choices=['frozen-210','highs-controls'],default='frozen-210')
    args = cli.parse_args()
    args.output.mkdir(exist_ok=False, parents=True)
    if args.source.startswith('https://'):
        file = args.output/'download.zip'
        with urllib.request.urlopen(args.source,timeout=120) as response:
            if urllib.parse.urlparse(response.geturl()).scheme!='https':
                raise ValueError('HTTPS required')
            with file.open('xb') as f:
                copyfileobj(response,f)
    else:
        file = Path(args.source)
    restore(file,args.output,args.kind)
    print('Restored verified records under',args.output)
