import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
import re
from datetime import datetime

pd.set_option("display.max_columns", 800)
pd.set_option("display.max_rows", 800)

import os

new_dir = r'D:\git repositories\ficcServer241127'

os.chdir(new_dir)

import server
from server.lib.sub_module import easily_used, BmCurve
from server.lib import market_data, pricing
from pandas.tseries.offsets import BDay


from plotly.subplots import make_subplots
import plotly.graph_objects as go

from server.lib.curve import IrsCurve

close_date = '20251002'
server.close_date = close_date
cls_irs_curve = IrsCurve('KRW_SWAP_CD3M', close_date)

print( cls_irs_curve.get_dcf('20261002') )