
from fastapi import APIRouter, Query
from server.jobs.batch import *
from server.util import monitor
import server
import inspect

router = APIRouter(
    prefix="/batch"
)

@router.get("/start_batch/{close_date}/{job_nm}/{batch_type}")
async def start_batch(close_date: str, job_nm: str, batch_type: str):
    '''
    배치 전체 메소드 실행
    :return:?
    '''
    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    StartBatch(server.logger, close_date).run(job_nm=job_nm, batch_type=batch_type)

@router.get("/set_curve/{build_curve_id}/{close_date}/{shift_tenor_len}/{shift}")
async def set_curve(build_curve_id: str, close_date: str, shift_tenor_len: str, shift: str):
    '''
    배치 전체 메소드 실행
    :return:?
    '''

    if shift_tenor_len == "0":
        server.api.get_curve(build_curve_id, close_date, is_delta=True)
    else:
        shift_tenor_len = int(shift_tenor_len)
        shift = int(shift)
        server.api.get_curve(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=True)

@router.get("/update_morning_data/{close_date}")
async def update_morning_data(close_date: str):
    '''
    데이터 체크
    :return:
    '''
    # 엑셀 호출
    server.close_date = close_date
    UpdateMorningData(server.logger, close_date).run()

@router.get("/upload_us_bond_data/{close_date}")
async def upload_us_bond_data(close_date: str):
    '''
    데이터 체크
    :return:
    '''
    # 엑셀 호출
    server.close_date = close_date
    UploadUsBondData(server.logger, close_date).run()

@router.get("/upload_basic_rate/{close_date}")
async def upload_basic_rate(close_date: str):
    '''
    데이터 체크
    :return:
    '''
    # 엑셀 호출
    server.close_date = close_date
    UploadBasicRate(server.logger, close_date).run()

@router.get("/check_data/{close_date}")
async def check_data(close_date: str):
    '''
    데이터 체크
    :return:
    '''
    # 엑셀 호출
    server.close_date = close_date
    CheckData(server.logger, close_date).run()

@router.get("/gen_trade_info/{close_date}")
async def gen_trade_info(close_date: str):
    '''
    CCY,기관간RP,내부간거래 Trade 생성
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    GenTradeInfo(server.logger, close_date).run()

@router.get("/gen_cpn_and_fixing_cpn/{close_date}")
async def gen_cpn_and_fixing_cpn(close_date: str):
    '''
    FIC_BOND_CPN 생성, 금리픽싱
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    GenCpnAndFixingCpn(server.logger, close_date).run()

@router.get("/calc_close_bond/{close_date}")
async def calc_close_bond(close_date: str):
    '''
    FIC_BOND_BOOK 생성(F파 펀드 Only)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcCloseBond(server.logger, close_date).run()

@router.get("/calc_close_swap/{close_date}")
async def calc_close_swap(close_date: str):
    '''
    FIC_SWAP_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcCloseSwap(server.logger, close_date).run()

@router.get("/calc_close_spot/{close_date}")
async def calc_close_spot(close_date: str):
    '''
    FIC_CCY_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcCloseSpot(server.logger, close_date).run()

@router.get("/create_infomax_min3_ytm/{close_date}")
async def create_infomax_min3_ytm(close_date: str):
    '''
    FIC_CCY_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CreateInfomaxMIN3(server.logger, close_date).run()

@router.get("/calc_swap_etc/{close_date}")
async def calc_swap_etc(close_date: str):
    '''
    FIC_SWAP_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcSwapEtc(server.logger, close_date).run()

@router.get("/close_eqty/{close_date}")
async def close_eqty(close_date: str):
    '''
    FIC_EQTY_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseEqty(server.logger, close_date).run()

@router.get("/close_cp_funding/{close_date}")
async def close_cp_funding(close_date: str):
    '''
    FIC_CP_FUNDING_COST 생성
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCpFunding(server.logger, close_date).run()

@router.get("/set_curves/{close_date}")
async def set_curves(close_date: str):
    '''
    Set Curve
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    SetCurves(server.logger, close_date).run()

