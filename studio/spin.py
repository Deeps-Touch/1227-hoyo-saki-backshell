"""Silent, seam-safe orbit. Reuses the same mesh and precalculated directional visibility.
OpenH264 via local ffmpeg, optional opencv MPEG-4 fallback if ffmpeg is unavailable."""
from studio import *
import subprocess,shutil
def orbit(theta,w,h):
    h0=np.array([-.847,.531,.012],F);f0=unit([-.025,-.028,.999])
    h0=unit(h0-f0*(h0@f0));up=unit(np.cross(f0,h0))
    phi=np.radians(-6.+9.*np.sin(theta-.3))
    eye=(f0*np.cos(theta)-h0*np.sin(theta))*np.cos(phi)+up*np.sin(phi)
    return camera([-3.5,2.5,176.],eye,up,wide=386.*w/h,dist=1220.,ground=False)
def write_video(stage,path,w,h,n,fps,ratio,ffmpeg=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    bin=ffmpeg or shutil.which('ffmpeg') or ''
    proc=None
    if bin:
        enc=subprocess.run([bin,'-hide_banner','-encoders'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
        if b'libx264' in enc:args=['-c:v','libx264','-crf','16','-preset','fast']
        elif b'libopenh264' in enc:args=['-c:v','libopenh264','-b:v',str(max(2500000,int(w*h*fps*.35)))]
        else:args=['-c:v','mpeg4','-q:v','2']
        cmd=[bin,'-hide_banner','-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-an','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',*args,'-movflags','+faststart',str(path)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        log('encoder',args)
    else:
        sink=cv.VideoWriter(str(path),cv.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
        if not sink.isOpened():raise RuntimeError('No local MPEG-4 encoder found')
    # Static soft grounding; intentionally stable to avoid dancing shadows in a compressed turntable.
    yy,xx=np.mgrid[:h,:w].astype(F)
    shadow=.219*np.exp(-((xx/w-.496)/(.19*h/w))**2-((yy/h-.911)/.035)**2)
    shadow+=.116*np.exp(-((xx/w-.489)/(.348*h/w))**2-((yy/h-.907)/.069)**2)
    bg=backdrop(w,h)*(1.-shadow[:,:,None])
    start=time.perf_counter()
    pieces=[]
    try:
        for i in range(n):
            theta=2*np.pi*i/n
            cam=orbit(theta,w,h)
            # Antialias in a deliberately oversized frame, then resample before encoding.
            rw,rh=round(w*ratio),round(h*ratio)
            layer=stage.frame(cam,rw,rh,'animation',1,False,False)
            # 1-sample primary coverage is binary.
            if rw!=w or rh!=h:layer=cv.resize(layer,(w,h),interpolation=cv.INTER_AREA)
            rgb=np.clip(layer[:,:,:3]+bg*(255.-layer[:,:,3:]),0.,255.).astype('uint8')
            if i in [int(n*x/6) for x in range(6)]:
                pieces.append(cv.resize(rgb,(384,round(h*384/w)),interpolation=cv.INTER_AREA))
            if i%30==0:log('frames',i,n,round(time.perf_counter()-start,1),'s')
            if proc:proc.stdin.write(rgb.tobytes())
            else:sink.write(cv.cvtColor(rgb,cv.COLOR_RGB2BGR))
    finally:
        if proc:
            proc.stdin.close();rc=proc.wait()
            if rc:raise RuntimeError('MP4 encoding failed '+str(rc))
        else:sink.release()
    if len(pieces)==6:save(path.with_suffix('.views.jpg'),np.vstack((np.hstack(pieces[:3]),np.hstack(pieces[3:]))))
    cap=cv.VideoCapture(str(path))
    count=0
    while True:
        ok,f=cap.read()
        if not ok:break
        assert f.shape[:2]==(h,w)
        count+=1
    fps_check=cap.get(cv.CAP_PROP_FPS);cap.release()
    if count!=n or abs(fps_check-fps)>.03:raise ValueError(f'Unexpected video frames or rate: {count}, {fps_check}')
    log('validated',count,'frames',fps_check,'fps',round(time.perf_counter()-start,2),'s')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--model',type=Path,default=ROOT/'draft'/'features.stl')
    a.add_argument('--out',type=Path,default=ROOT/'studio'/'shot2'/'turn.mp4')
    a.add_argument('--width',type=int,default=1280)
    a.add_argument('--fps',type=int,default=24)
    a.add_argument('--seconds',type=float,default=9.)
    a.add_argument('--samples',type=int,default=384)
    a.add_argument('--oversample',type=float,default=1.40)
    a.add_argument('--bare',action='store_true')
    a.add_argument('--ffmpeg')
    opts=a.parse_args()
    st=Studio(opts.model,not opts.bare,opts.samples)
    width=round(opts.width/2)*2;height=round(width*9/32)*2
    write_video(st,opts.out,width,height,round(opts.fps*opts.seconds),opts.fps,opts.oversample,opts.ffmpeg)
