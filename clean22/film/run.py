from pathlib import Path
import sys,subprocess,os,concurrent.futures as cf
from encoder import program
from transcode import digest,FOLDER,D
def run(name):
 subprocess.run([sys.executable,'-B',str(D/name)],cwd=D,check=True)
def inspect(key):
 fn=FOLDER/(key+'.mp4')
 subprocess.run([program('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-i',str(fn),'-an','-f','null','-'],check=True)
 print('verified full decode',key,flush=True)
def main():
 if not (D/'film.mp4').exists():run('film.py')
 with cf.ThreadPoolExecutor(3) as pool:
  full=pool.submit(run,'check.py')
  run('transcode.py')
  checks=[pool.submit(inspect,k)for k in ('small','preview')]
  full.result()
  for result in checks:result.result()
if __name__=='__main__':main()
