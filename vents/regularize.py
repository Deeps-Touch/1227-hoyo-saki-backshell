from pathlib import Path
src=Path('edgefitB.py').read_text(encoding='utf-8-sig')
src=src.replace('template,data,show=False','template,data,show=False,axis_constraint=False')
src=src.replace('for it in range(14):',"if axis_constraint: wprior[3:5]=1/.009\n for it in range(14):")
src=src.replace('if show:print(i,it','if axis_constraint: x[3:5]=np.clip(x[3:5],-.055,.055)\n  if show:print(i,it')
Path('edgefitC.py').write_text(src)
src=Path('fusion.py').read_text(encoding='utf-8-sig')
src=src.replace('from edgefitB import *','from edgefitC import *')
src=src.replace('def refine_one(cams,record,groups):','def refine_one(cams,record,groups,axis_constraint=False):')
src=src.replace('fit=fitone(cams,item,template,train)','fit=fitone(cams,item,template,train,axis_constraint=axis_constraint)')
src=src.replace("row['accepted']=bool(use)", "row['axis_constraint']=axis_constraint\n row['accepted']=bool(use)")
src=src.replace("r,check=refine_one(views,rec,groups);cad.append(r);rows.append(check)", """r,check=refine_one(views,rec,groups)
  if check['axis_delta_degrees']>4.5 or rec['id']>=64:
   cr,cc=refine_one(views,rec,groups,True)
   if (cc.get('after',999) < check.get('after',999)+.05 or rec['id']>=64) and cc['accepted']:r,check=cr,cc
   elif check['axis_delta_degrees']>5 and rec['id']>=64:r,check=cr,cc
  cad.append(r);rows.append(check)""")
Path('fusionC.py').write_text(src)
