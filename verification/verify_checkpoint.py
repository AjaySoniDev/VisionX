"""Verify the immutable checkpoint file manifest; optional extra-file reporting."""
from pathlib import Path
import argparse, hashlib, sys
ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--report-extra',action='store_true');args=ap.parse_args()
    manifest=ROOT/'SHA256SUMS.txt';expected={}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        h,name=line.split('  ',1);p=Path(name)
        if p.is_absolute() or '..' in p.parts or name in expected:raise ValueError(f'Invalid manifest path: {name}')
        expected[name]=h
    errors=[]
    for name,h in expected.items():
        p=ROOT/name
        if not p.is_file():errors.append(f'MISSING {name}');continue
        digest=hashlib.sha256()
        with p.open('rb') as f:
            for b in iter(lambda:f.read(1048576),b''):digest.update(b)
        if digest.hexdigest()!=h:errors.append(f'MISMATCH {name}')
    for err in errors:print(err)
    if args.report_extra:
        extra=[p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and p.relative_to(ROOT).as_posix() not in expected and p!=manifest]
        print(f'Unlisted files: {len(extra)}');print('\n'.join(sorted(extra)))
    print(f'{"FAIL" if errors else "PASS"}: {len(expected)-len(errors)}/{len(expected)} listed files verified against SHA-256.')
    return bool(errors)
if __name__=='__main__':sys.exit(main())
