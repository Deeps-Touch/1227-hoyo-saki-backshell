"""Hidden Windows off-screen OpenGL implementation. No external dependencies."""
import os,ctypes as c
from ctypes import c_int as I,c_uint as U,c_float as F,c_double as D,c_char_p as S,c_void_p as P,c_ssize_t as L,c_ubyte as B
from ctypes import byref, sizeof
gdi=c.WinDLL('gdi32',use_last_error=True);win=c.WinDLL('user32',use_last_error=True);ogl=c.WinDLL('opengl32',use_last_error=True)
def fn(dll,name,out,*args):
 f=getattr(dll,name); f.argtypes=args;f.restype=out;return f
def check(x):
 if not x:raise c.WinError(c.get_last_error())
 return x
def context():
 global window,hdc,rc
 W=c.c_wchar_p
 window=check(fn(win,'CreateWindowExW',P,U,W,W,U,I,I,I,I,P,P,P,P)(0,'STATIC','Film Offscreen',0x80000000,0,0,12,12,None,None,None,None))
 hdc=check(fn(win,'GetDC',P,P)(window))
 pfd=(B*40)(40,0,1,0,0x25,0,0,0,0,32)
 pfd[16]=8;pfd[23]=24;pfd[24]=8
 idx=check(fn(gdi,'ChoosePixelFormat',I,P,P)(hdc,pfd))
 check(fn(gdi,'SetPixelFormat',I,P,I,P)(hdc,idx,pfd))
 rc=check(fn(ogl,'wglCreateContext',P,P)(hdc))
 check(fn(ogl,'wglMakeCurrent',I,P,P)(hdc,rc))
def shutdown():
 fn(ogl,'wglMakeCurrent',I,P,P)(None,None)
 fn(ogl,'wglDeleteContext',I,P)(rc)
 fn(win,'ReleaseDC',I,P,P)(window,hdc)
 fn(win,'DestroyWindow',I,P)(window)
context()
get=fn(ogl,'wglGetProcAddress',P,S)
def gl(name,r=None,*args):
 full='gl'+name
 if hasattr(ogl,full):f=fn(ogl,full,r,*args)
 else:
  addr=get(full.encode())
  if not addr:raise ValueError(full+' unavailable')
  f=c.WINFUNCTYPE(r,*args)(addr)
 globals()[name]=f
gl('GetString',S,U);gl('GetError',U)
print('GL device',GetString(0x1f01),GetString(0x1f02),flush=True)
gl('GetIntegerv',None,U,P)
for name in ['Buffers','Framebuffers','Renderbuffers','Textures','VertexArrays']:
 gl('Gen'+name,None,I,P)
 gl('Delete'+name,None,I,P)
for name in ['Buffer','Framebuffer','Renderbuffer','Texture']:gl('Bind'+name,None,U,U)
gl('BindVertexArray',None,U)
gl('BufferData',None,U,L,P,U)
gl('EnableVertexAttribArray',None,U)
gl('VertexAttribPointer',None,U,I,U,B,I,P)
gl('RenderbufferStorageMultisample',None,U,I,U,I,I)
gl('FramebufferRenderbuffer',None,U,U,U,U)
gl('CheckFramebufferStatus',U,U)
gl('TexParameteri',None,U,U,I)
gl('ActiveTexture',None,U)
gl('TexImage2D',None,U,I,I,I,I,I,U,U,P)
gl('FramebufferTexture2D',None,U,U,U,U,I)
gl('BlitFramebuffer',None,I,I,I,I,I,I,I,I,U,U)
gl('ReadPixels',None,I,I,I,I,U,U,P)
gl('Enable',None,U);gl('Disable',None,U);gl('Finish')
gl('Clear',None,U);gl('ClearColor',None,F,F,F,F);gl('ClearDepth',None,D)
gl('Viewport',None,I,I,I,I)
gl('DrawArrays',None,U,I,I)
gl('DrawElements',None,U,I,U,P)
gl('CreateShader',U,U);gl('ShaderSource',None,U,I,P,P);gl('CompileShader',None,U)
gl('GetShaderiv',None,U,U,P);gl('GetShaderInfoLog',None,U,I,P,P)
gl('CreateProgram',U);gl('AttachShader',None,U,U);gl('DeleteShader',None,U)
gl('GetProgramiv',None,U,U,P);gl('GetProgramInfoLog',None,U,I,P,P)
gl('LinkProgram',None,U);gl('UseProgram',None,U)
gl('GetUniformLocation',I,U,S)
gl('Uniform1i',None,I,I);gl('Uniform1f',None,I,F);gl('Uniform2f',None,I,F,F)
gl('Uniform3fv',None,I,I,P);gl('Uniform4fv',None,I,I,P)
gl('UniformMatrix3fv',None,I,I,B,P)
gl('PixelStorei',None,U,I)
def checkgl():
 err=GetError()
 if err:raise ValueError(f'GL error {err:x}')
def gen(f):
 k=U();f(1,byref(k));return k.value
def compile(vs,fs):
 prog=CreateProgram()
 for kind,text in [(0x8B31,vs),(0x8B30,fs)]:
  src=S(('#version 430 core\n'+text).encode())
  s=CreateShader(kind);ShaderSource(s,1,byref(src),None);CompileShader(s)
  ok=I();GetShaderiv(s,0x8B81,byref(ok))
  if not ok.value:
   log=c.create_string_buffer(16384);GetShaderInfoLog(s,len(log),None,log);raise ValueError(log.value)
  AttachShader(prog,s);DeleteShader(s)
 LinkProgram(prog);ok=I();GetProgramiv(prog,0x8B82,byref(ok))
 if not ok.value:
  log=c.create_string_buffer(16384);GetProgramInfoLog(prog,len(log),None,log);raise ValueError(log.value)
 checkgl()
 return prog
if __name__=='__main__':
 print('GLSL',GetString(0x8B8C));count=I();GetIntegerv(0x8d57,byref(count));print('samples',count.value);shutdown()
