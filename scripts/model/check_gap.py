"""Cross-check reconstructed door flux against signed processor face addressing."""
import argparse
import re

from pathlib import Path

import numpy as np

from monitor import flows, values


def verify(case, step):
    with np.load(case/'monitor.npz') as meta:
        gap = meta['gap_faces']
        expected = flows((case/step/'phi').read_text(),meta)['gap_m3h']
    seen = {}
    for part in case.glob('processor[0-9]*'):
        mesh = part/'constant/polyMesh'
        addressing = (mesh/'faceProcAddressing').read_text().split('\n(\n',1)[1].split('\n)',1)[0]
        ids = np.fromstring(addressing,sep=' ',dtype=np.int64)
        # Positive entries point out of the global owner. Ignore neighbour duplicates.
        local = np.flatnonzero(np.isin(ids,gap+1))
        if not len(local):
            continue
        text = (part/step/'phi').read_text()
        body,patches = text.split('internalField',1)[1].split('boundaryField',1)
        boundary = (mesh/'boundary').read_text()
        n = int(re.search(r'startFace\s+(\d+)',boundary)[1])
        data = values(body,n).ravel()
        for face in local:
            if face<n:
                val = data[face]
            else:
                for key,size,start in re.findall(
                        r'(procBoundary\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);',boundary):
                    if int(start)<=face<int(start)+int(size):
                        patch = re.search(r'\b'+key+r'\s*\{([^}]+)\}',patches)[1]
                        val = values(patch.split('value',1)[1],int(size))[face-int(start),0]
                        break
                else:
                    raise ValueError('Missing interface flux')
            global_face = ids[face]-1
            if global_face in seen:
                raise ValueError('Duplicate owner')
            seen[global_face] = val
    if set(gap)!=set(seen):
        raise ValueError('Missing door faces')
    actual = sum(seen.values())*3600
    print(f'{step}: {len(seen)} faces, local={actual:.8f}, reconstructed={expected:.8f} m3/h')
    np.testing.assert_allclose(actual,expected,rtol=1e-6,atol=1e-7)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('case',type=Path)
    parser.add_argument('step')
    args = parser.parse_args()
    verify(args.case,args.step)
