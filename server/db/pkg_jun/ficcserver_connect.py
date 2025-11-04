import os
import sys
new_dir = r'C:\Users\Administrator\PycharmProjects\FiccServer'
sys.path.insert(0, new_dir)
os.chdir(new_dir)

# sys.path.append(r'C:\Users\Administrator\PycharmProjects\FiccServer')

import server
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib.sub_module import easily_used, BmCurve
from server.lib import market_data, pricing
from pandas.tseries.offsets import BDay
from plotly.subplots import make_subplots
import plotly.graph_objects as go
import cx_Oracle
from server.lib.screen import Screener, BondData
from server.lib.excel import book_report_funcs
from server.db.ficc_mongo_db import FiccMongoDB
from server.db.ficc_sql import read_sql
from server.lib.asset_group_config import ASSET_GROUP_INFO
from server.lib.excel import *
import warnings
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import uuid
from server.db.query_pkg.test_j import jdate as jd
from itertools import product
import importlib
