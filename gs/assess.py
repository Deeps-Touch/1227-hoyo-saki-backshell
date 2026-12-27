"""Build a held-out photo board and restore 3DGS splats to the camera mm frame."""
from pack import *
from PIL import Image,ImageDraw,ImageFont
def restore(p,info,target):
    tr=json.loads((p/'scene_transform.json').read_text())['train_from_world']['matrix_4x4']
    A=np.array(info['colmap_to_world_mm'])@np.linalg.inv(tr)
    s=A[0,0]
    if s<=0 or not np.allclose(A[:3,:3],np.eye(3)*s):
        raise ValueError('Export requires positive uniform scale and translation only. Rotating SH coefficients is not implemented.')
    src=p/(p.name+'.ply')
    if not src.exists():
        paths=[q for q in p.glob('*.ply') if not q.name.endswith('_mm.ply')]
        assert len(paths)==1,paths
        src=paths[0]
    with src.open('rb') as f:
        hdr=[]
        while True:
            line=f.readline()
            assert line and len(hdr)<500
            hdr.append(line)
            if line.strip()==b'end_header':break
        assert hdr[1].strip()==b'format binary_little_endian 1.0'
        props=[]; N=0
        for line in hdr:
            if line.startswith(b'element vertex '): N=int(line.split()[2])
            if line.startswith(b'property '):
                assert line.startswith(b'property float '),line
                props.append((line.split()[2].decode(),'<f4'))
        data=np.fromfile(f,dtype=props,count=N)
        assert len(data)==N and f.read()==b'' and N
    x0=np.column_stack([data[c] for c in 'xyz']).astype(float)
    for i,c in enumerate('xyz'):
        data[c]=x0[:,i]*s+A[i,3]
        data['scale_'+str(i)]+=np.log(s)
    Y=np.column_stack([data[c] for c in 'xyz']).astype(float)
    err=np.linalg.norm(Y-(x0*s+A[:3,3]),axis=1)
    assert np.max(err)<.001
    assert np.isfinite(data.view('<f4')).all()
    if target:
        dest=p/target
        assert dest.name.endswith('_mm.ply') and dest!=src
        with dest.open('wb') as f:
            f.writelines(hdr);data.tofile(f)
        assert dest.stat().st_size==src.stat().st_size
    result=dict(input=src.name,output=target,unit='mm',gaussians=N,
                train_from_mm=np.linalg.inv(A).tolist(),mm_from_train=A.tolist(),
                float32_transform_max_mm=float(err.max()),center_q01_q50_q99_mm=np.percentile(Y,[1,50,99],axis=0).tolist(),
                note='Transform round-trip tests numeric precision only. PLY contains Gaussian splats, not a surface mesh.')
    dump(p/'coordinates.json',result)
    return result
