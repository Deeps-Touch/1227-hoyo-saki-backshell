"""Launch the complete v2.3 render and presentation downloads."""
from pathlib import Path
import sys,subprocess,os,concurrent.futures as cf
from encoder import program
from transcode import digest,FOLDER,D
def run(name):
 subprocess.run([sys.executable,'-B',str(D/name)],cwd=D,check=True)
def check_small(key):
 fn=FOLDER/(key+'.mp4')
 subprocess.run([program('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-i',str(fn),'-an','-f','null','-'],check=True)
 print('verified full decode',key,flush=True)
def main():
 assert (FOLDER/'photo_frame/back.stl').is_file()
 assert not any((FOLDER/(x+'.mp4')).exists() for x in ['film','small','preview'])
 print('source',digest(FOLDER/'photo_frame/back.stl'),flush=True)
 run('ao.py')
 run('film.py')
 with cf.ThreadPoolExecutor(2) as pool:
  full=pool.submit(run,'check.py')
  run('transcode.py')
  reduced=[pool.submit(check_small,k) for k in ('small','preview')]
  full.result()
  for result in reduced:result.result()
if __name__=='__main__':main()
