"""BT.709 limited-range YUV420p. Stream frames to FFmpeg without image files."""
import subprocess,os,shutil
def program(name):
    exe=shutil.which(os.environ.get(name.upper(),name))
    if not exe:raise FileNotFoundError(f'{name} not found in PATH. Set {name.upper()} to its executable path.')
    return exe

def encoder(path,w,h,rate=60,software=False):
    FF=program('ffmpeg')
    pipe=[FF,'-nostdin','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{w}x{h}','-r',str(rate),'-i','pipe:0','-an']
    # The reference render uses NVENC P7. libx264 is a slower encoder fallback.
    codec=['-c:v','h264_nvenc','-preset','p7','-tune','hq','-profile:v','high','-rc','vbr','-b:v','72M','-maxrate','120M','-bufsize','144M','-cq','11','-multipass','fullres','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1','-g','120','-bf','3','-rc-lookahead','24','-spatial-aq','1','-aq-strength','7','-temporal-aq','1']
    if software:
        codec=['-c:v','libx264','-preset','medium','-profile:v','high','-crf','13','-g','120','-bf','3']
    args=pipe+codec+['-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(path)]
    return subprocess.Popen(args,stdin=subprocess.PIPE,bufsize=8*1024*1024)
