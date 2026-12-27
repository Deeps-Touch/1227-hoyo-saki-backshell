from pathlib import Path
src=Path('edges_bounded.py').read_text(encoding='utf-8-sig')
s=src[src.index('def fitone('):src.index('def run(')]
s=s.replace('template,show=False','template,data,show=False').replace("data=np.load(home/'cache'/('%03d.npz'%i));keys=data['keys']","keys=data['keys']")
s=s.replace('1/1.7,1/1.7,1/1.9,1/.125,1/.125,1/.15,1/.026,1/.026,1/.24','1/.60,1/.60,1/1.15,1/.065,1/.065,1/.07,1/.025,1/.025,1/.21')
s=s.replace('win=9 if it<4','win=11 if it<4').replace('sig=5 if it<4','sig=6 if it<4')
s=s.replace('for it in range(17):','for it in range(14):')
s=s.replace("x+=dx; x[6:8]", "x+=dx; x[:3]=np.clip(x[:3],[-1.5,-1.5,-3],[1.5,1.5,3]); x[3:6]=np.clip(x[3:6],-.18,.18); x[6:8]")
s=s.replace('-.045,.065','-.041,.048')
s=s.replace('-1.05 if it>8 else -.15,.90','-.75 if it>8 else -.15,.55')
Path('edgefitB.py').write_text('from patches import *\nfrom scipy.spatial.transform import Rotation\n'+s)
