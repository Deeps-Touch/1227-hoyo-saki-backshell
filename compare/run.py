"""Compatibility entry point for previous model iterations. Prefer compare.py."""
from compare import parse,outputs,finish
if __name__=='__main__':
    import pickle
    a=parse()
    r=outputs(a)
    with (a.out/'cache.bin').open('wb') as f:pickle.dump(r,f)
    finish(a,*r)
