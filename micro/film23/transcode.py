"""Produce 720p/30, 1080p/60 and validate timing, dimensions, colours, faststart."""
from pathlib import Path
from encoder import program
import concurrent.futures as cf
import os,subprocess,json,hashlib,time,shutil
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
FOLDER=ROOT/'v23'
MASTER=D/'Hoyo_v2.3_Bare_1440p60.mp4'
defs={'small':(1280,720,30,1090,2900,3600,6,9),
      'preview':(1920,1080,60,3780,8400,11340,22,35),
      'film':(2560,1440,60,54000,120000,144000,300,480)}
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(path,key):
 w,h,rate,k,peak,buf,lo,hi=defs[key]
 data=json.loads(subprocess.check_output([program('ffprobe'),'-v','error','-show_entries','stream=index,codec_name,codec_type,profile,width,height,avg_frame_rate,r_frame_rate,duration,nb_frames,pix_fmt,color_range,color_space,color_transfer,color_primaries,bit_rate:packet=pts_time','-of','json',str(path)]))
 assert len(data['streams'])==1
 stream=data['streams'][0]
 assert stream['codec_name']=='h264' and stream['width']==w and stream['height']==h and stream['avg_frame_rate']==str(rate)+'/1'
 assert stream['color_space']=='bt709' and stream['pix_fmt']=='yuv420p'
 pts=sorted(float(p['pts_time']) for p in data['packets'])
 assert len(pts)==rate*58 and float(stream['duration'])==58.
 error=max(abs(t-i/rate) for i,t in enumerate(pts))
 assert error<1e-6
 size=path.stat().st_size
 assert lo*1e6<=size<=hi*1e6,(key,size)
 with path.open('rb') as f:hdr=f.read(1024*1024)
 assert b'moov' in hdr and hdr.index(b'moov')<hdr.index(b'mdat')
 return dict(stream=stream,error=error,bytes=size,sha256=digest(path))
def export(key):
 start=time.perf_counter()
 w,h,rate,k,peak,buf,lo,hi=defs[key]
 path=MASTER if key=='film' else D/(key+'.mp4')
 if key!='film' and not path.exists():
  cmd=[program('ffmpeg'),'-v','error','-nostdin','-n','-i',str(MASTER),'-an','-vf',f'fps={rate},scale={w}:{h}:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_color_matrix=bt709','-pix_fmt','yuv420p','-c:v','h264_nvenc','-preset','p7','-tune','hq','-profile:v','high','-rc','vbr','-multipass','fullres','-b:v',str(k)+'k','-maxrate',str(peak)+'k','-bufsize',str(buf)+'k','-rc-lookahead','30','-spatial-aq','1','-temporal-aq','1','-aq-strength','6','-g',str(rate*2),'-bf','3','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1','-movflags','+faststart',str(path)]
  subprocess.run(cmd,check=True)
 record=verify(path,key)
 dest=FOLDER/(key+'.mp4')
 if not dest.exists():
  with path.open('rb') as f,dest.open('xb') as out:shutil.copyfileobj(f,out,1024*1024)
 assert digest(dest)==record['sha256']
 print(key,record,'elapsed',round(time.perf_counter()-start,2),flush=True)
 return key,record
if __name__=='__main__':
 assert json.loads((D/'production.json').read_text())['source_sha256']==digest(FOLDER/'photo_frame/back.stl')
 with cf.ThreadPoolExecutor(3) as x:
  results=dict(x.map(export,['small','film','preview']))
 (D/'published.json').write_text(json.dumps(results,indent=2))
