from server.lib.sub_module import easily_used, m_multiprocess
from server.lib.sub_module import CpnSchedule
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
import server
from server.lib.excel_report import *

def get_mkt_cc_basis(t_date, ccy_0, ccy_1):
    list_tenor = ['1W', '1M', '2M', '3M', '6M', '9M', '12M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '7Y', '10Y']

    try:
        cls_basis = Basis(t_date, ccy_0, ccy_1)
    except:
        print(t_date)
        return None

    q_ = list()
    for tenor_nm in list_tenor:
        basis = cls_basis.get_ccbs(tenor_nm)
        q_.append([t_date, ccy_0, ccy_1, tenor_nm, basis])

    return q_


def get_curve(curve_id, t_date, ccy):
    return server.api.curves.get_curve(curve_id, t_date, ccy)

def mp_wrapper(args, func):
    return func(*args)

def insert_mkt_cc_basis(ccy_0, ccy_1, start_date, end_date):

    """
    MKT_CC_BASIS 내 BASIS 시계열 데이터 Insert 용도
    긴 기간을 적재하는 경우에 시간 소요가 크므로 멀티프로세스 로직 적용

    :param ccy_0:
    :param ccy_1:
    :param start_date:
    :param end_date:
    :return:
    """

    date_cls = easily_used.get_date_cls('KRW')

    dates_ = pd.date_range(start=start_date, end=end_date)
    dates_ = dates_.strftime('%Y%m%d').tolist()

    # list_date = list()
    # for x in dates_:
    #     if date_cls.is_good_day(pd.to_datetime(x)):
    #         list_date.append(x)
    list_date = dates_

    list_params = list(zip(list_date, [ccy_0] * len(list_date), [ccy_1] * len(list_date)))

    list_res = m_multiprocess.run_parallel(
        params=list_params
        , workers=10
        , func=get_mkt_cc_basis
        , process_type='PROCESS'
    )

    list_res = list(filter(lambda x: x is not None, list_res))

    q_ = list()
    for x in list_res:
        q_.extend(x)

    df = pd.DataFrame(data=q_, columns=['tdate', 'ccy', 'ccy2', 'tenor_name', 'basis'])
    easily_used.insert_many('MKT_CC_BASIS', df)
    server.conn.commit()

class Basis:

    def __init__(self, close_date, ccy0, ccy1):

        self.close_date = close_date
        self.ccy0 = ccy0
        self.ccy1 = ccy1

        self.using_tenor = ['1W', '1M', '2M', '3M', '6M', '9M', '12M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '7Y', '10Y']

        self.curve_config = {
            'KRWUSD': {
                'FLT_ID_0': 'KRW_SWAP_CD3M'
                , 'DCF_ID_0': 'KRW_SWAP_CD3M'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'EURUSD': {
                'FLT_ID_0': 'EUR_SWAP_ESTR'
                , 'DCF_ID_0': 'EURUSD_CCS_ESTR_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'JPYUSD': {
                'FLT_ID_0': 'JPY_SWAP_TONA'
                , 'DCF_ID_0': 'JPYUSD_CCS_TONA_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'GBPUSD': {
                'FLT_ID_0': 'GBP_SWAP_SONIA'
                , 'DCF_ID_0': 'GBPUSD_CCS_SONIA_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'AUDUSD': {
                'FLT_ID_0': 'AUD_SWAP_3L'
                , 'DCF_ID_0': 'AUDUSD_CCS_3L_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'SGDUSD': {
                'FLT_ID_0': 'SGD_SWAP_SORA'
                , 'DCF_ID_0': 'SGDUSD_CCS_SORA_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
            , 'CNHUSD': {
                'FLT_ID_0': 'CNY_SWAP_SORA'
                , 'DCF_ID_0': 'CNHUSD_CCS_3F_SOFR'
                , 'FLT_ID_1': 'USD_SWAP_SOFR'
                , 'DCF_ID_1': 'KRWUSD_CCS_3F_SOFR'
            }
        }

        self.ccy_dcb = {
            'KRW': 1  # act/365
            , 'USD': 3  # act/360
            , 'EUR': 3  # act/360
            , 'JPY': 3  # act/360
            , 'GBP': 3  # act/360
            , 'AUD': 1  # act/365
            , 'SGD': 1  # act/365
        }

        # CCY_0 현금흐름용 커브
        self.cls_flt_curve_0 = server.api.curves.get_curve(self.curve_config[ccy0 + ccy1]['FLT_ID_0'], close_date,
                                                           std_ccy=ccy0)
        self.cls_dcf_curve_0 = server.api.curves.get_curve(self.curve_config[ccy0 + ccy1]['DCF_ID_0'], close_date,
                                                           std_ccy=ccy0)

        # CCY_1 현금흐름용 커브
        self.cls_flt_curve_1 = server.api.curves.get_curve(self.curve_config[ccy0 + ccy1]['FLT_ID_1'], close_date,
                                                           std_ccy=ccy0)
        self.cls_dcf_curve_1 = server.api.curves.get_curve(self.curve_config[ccy0 + ccy1]['DCF_ID_1'], close_date,
                                                           std_ccy=ccy0)

    def __get_swap_sch(self, tenor_nm):

        """
        Cross USD의 Convention으로 고정시킨다.

        :param cls_curve:
        :param tenor_nm:
        :return:
        """

        fixed_freq = 3

        date_cls = easily_used.get_date_cls(self.ccy0, self.ccy1)

        start_date = date_cls.day_add(pd.to_datetime(self.close_date), 2, 1)
        end_date = date_cls.tenor_add(pd.to_datetime(start_date), tenor_nm, conv=0)

        swap_sch = CpnSchedule()
        swap_sch.schedule_ini(date_cls)
        swap_sch.let_swp_convention(dcb=1
                                        , rollconv=2
                                        , resetlag=1
                                        , paylag=2)

        swap_sch.get_swp_schedule(pd.to_datetime(self.close_date)
                                  , start_date
                                  , end_date
                                  , fixed_freq)

        return swap_sch

    @staticmethod
    def __get_list_cvg(swap_sch, dcb):

        # CVG
        list_cvg = list()
        for start_date, end_date in zip(swap_sch.list_start_date, swap_sch.list_end_date):
            x = FicNumericPack().getcvg(pd.to_datetime(start_date)
                                        , pd.to_datetime(end_date)
                                        , dcb=dcb)
            list_cvg.append(x)

        list_cvg = np.array(list_cvg)

        return list_cvg

    def __get_pv(self, cls_flt_curve, cls_dcf_curve, swap_sch):

        """
        특정 통화 SWAP 현금흐름 현가
        :return:
        """

        ccy = cls_dcf_curve.base_ccy.upper()
        dcb = self.ccy_dcb[ccy]

        # 1. 구간별 DCF
        list_dcf_t0 = [cls_dcf_curve.get_dcf(t_date=pd.to_datetime(x), dcb=dcb) for x in swap_sch.list_start_date]
        list_dcf_t1 = [cls_dcf_curve.get_dcf(t_date=pd.to_datetime(x), dcb=dcb) for x in swap_sch.list_end_date]
        list_dcf_pay = [cls_dcf_curve.get_dcf(t_date=pd.to_datetime(x), dcb=dcb) for x in swap_sch.list_pay_date]

        # CVG
        list_cvg = self.__get_list_cvg(swap_sch, dcb)

        ccy = cls_flt_curve.base_ccy.upper()
        dcb = self.ccy_dcb[ccy]
        # 3. Float
        # 2. 구간별 변동금리
        list_flt_rate = list()
        for start_date, end_date in zip(swap_sch.list_start_date, swap_sch.list_end_date):
            list_flt_rate.append(cls_flt_curve.get_flt_rate(start_date, end_date, dcb=dcb))

        # PV
        pv = sum(list_flt_rate[:] * list_cvg[:] * list_dcf_pay[:]) - list_dcf_t0[0] + list_dcf_t1[-1]

        return pv

    def get_ccbs(self, tenor_nm, use_curve=False):
        """
        :param tenor_nm:
        :param use_curve: 1Y 이상 Tenor 에 대한 CCBS 커브 활용 유/무
        :return:
        """

        curve_tenor = ['1W', '1M', '2M', '3M', '6M', '9M', '12M']

        if use_curve:
            curve_tenor.extend(['1Y', '18M', '2Y', '3Y', '5Y', '7Y', '10Y'])

        if tenor_nm in curve_tenor:

            tenor_nm = '12M' if tenor_nm == '1Y' else tenor_nm

            # 스케줄 생성
            swap_sch = self.__get_swap_sch(tenor_nm)

            # 각 현금흐름 PV 값 산출
            pv_ccy_0 = self.__get_pv(cls_flt_curve=self.cls_flt_curve_0
                                   , cls_dcf_curve=self.cls_dcf_curve_0
                                   , swap_sch=swap_sch)

            # 각 현금흐름 PV 값 산출
            pv_ccy_1 = self.__get_pv(cls_flt_curve=self.cls_flt_curve_1
                                   , cls_dcf_curve=self.cls_dcf_curve_1
                                   , swap_sch=swap_sch)

            # Pay Date DCF 산출 (CCS)
            list_dcf_pay = [self.cls_dcf_curve_0.get_dcf(t_date=pd.to_datetime(x), dcb=1) for x in swap_sch.list_pay_date]

            # CVG 산출 (CCS Convention 기준)
            list_cvg = self.__get_list_cvg(swap_sch, dcb=1)

            # CCBS 연산
            ccbs = (pv_ccy_1 - pv_ccy_0) / sum(list_cvg * list_dcf_pay)

        else:

            # 원화인 경우 CCS - IRS
            if self.ccy0 == 'KRW':

                irs_id = MKT_CURVE_ID_CONFIG[f"{self.ccy0}{self.ccy1}"]['IRS']['CCY0']
                ccs_id = MKT_CURVE_ID_CONFIG[f"{self.ccy0}{self.ccy1}"]['CROSS']

                irs_rate = easily_used.get_mmkt_rate(self.close_date, irs_id, tenor_nm)
                ccs_rate = easily_used.get_mmkt_rate(self.close_date, ccs_id, tenor_nm)

                ccbs = ccs_rate - irs_rate

            # 기타 통화 CCBS
            else:
                ccbs_id = MKT_CURVE_ID_CONFIG[f"{self.ccy0}{self.ccy1}"]['CROSS']

                tenor_nm_ = tenor_nm
                while 1:
                    try:
                        ccbs = easily_used.get_mmkt_rate(self.close_date, ccbs_id, tenor_nm_)
                        break
                    except:
                        index = np.where(np.array(self.using_tenor) == tenor_nm_)[0][0]
                        tenor_nm_ = self.using_tenor[index - 1]
        return ccbs