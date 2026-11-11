"""Every transfer into/out of an address. Usage: python trace.py <project> [address|name]  (default: first address in A)."""
import sys

from common.chain import load

P = load(sys.argv[1])
a = sys.argv[2] if len(sys.argv) > 2 else next(iter(P.A))
P.summarise(P.A.get(a, a))
