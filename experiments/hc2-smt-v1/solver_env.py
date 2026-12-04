"""Use only the previously installed, project-local Z3 distribution."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/research-smt/python'))
import z3
if z3.get_version()!=(4,15,4,0):raise RuntimeError('Expected Z3 4.15.4.0')
