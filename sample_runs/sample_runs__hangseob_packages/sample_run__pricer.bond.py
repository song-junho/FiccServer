# use given bond_schedule

from server.lib.pricer.bond import bond_price_from_YTM, bond_YTM_from_price
from server.lib.pricer.generate_coupon_schedule import generate_coupon_schedule
from server.lib.pricer.FICC_data_format import coupon_convention
import logging
import pandas as pd

logging.basicConfig(
    filename='test_log.log',
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logging.info("===================================================================")
logging.info("=== new test start ================================================")
logging.info("===================================================================")

if False:
    logging.info("===bond schedule from KR bond code================")

    bond_sch01 = easily_used.get_bond_cpn_schedule('KR103501GA92', '20230610')

    logging.info("bond_sch type = " + str(type(bond_sch01)))
    logging.info("bond_sch = " + "\n" + bond_sch01.to_string(index=False))

    result = pv_bond_by_ytm(bond_sch01, 0.03, datetime.datetime(2023, 6, 12), True)

    logging.info("result price = " + str(result['price']))
    logging.info("calc detail = " + "\n" + result['detail'].to_string(index=False))

logging.info("===bond schedule coded manually & discount conv <> bond convention================")

holiday_Series = pd.Series([pd.Timestamp(2100, 1, 1), pd.Timestamp(2101, 1, 1)])

coupon_convention_here = coupon_convention()
coupon_convention_here.holiday_Series = holiday_Series

logging.info( coupon_convention_here.__class__.__name__ )
logging.info( coupon_convention_here.dict())

coupon_schedule_here = generate_coupon_schedule(
    coupon_convention_here,
    effectivedate=pd.Timestamp(2023, 9, 11),
    maturitydate=pd.Timestamp(2024, 9, 11),
    coupon_rate=0.04
)

#print(coupon_schedule_here)
logging.info("coupon_schedule_here=" + "\n" + coupon_schedule_here.to_string(index=False))

discount_convention_here = coupon_convention()
logging.info("discount_conventionv" + "\n" + coupon_schedule_here.to_string(index=False))
discount_convention_here.holiday_Series = holiday_Series

effective_date = pd.Timestamp(2023, 9, 11)

result = bond_price_from_YTM(coupon_schedule_here, 0.03, effective_date, False, discount_convention_here)

logging.info("dirty_price " + str(result['dirty_price']))
logging.info("details" + "\n" + result['detail'].to_string(index=False))

#print(result['price'])
#print(result['detail'])

result = bond_YTM_from_price(coupon_schedule_here, result['dirty_price'], 0.02, effective_date, False, discount_convention_here)

logging.info("ytm " + str(result['ytm']))
logging.info("num_pricing " + str(result['num_pricing']))
logging.info("details" + "\n" + result['detail'].to_string(index=False))
