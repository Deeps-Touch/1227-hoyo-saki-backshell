"""Check the saved v2.1 model files against the reference meshes and audits."""
import argparse
import hashlib
import json
import math
from project20 import OUT

BODY = OUT / 'v3next'
SHELL = [231.7978515625, 292.7664031982422, 225.10857391357422]
# Triangles, genus, volume in cm³, extents in mm, print STL hash, display STL hash.
REFERENCE = {
    'back': (595040, 73, 574.1598455738551, SHELL,
             '0e3cc3b32096a1f063329c9bae13ad4acb66d4887548108d727295f741275a1d',
             '61c32f8a7207f181a1edc809f469f28f8156755ce222b0729ac839f2e36690d8'),
    'badge': (36574, 0, 23.881916798103745, [91.49000549316406, 23.537124633789062, 47.18780297040939],
              '0a2de1375d568919295a323bb8815f4d47c2ddceb16d513528f8040e1bbabc68',
              '34e6a78089ce2ca97a06b01cccd4e0cc2c2ad9af651b8a350407bf30ab69874b'),
    'solid': (594134, 69, 574.3358343406616, SHELL,
              '296128bff8a82473d20cb3cc04bc663aabd651000145fe49ef059f6e9973d1e4',
              '659188b6cb0a7c15a59392e1bc1bee1f206403c41ad361e8d73476bde6ca9e2a'),
}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def check(name):
    faces, genus, volume, extents, stl_hash, view_hash = REFERENCE[name]
    folder = BODY / 'solid' if name == 'solid' else BODY
    audit = json.loads((folder / (name + '_audit.json')).read_text(encoding='utf8'))
    report = audit['check']
    saved = sha(folder / (name + '.stl'))
    if not saved == audit['stl_sha256'] == report['sha256'] == stl_hash:
        raise ValueError('STL does not match its audit and the reference geometry: ' + name)
    if sha(folder / 'photo_frame' / (name + '.stl')) != view_hash:
        raise ValueError('Mismatched reference coordinate copy: ' + name)
    if name != 'solid':
        if (sha(folder / (name + '.3mf')) != audit['mf3_sha256']
                or audit['mf3_loaded_unit'] not in ('mm', 'millimeter', 'millimeters')
                or abs(audit['mf3_volume_diff_mm3']) > .001):
            raise ValueError('Check 3MF integrity, units and volume: ' + name)
    if not (report['single_closed_oriented_shell_check'] and report['edge_connected_components'] == 1
            and report['cgal_pairs'] == audit['exact']['cgal_pairs'] == 0
            and report['euler_characteristic'] == 2 - 2 * genus and audit['exact']['handles'] == genus
            and report['faces'] == audit['exact']['faces'] == faces
            and math.isclose(audit['volume_cm3'], volume, abs_tol=1e-6)
            and max(abs(a - b) for a, b in zip(audit['extents'], extents, strict=True)) < 1e-5):
        raise ValueError('Unexpected dimensions, topology or volume: ' + name)
    print(name, faces, 'triangles, genus', genus, 'CGAL pairs 0, SHA256', saved)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solid', action='store_true', help='Include the undrilled base in the checks.')
    args = parser.parse_args()
    check('back')
    check('badge')
    if args.solid:
        check('solid')
    print('All requested v2.1 print and studio mesh hashes match.')
