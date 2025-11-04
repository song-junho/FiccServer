import os
new_dir = r'/'
os.chdir(new_dir)

import warnings
warnings.filterwarnings("ignore")

import server
from server.lib.curve import *
from datetime import *

curve_here = KrwTsyCurve("KRWTSYR", '20250723')

print(curve_here.get_dcf('20260624'))