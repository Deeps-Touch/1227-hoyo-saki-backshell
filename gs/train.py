"""Local-only Spirula training. All model output stays under gs/runs/."""
import os,sys,subprocess as sp,json,time,argparse
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
a=argparse.ArgumentParser()
a.add_argument('--data',default='pilot'); a.add_argument('--run',default='pilot')
a.add_argument('--steps',default=2500,type=int);a.add_argument('--cap',default=115000,type=int);a.add_argument('--degree',default=2,type=int)
a.add_argument('--threads',default=6,type=int); a.add_argument('--device',default='0')
a.add_argument('--every',default=-1,type=int);a.add_argument('--schedule');a.add_argument('--quality',default='high')
a.add_argument('--spirula',default=str(Path(os.environ.get('TAVERN_ROOT',str(root.parent.parent/'Tavern1227')))/'tools'/'spirula'/'spirula.exe'))
a.add_argument('--resume');a.add_argument('--cache',default='cpu');a.add_argument('--alpha-over',type=float,default=.5);a.add_argument('--alpha-under',type=float,default=.06)
a.add_argument('--color',default='1',choices=['0','1']);a.add_argument('--calib',default='off',choices=['off','basic','accurate'])
args=a.parse_args()
assert (root/args.data/'seeds.ply').is_file()
assert not (root/'runs'/args.run).exists() or args.resume,'Choose an unused run name.'
os.environ.update(SS_LANG='en',SS_CPU_THREADS=str(args.threads))
config=dict(data=args.data,data_format='colmap',output_dir_prefix='runs',output_dir_name=args.run,device=args.device,
    disable_viewer=1,num_iterations=args.steps,quality=args.quality,cap_max=args.cap,train_resolution_divisor=1,
    sh_degree=args.degree,steps_per_save=args.every,save_full_checkpoint=1,cache_images=args.cache,mask_mode='segment',load_masks=1,
    apply_loss_for_mask=1,preserve_background=0,eval_mode='filename',save_eval_images=1,eval_lpips=0,
    background_mode='black',scene_center='none',seed_pointcloud='seeds.ply',alpha_loss_weight=args.alpha_over,
    alpha_loss_weight_under=args.alpha_under,refine_start_iter=min(500,max(100,args.steps//10)),
    refine_stop_iter=int(args.steps*.78),refine_stop_num_iter=int(args.steps*.22),refine_every=100,
    use_bilateral_grid=args.color,use_ppisp=args.color,bilagrid_type='ppisp',calib_correction=args.calib,use_calib_warp=int(args.calib!='off'))
if args.schedule:config.update(progressive_resolution_schedule=args.schedule)
else:config.update(progressive_resolution=0)
if args.resume:config.update(resume=args.resume)
cmd=[args.spirula,'train','centered-object']
for k,v in config.items(): cmd.extend(['--'+k.replace('_','-'),str(v)])
p=Path('logs');p.mkdir(exist_ok=True)
name=args.run+('-resume-'+str(int(time.time())) if args.resume else '')
(p/(name+'.args.json')).write_text(json.dumps(config,indent=2))
log=p/(name+'.log')
with log.open('wb') as f:
    ret=sp.run(cmd,stdout=f,stderr=sp.STDOUT)
print(log.read_text(errors='replace')[-1400:])
sys.exit(ret.returncode)
