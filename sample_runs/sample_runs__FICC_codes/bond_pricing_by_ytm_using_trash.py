import pandas as pd
from server.lib.sub_module import easily_used
from hangseob_test.bond_pricer_trashy import pv_bond_by_ytm
import logging

logging.basicConfig(
    filename='data.log',
    level=logging.INFO
    #format='%(asctime)s - %(levelname)s - %(message)s',
    #datafmt='%Y-%m-%d %H:%M:%S'
)

bond_sch = easily_used.get_bond_cpn_schedule('KR103501GA92', '20240910')

print(bond_sch)

logging.info("\n" + bond_sch.to_string(index=False))
logging.info("ttt")
print(pv_bond_by_ytm(bond_sch, 0.0, '20240910'))