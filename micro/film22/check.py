from prep import *
import subprocess
fn=D/'Hoyo_v2.2_Assembly_1440p60.mp4'
if not fn.exists():raise FileNotFoundError(fn)
from encoder import program
meta=json.loads(subprocess.check_output([program('ffprobe'),'-v','error','-show_entries','stream=index,codec_name,codec_type,profile,width,height,avg_frame_rate,r_frame_rate,duration,nb_frames,pix_fmt,color_range,color_space,color_transfer,color_primaries,bit_rate:packet=stream_index,pts_time,duration_time','-of','json',str(fn)]))
stream=meta['streams'][0]
print('stream',stream,flush=True)
assert len(meta['streams'])==1
assert stream['codec_name']=='h264' and stream['width']==2560 and stream['height']==1440 and stream['avg_frame_rate']=='60/1' and stream['nb_frames']=='3480'
ticks=sorted(float(p['pts_time']) for p in meta['packets'])
err=float(np.abs(np.array(ticks)-np.arange(3480)/60).max())
assert err<.000001
print('timestamps passed',len(ticks),err,flush=True)
proc=subprocess.Popen([program('ffmpeg'),'-hide_banner','-nostdin','-v','error','-xerror','-i',str(fn),'-an','-vf','scale=400:224:flags=fast_bilinear:in_color_matrix=bt709,format=bgr24','-fps_mode','passthrough','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
q=400*224*3
thumbs=[];luma=[];motion=[];prev=None
choose=[0,120,306,545,780,1000,1195,1428,1580,1710,1900,2030,2215,2380,2550,2680,2815,2920,3070,3180,3250,3310,3370,3479]
for i in range(3480):
 raw=proc.stdout.read(q)
 if len(raw)!=q:raise RuntimeError((i,len(raw)))
 p=np.frombuffer(raw,np.uint8).reshape(224,400,3)
 if i in choose:thumbs.append(p.copy())
 y=cv.cvtColor(p,cv.COLOR_BGR2GRAY)
 luma.append([y.mean(),y.std()])
 if prev is not None:motion.append(float(cv.absdiff(prev,y).mean()))
 prev=y
assert not proc.stdout.read()
assert proc.wait()==0
sheet=np.vstack([np.hstack(thumbs[i:i+4]) for i in range(0,len(thumbs),4)])
cv.imwrite(str(D/'film-contact.jpg'),sheet,[cv.IMWRITE_JPEG_QUALITY,95])
luma=np.array(luma);motion=np.array(motion)
print('frame stats',luma.min(0),luma.max(0),np.percentile(motion,[0,1,50,90,99,100]),'max at',motion.argmax()/60,flush=True)
assert min(luma[:,1])>1.
# Constant intentional end hold, plus nonmoving first frame at the eased start.
chunks=np.split(np.arange(len(motion)),np.where(np.diff(motion<.001))[0]+1)
still=[(int(c[0]),len(c)) for c in chunks if motion[c[0]]<.001 and len(c)>=3]
result=dict(stream=stream,frames_read=3480,sha256=hashlib.sha256(fn.read_bytes()).hexdigest(),
   max_timestamp_rounding_s=err,min_frame_contrast=float(luma[:,1].min()),
   max_adjacent_luminance_change=float(abs(np.diff(luma[:,0])).max()),max_motion=float(motion.max()),
   max_motion_s=round(motion.argmax()/60,4),stable_segments=still)
(D/'video-qa.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print('verified',result)
