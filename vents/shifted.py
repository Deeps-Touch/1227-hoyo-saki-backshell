from external import *
def remap(marks):
 trans={53:41,63:53,67:66,68:67,70:63,71:70,69:68,48:37,54:48,56:54,49:56,44:31,46:44,38:46,55:71,41:17,37:12}
 return {trans[k]:v for k,v in marks.items()}
if __name__=='__main__':
 cad={r['id']:r for r in json.load(open(home/'A_cad.json'))}
 data=calibrate(cad);add=multi_solve(data,cad)
 for i,marks in external.items():
  m=remap(marks)
  try:
   c=estimate('226/%04d'%i,m,cad|add)
   print(i,'camera',np.round((c.center-T)@B.T,2),'f=',round(c.f,3))
   visualize(c,cad|add,name='alt')
  except Exception as e:print(e)
