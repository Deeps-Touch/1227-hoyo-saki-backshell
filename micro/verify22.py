"""Check the saved v2.2 model files against the reference meshes and audits."""
import argparse
import hashlib
import json
import math
from project20 import OUT

BODY = OUT / 'v3rev'
SHELL = [231.7978515625, 292.7664031982422, 225.10857391357422]
# Triangles, genus, volume in cm³, extents in mm, print STL hash, display STL hash.
REFERENCE = {
    'back': (597206, 73, 574.1498563391166, [231.7978515625, 292.7664031982422, 225.10857391357422], 'c35fb9667a803836dc3e42f9bdb1593a715cd2f68e1b663323afb03fa6db40b7', 'a7c238d65851946d9a27ee630bc482c478288b5a4dce32fd967daec16e33fa10'),
    'badge': (38566, 0, 23.871919006178405, [91.49000549316406, 23.537124633789062, 47.18780297040939], '88f938795147c9a33fea816d9553b6564c66905ab4cb5c658542cfbdee95353f', '027f3069641b6fe3249881b6b1aa9868c7298ade1f3cb633dda130b8782cc330'),
    'solid': (596300, 69, 574.3258451059231, [231.7978515625, 292.7664031982422, 225.10857391357422], 'e5947ea03c5136571906401c48e49dbe8de83aaf5b73cb47f84b7d1e334bdbdc', '7e86a9371539f7022929f21c34351156103955b466ad627d810e8f4958cb854c'),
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
    print('All requested v2.2 print and studio mesh hashes match.')
