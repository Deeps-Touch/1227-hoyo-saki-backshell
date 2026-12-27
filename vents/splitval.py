from pathlib import Path
source=Path('fusionC.py').read_text()
source=source.replace("z=np.array([[q['old'],q['new']] for q in check])", """dev=[q for q in check if int(q['key'][-2:])%10==1]
  z=np.array([[q['old'],q['new']] for q in dev]) if dev else np.zeros((1,2))""")
source=source.replace("row['axis_constraint']=axis_constraint", """row['axis_constraint']=axis_constraint
 row['validation_n']=sum(1 for q in check if int(q['key'][-2:])%10==1)
 row['test_n']=len(check)-row['validation_n']""")
source=source.replace("cad.append(r);rows.append(check)", """r['fusion_check']['selected_adjustment_mm']=check['adjustment_mm'] if check['accepted'] else 0.
  r['fusion_check']['selected_axis_delta_degrees']=check['axis_delta_degrees'] if check['accepted'] else 0.
  cad.append(r);rows.append(check)""")
Path('fusefinal.py').write_text(source)
source=Path('flipqa.py').read_text()
source=source.replace("for v in r['check'] if (part==", "for v in r['check'] if int(v['key'][-2:])%10==6 and (part==")
source=source.replace("int(k.split('/')[1])%5==1","int(k.split('/')[1])%10==6")
source=source.replace('for key in keys[::4]','for key in keys[::2]')
source=source.replace("'holdout_old_px','holdout_new_px'", "'validation_old_px','validation_new_px'")
Path('qafinal.py').write_text(source)
source=Path('finalB.py').read_text()
source=source.replace('from fusionC import *','from fusefinal import *').replace('from flipqa import','from qafinal import')
Path('runfinal.py').write_text(source)
