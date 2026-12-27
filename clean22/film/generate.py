from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parents[1]
def src(n):
 return (R/'micro'/'film22'/n).read_text('utf8')
def put(n,t):
 (D/n).write_text(t,encoding='utf8')
put('prep.py',src('prep.py').replace("obj=Studio(model,True,samples=samples,cache=D/'cache')","obj=Studio(model,True,samples=samples,cache=D/'cache')"))
for f in ['gpu.py','encoder.py','cams.py']:put(f,src(f))
for f in ['film.py','check.py','transcode.py']:
 text=src(f).replace('Hoyo_v2.2_Assembly_1440p60.mp4','film.mp4')
 if f=='transcode.py':
  text=text.replace("FOLDER=ROOT/'v3rev'","FOLDER=D").replace("FOLDER/'photo_frame/back.stl'","ROOT/'v3rev/photo_frame/back.stl'")
 if f=='film.py':
  text=text.replace('assembly=True,directions=1024','assembly=True,directions=1024,resin_ambient=2048,resin_edge_aware=12')
 put(f,text)
text=src('render.py')
text=text.replace('ambient,co=denoise(st,co)',"from relight import replace_shell\n  ambient,co=replace_shell(st,co)")
put('render.py',text)
text=(R/'micro/catalogue22.py').read_text('utf8').split("if __name__")[0].replace("out=base/'plates'","out=Path(__file__).resolve().parent/'plates'")
put('catalog.py',text)
