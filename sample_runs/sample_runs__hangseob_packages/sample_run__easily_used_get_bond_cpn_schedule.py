import pandas

from server.lib.sub_module import easily_used
import logging
#import pandas as pd

logging.basicConfig(
    filename='test_log.log',
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

bond_sch = easily_used.get_bond_cpn_schedule('KR103501GA92', '20230610')

logging.info("bond_sch type = " + str(type(bond_sch)))
logging.info("fixing_date type = " + str(type(bond_sch.loc[0,'fixing_date'])))
sampleTimeStamp = pandas.Timestamp(2025,10,20)
logging.info("Sample Time Stamp = " + str(sampleTimeStamp))
logging.info("pandas timestamp type = " + str(type(sampleTimeStamp)))
logging.info("\n" + bond_sch.to_string(index=False))

