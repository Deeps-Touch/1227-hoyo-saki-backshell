"""Shared input and output paths for the v2.0 reproduction."""
from pathlib import Path
import os,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=HERE/'build'
BODY=OUT/'v3final'
os.chdir(ROOT)  # The shell generator reads its config relative to this directory.
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PAD='1')
sys.path[:0]=[str(ROOT/'code'),str(ROOT/'studio')]