def score(p,info,folder):
    m=json.loads((p/'metrics.json').read_text())
    ev=sorted([v for v in info['views'] if v['split']=='eval'],key=lambda v:v['file'])
    assert len(ev)==m['num_eval_images'] and ev
    fields=['masked_psnr','masked_ssim','masked_cc_psnr','masked_cc_ssim','psnr','ssim']
    vals=[]
    for i,v in enumerate(ev):
        mask=cv.imread(str(p/f'eval-mask-{i:05d}.png'),0)
        x=cv.imread(str(folder/'images'/v['file']),cv.IMREAD_UNCHANGED)
        a=x[:,:,3]
        if a.shape==mask.shape: assert np.array_equal(a,mask),('mask/order mismatch',i)
        else:
            assert np.mean((cv.resize(a,mask.shape[::-1])>127)!=(mask>127))<.007
        row=dict(index=i,key=v['key'],**{f:float(m[f][i]) for f in fields})
        gt=cv.imread(str(p/f'eval-gt-{i:05d}.png'))
        render=cv.imread(str(p/f'eval-render-{i:05d}.png'))
        diff=cv.absdiff(gt,render)
        fg=mask>127
        # normalized image residual in the interior and in a narrow silhouette/perforation band
        band=cv.dilate(mask,np.ones((7,7),'uint8'))!=cv.erode(mask,np.ones((7,7),'uint8'))
        for name,sel in [('edge_band',band),('inside',fg&~band),('outside',~fg&~band)]:
            row[name+'_mae_8bit']=round(float(diff[sel].mean()),4)
        vals.append(row)
    with (p/'scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(vals[0].keys()));wr.writeheader();wr.writerows(vals)
    groups=sorted(set(r['key'].split('/')[0] for r in vals))
    def subset(rows):
        return dict(count=len(rows),**{k:round(float(np.mean([r[k] for r in rows])),6) for k in vals[0] if k not in ['key','index']})
    stat={g:subset([r for r in vals if r['key'].startswith(g+'/')]) for g in groups}
    report=dict(training_images=len(info['views'])-len(ev),eval_images=len(ev),width=info['width'],height=info['height'],
        training_seconds=m['training_time'],all=subset(vals),groups=stat,lowest_masked_psnr=min(vals,key=lambda v:v['masked_psnr'])['key'])
    dump(p/'scores.json',report)
    board(p,report,vals)
    return report
def board(p,r,rows):
    # Compare original and render at identical scale. Each board includes all held-out images.
    basefont=Path(os.environ['WINDIR'])/'Fonts'
    def font(size,bold=False):return ImageFont.truetype(str(basefont/('msyhbd.ttc' if bold else 'msyh.ttc')),size)
    paper='#F0F0EB';ink='#152C30';mute='#416365';accent='#933D1F'
    W=1760;per=12
    for pg in range(0,len(rows),per):
        items=rows[pg:pg+per]; nrow=(len(items)+2)//3
        pic=Image.new('RGB',(W,205+334*nrow+64),paper);d=ImageDraw.Draw(pic)
        d.rectangle([0,0,W,10],fill=ink)
        d.text((44,35),'河妖后壳    /    留出视角核验',font=font(42,True),fill=ink)
        d.text((46,106),'每组左侧为遮罩照片，右侧为模型渲染。背景统一为黑色，保留视角中的配件与拍摄痕迹。',font=font(21),fill=mute)
        d.text((46,148),'训练 %d 张     留出 %d 张     画幅 %d × %d     名称为拍摄组与帧号'%(r['training_images'],r['eval_images'],r['width'],r['height']),font=font(20),fill=mute)
        d.text((1305,35),'主体平均 PSNR',font=font(21),fill=mute)
        d.text((1550,35),'主体平均 SSIM',font=font(21),fill=mute)
        d.text((1305,74),'%.2f dB'%r['all']['masked_psnr'],font=font(35,True),fill=ink)
        d.text((1550,74),'%.4f'%r['all']['masked_ssim'],font=font(35,True),fill=ink)
        for j,row in enumerate(items):
            i=row['index']; x=46+(j%3)*563; y=201+(j//3)*334
            for k,name in enumerate(('gt','render')):
                with Image.open(p/f'eval-{name}-{i:05d}.png') as q:
                    pic.paste(q.convert('RGB').resize((271,271),Image.Resampling.LANCZOS),(x+k*272,y))
            d.text((x,y+282),row['key'],font=font(20,True),fill=ink)
            d.text((x+274,y+282),'%.2f dB   /   %.4f'%(row['masked_psnr'],row['masked_ssim']),font=font(19),fill=accent if row['key']==r['lowest_masked_psnr'] else mute)
        d.text((46,pic.height-55),'分数仅反映当前角度的图像相似度，不能据此判定壳壁厚度、孔径或装配公差。',font=font(20),fill=mute)
        d.text((1610,pic.height-55),'%02d / %02d'%(pg//per+1,(len(rows)+per-1)//per),font=font(20),fill=mute)
        pic.save(p/('heldout_%02d.jpg'%(pg//per+1)),quality=95,subsampling=0)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--run',default='pilot')
    a.add_argument('--data',default=None)
    a.add_argument('--mm',action='store_true')
    args=a.parse_args()
    p=here/'runs'/args.run
    folder=here/(args.data or json.loads((here/'logs'/(args.run+'.args.json')).read_text())['data'])
    info=json.loads((folder/'views.json').read_text(encoding='utf-8'))
    coords=restore(p,info,p.name+'_mm.ply' if args.mm else None)
    print('Gaussian count',coords['gaussians'],'numeric transform residual (mm)',coords['float32_transform_max_mm'])
    print(json.dumps(score(p,info,folder),indent=1))
