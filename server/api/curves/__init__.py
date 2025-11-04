from fastapi import APIRouter
import server
import pickle
import pandas as pd
from datetime import timedelta
from server.lib.curve import IrsCurve, CcsCurve, SectorCurve, KrwTsyCurve
from server.lib import easily_used

router = APIRouter(
    prefix="/curves"
)

@router.get("/get_curve/")
def get_curve(build_curve_id, close_date='', std_ccy="KRWUSD", shift_tenor_len=None, shift=0,
              is_delta=False, day_add=0, curve_ccy="KRW"):

    close_date = server.close_date if close_date == '' else close_date

    swap_curve_id = build_curve_id + "," + str(close_date) + "," + ('' if std_ccy is None else std_ccy) + "," \
                    + ('' if (shift_tenor_len is None) | (shift_tenor_len == 0) else str(shift_tenor_len)) + "," \
                    + str(shift) + "," + str(is_delta) + "," + str(day_add) + "," + str(day_add) + "," + curve_ccy

    cahce = server.redis_client.get(swap_curve_id)

    if cahce is None:

        if build_curve_id in ["KRW_SWAP_CD3M", "KRW_SWAP_KOFR", "USD_SWAP_SOFR", 'JPY_SWAP_TONA', 'EUR_SWAP_ESTR', 'EUR_SWAP_LIBOR','HKD_SWAP_LIBOR','HKD_SWAP_LIBOR','HKD_SWAP_HONIA','GBP_SWAP_SONIA','CNY_SWAP_LIBOR', 'AUD_SWAP_3L', 'SGD_SWAP_SORA']:
            cls_swap_curve = IrsCurve(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta, day_add=day_add)
        # elif build_curve_id in ["KRWUSD_CCS_3F_SOFR", "KRWUSD_CCS_3L_SOFR", 'JPYUSD_CCS_TONA_SOFR','EURUSD_CCS_ESTR_SOFR','HKDUSD_CCS_HONIA_SOFR','GBPUSD_CCS_SONIA_SOFR','CNHUSD_CCS_LIBOR_SOFR']:
        elif build_curve_id in ["KRWUSD_CCS_3F_SOFR", "KRWUSD_CCS_3L_SOFR", 'JPYUSD_CCS_TONA_SOFR',
                                'EURUSD_CCS_ESTR_SOFR', 'GBPUSD_CCS_SONIA_SOFR',
                                'CNHUSD_CCS_LIBOR_SOFR', 'AUDUSD_CCS_3L_SOFR', 'SGDUSD_CCS_SORA_SOFR']:
            cls_swap_curve = CcsCurve(build_curve_id, close_date, std_ccy=std_ccy, shift_tenor_len=shift_tenor_len, shift=shift,
                                      is_delta=is_delta, day_add=day_add)
        elif build_curve_id in ["KRWTSYR"]:
            cls_swap_curve = KrwTsyCurve(build_curve_id, close_date)
        else:
            # sector_curve 변환
            ccy_build_curve_id = {
                "KRW": "KRW_SWAP_CD3M"
                , "USD": "USD_SWAP_SOFR"
                , "EUR": "EUR_SWAP_ESTR"
                , "KRWUSD": "KRWUSD_CCS_3F_SOFR"
            }

            sector_curve_id = build_curve_id
            build_curve_id = ccy_build_curve_id[curve_ccy]

            cls_swap_curve = SectorCurve(build_curve_id, sector_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta, day_add=day_add)

        server.redis_client.set(swap_curve_id, pickle.dumps(cls_swap_curve), timedelta(seconds=1200))
    else:
        cls_swap_curve = pickle.loads(cahce)

    return cls_swap_curve


@router.get("/get_dcf/")
def get_dcf(build_curve_id, t_date, shift_tenor: int = None, shift: int = 0, dcb: int = 2, std_ccy: str = None, is_init: bool = False, t_cvg=-1):

    '''
    Set Curve
    :return:
    '''

    # 캐시 저장 여부 확인
    if shift == 0:
        dcf_id = "DCF" + "," + build_curve_id + "," + str(t_date) + "," + str(dcb) + "," + str(t_cvg)
    else:
        dcf_id = "DCF" + "," + build_curve_id + "," + str(t_date) + "," + str(dcb) + "," + str(t_cvg) + "," + (
            '' if shift_tenor is None else str(shift_tenor)) + "," + str(
            shift) + "," + ('' if std_ccy is None else str(std_ccy))

    dcf = server.redis_client.get(dcf_id)
    if (dcf is None) or is_init:
        # dcf 데이터 생성
        my_build_curve = pickle.loads(server.redis_client.get(build_curve_id))
        dcf = my_build_curve.get_dcf(pd.to_datetime(t_date), shift_tenor, shift, dcb=dcb, std_ccy=std_ccy, t_cvg=t_cvg)

        # 캐시 저장
        server.redis_client.set(dcf_id, dcf, timedelta(seconds=1000))
    else:
        dcf = float(dcf)

    return dcf
