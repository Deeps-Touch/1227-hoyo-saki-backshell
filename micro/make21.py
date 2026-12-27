"""Rebuild the v2.1 shell, badge coupon and optional undrilled latch seats."""
from project20 import HERE, OUT
import argparse
import incise as im
from topfix import blank

BODY = OUT / 'v3next'


def build(out=BODY, solid=False):
    if not __debug__:
        raise RuntimeError('Run without -O to keep the geometric assertions enabled.')
    if out.exists():
        raise FileExistsError(f'Move the previous v2.1 output from {out} before rebuilding.')
    config = im.read('final2.json')
    config.pop('relief_mm')
    config['panel_reduction_mm'] = 0.0
    style = config['incised'] = im.read(HERE / 'style.json')
    # Keep the original script and its default generator intact for v2.0.
    original = im.blank
    try:
        im.blank = blank
        engraved = im.build(style, out, HERE / 'glyph21', config)
    finally:
        im.blank = original
    im.write(out / 'settings.json', config)
    im.write(out / 'datum.json', dict(
        origin_mm=im.ctr.tolist(), world_to_print_rotation_rows=im.M.tolist(),
        A=im.local_pose('A').tolist(), B=im.local_pose('B').tolist()))
    shell = engraved - im.fasteners(**config['fasteners'])
    block = im.extrude2(im.sp.box(-44.8, -21.5, 44.8, 21.5).buffer(.85, quad_segs=6), -22., 22.)
    coupon = shell ^ block.transform(im.np.c_[im.R, im.T])
    im.cutsolve(out, 'badge', coupon, config, 0)
    im.cutsolve(out, 'back', shell, config, 73)
    if solid:
        # Same engraved blank and 69 vents, before all four latch cuts.
        im.cutsolve(out / 'solid', 'solid', engraved, config, 69, do3mf=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solid', action='store_true', help='Also export the undrilled base for custom latch holes.')
    build(solid=parser.parse_args().solid)
