"""Recompute with frozen A-space camera matrices. Writes Breplay outputs in this directory only."""
from solveB import exact,home
import json
if __name__=='__main__':
 cameras=json.loads((home/'Bfinal_aligned.json').read_text())
 assert len(cameras)==456
 exact(cameras,'Breplay',partial=True)