@router.get("/set_pv/{close_date}")
async def set_pv(close_date: str):
    '''
    Set Curve
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    SetPv(server.logger, close_date).run()

@router.get("/set_risk/{close_date}")
def set_risk(close_date: str):
    '''
    Set Curve
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    SetRisk(server.logger, close_date).run()

@router.get("/set_swap_point_delta/{close_date}")
async def set_swap_point_delta(close_date: str):
    '''
    CCY SPREAD shift에 따른 SWAP POINT 테이블 생성
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    SetSwapPointDelta(server.logger, close_date).run()

@router.get("/calc_funding/{close_date}")
async def calc_funding(close_date: str):
    '''
    CALC VBOND BOOK,CASH FLOW,본지점자금
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcFunding(server.logger, close_date).run()

@router.get("/calc_etc/{close_date}")
async def calc_etc(close_date: str):
    '''
    CALC ETC SQL
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcEtc(server.logger, close_date).run()

@router.get("/ccy_swap_update/{close_date}")
async def ccy_swap_update(close_date: str):
    '''
    ccy_swap_update
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CcySwapUpdate(server.logger, close_date).run()

@router.get("/calc_fwd_ccy/{close_date}")
async def calc_fwd_ccy(close_date: str):
    '''
    calc_fwd_ccy
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcFwdCcy(server.logger, close_date).run()

@router.get("/update_ccp_adjustment/{close_date}")
async def update_ccp_adjustment(close_date: str):
    '''
    update_ccp_adjustment
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    UpdateCcpAdjustment(server.logger, close_date).run()

@router.get("/calc_mkt_rate_exp/{close_date}")
async def calc_mkt_rate_exp(close_date: str):
    '''
    가상테너 Rate 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcMktRateExp(server.logger, close_date).run()

@router.get("/calc_pv01/{close_date}")
async def calc_pv01(close_date: str):
    '''
    PV01 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcPv01(server.logger, close_date).run()

@router.get("/close_carry_morning/{close_date}")
async def close_carry_morning(close_date: str):
    '''
    Carry, Rolling 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCarryMorning(server.logger, close_date).run()

@router.get("/get_ccy_basis_slope/{close_date}")
async def get_ccy_basis_slope(close_date: str):
    '''
    ccy basis slope 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    GenCcyBasisSlope(server.logger, close_date).run()

@router.get("/update_kp_sector_rate/{close_date}")
async def update_kp_sector_rate(close_date: str):
    '''
    KP SECTOR RATE 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    UpdateKpSectorRate(server.logger, close_date).run()

@router.get("/calc_biz_one_cash_flow/{close_date}")
async def calc_biz_one_cash_flow(close_date: str):
    '''
    CALC BIZONE CASH FLOW

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcBizOneCashFlow(server.logger, close_date).run()

@router.get("/calc_pl_cost/{close_date}")
async def calc_pl_cost(close_date: str):
    '''
    CALC BIZONE CASH FLOW

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcPlCost(server.logger, close_date).run()

@router.get("/calc_els_call_schedule/{close_date}")
async def calc_els_call_schedule(close_date: str):
    '''
    CALC BIZONE CASH FLOW

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcElsCallSchedule(server.logger, close_date).run()

@router.get("/calc_stat_data/{close_date}")
async def calc_stat_data(close_date: str):
    '''
    STAT 데이터 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CalcStatData(server.logger, close_date).run()

@router.get("/close_curve_risk/{close_date}")
async def close_curve_risk(close_date: str):
    '''
    curve risk 생성 (delta)

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCurveRisk(server.logger, close_date).run()

@router.get("/close_curve_risk_bond/{close_date}")
async def close_curve_risk_bond(close_date: str):
    '''
    curve risk 생성 (delta)

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCurveRiskBond(server.logger, close_date).run()

@router.get("/close_curve_risk_etc/{close_date}")
async def close_curve_risk_etc(close_date: str):
    '''
    curve risk 생성 (delta)

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCurveRiskEtc(server.logger, close_date).run()

@router.get("/convex_adjust/{close_date}")
async def convex_adjust(close_date: str):
    '''
    CONVEXITY ADJUST, SOFR REPO리스크조정

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    ConvexAdjust(server.logger, close_date).run()

@router.get("/close_analytics/{close_date}")
async def close_analytics(close_date: str):
    '''
    calculation YTM, TOTAL RETURN, SPREAD

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseAnalytics(server.logger, close_date).run()

#-------------------저녁마감---------------------------------------------

@router.get("/ccypart1close_renewal/{close_date}")
async def ccypart1close_renewal(close_date: str):
    '''
    저녁 마감
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    Ccypart1closeRenewal(server.logger, close_date).run()

@router.get("/close_curve_risk_night/{close_date}")
async def close_curve_risk_night(close_date: str):
    '''
    저녁 마감
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CloseCurveRiskNight(server.logger, close_date).run()


@router.get("/adjust_sofrswap_risk/{close_date}")
async def adjust_sofrswap_risk(close_date: str):
    '''
    (임시)SOFR스왑 리스크 조정

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    AdjustSofrswapRisk(server.logger, close_date).run()

@router.get("/check_curverisk_data/{close_date}")
async def check_curverisk_data(close_date: str):
    '''
    CHECK CURVE RISK RESULT

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CheckCurveRiskData(server.logger, close_date).run()

@router.get("/new_batch_start/{close_date}")
async def new_batch_start(close_date: str):
    '''
    CHECK CURVE RISK RESULT

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    await NewBatchStart(server.logger, close_date).run()

@router.get("/create_infomax_min3_ytm/{close_date}")
async def create_infomax_min3_ytm(close_date: str):
    '''
    FIC_CCY_BOOK 생성(펀드 전체)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    CreateInfomaxMIN3(server.logger, close_date).run()

# @router.get("/upload_bond_report_data/{close_date}/{t_date}")
# async def upload_bond_report_data(close_date: str, t_date: str):
@router.get("/upload_bond_report_data")
async def upload_bond_report_data(
        close_date: str
        , t_date: str
        , is_refresh_all: bool):
    '''
    북레포트 관련 데이터 MongoDB에 업데이트

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)

    if t_date == '':
        t_date = None

    UploadBondReportData(server.logger, close_date).upload_bond_report_data(is_refresh_all=is_refresh_all,
                                                                            t_date=t_date)

@router.get("/excel_bond_report/{close_date}/{ex_date}")
async def excel_bond_report(close_date: str, ex_date: str):

    '''
    북레포트(excel) 생성 , 전체 시트 생성

    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)
    ExcelBondReport(server.logger, close_date, ex_date).run()


from typing import List

@router.get("/reset_excel_bond_report")
async def reset_excel_bond_report(
        close_date: str
        , ex_date: str
        , list_sector_nm: List[str] = Query(...)):
    '''
    개별 섹터 데이터 업데이트 & 엑셀 시트 생성 (주로 트러블 슈팅 할때 용도)
    :return:
    '''

    server.close_date = close_date
    monitor.set_worker(inspect.currentframe().f_code.co_name)

    book_report_funcs.set_book_report_data(close_date, list_group_name=list_sector_nm)
    book_report_funcs.set_tenor_metrix(close_date)
    book_report_funcs.set_book_flow(close_date)

    cls_excel_bond_report = ExcelBondReport(server.logger, close_date, ex_date)

    cls_excel_bond_report.create_book_flow_sheet()
    cls_excel_bond_report.create_tenor_metrix_sheet()

    for sector_nm in list_sector_nm:
        ExcelBondReport(server.logger, close_date, ex_date).create_sector_sheet(sector_nm=sector_nm)
