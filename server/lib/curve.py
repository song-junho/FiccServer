from abc import *
import server
import numpy as np
import pandas as pd
import pickle
from functools import reduce
from tqdm import tqdm
from datetime import datetime, timedelta
import json
from server.lib import market_data
from server.lib.pricing import *
from server.lib.sub_module import DateHandler, MDateHandler, CpnSchedule, m_numeric
from server.db.query_pkg import FicNumericPack, CurveBuilding
import inspect
from server.lib.sub_module import easily_used
from server.db.ficc_sql import read_sql, execute
from .curve_config import *
from scipy.optimize import newton


class Curve(metaclass=ABCMeta):
    """
    1. 초기화
        1-1. set_instruments
    2. dcf 호출 (args: rate_id, shift)
        2-1. get_instruments
        2-2. get_cfwd
        2-3. calculate_dcf
    """

    def __init__(self, build_curve_id, close_date, shift_tenor_len=None, shift=0, is_delta=False, day_add=0, base_ccy='KRW', curve_ccy='KRW'):

        self.build_curve_id = build_curve_id
        self.close_date = close_date  # instrument를 생성하면서 close_date 는 day_add가 적용된 값으로 변경된다.
        self.base_ccy = base_ccy

        # 클래스 생성일자
        self.update_time = datetime.today()

        # pkg
        self.c_m_date_handler = MDateHandler()
        self.all_date_cls = self.set_date_cls()

        # 클래스 내 파리마터
        self.is_delta = is_delta
        self.day_add = day_add
        self.shift_tenor_len = shift_tenor_len
        self.shift = shift

        self.df_cfwd = None

        self.build_curve_id_curve_id = None
        if self.build_curve_id_curve_id == None:
            self.build_curve_id_curve_id = {
                "KRW_SWAP_CD3M": "KRWQ3L"
                , "USD_SWAP_SOFR": "USDASFR"
                , "EUR_SWAP_ESTR": "EURASTR"
                , "KRWUSD_CCS_3L_SOFR": "KRWUSD3LSFR"
            }

    def get_delta_tenor(self, ccy, df_instruments):
        df = easily_used.get_union_delta_tenor(ccy)
        if ccy == "KRW":
            df = df[df['instrument'] == 'BOND_IRS']
        elif ccy == "USD":
            df = df[df['instrument'] == 'OIS']
        elif ccy == "EUR":
            df = df[df['instrument'] == 'OIS']
        else:
            raise

        close_date = pd.to_datetime(self.close_date)
        # df["tenor"] = df["tenor"].replace("1Y", "12M")
        df["end_date_cvg"] = df["tenor"].apply(
            lambda x: FicNumericPack().getcvg(close_date, self.c_m_date_handler.tenor_add(close_date, x)))

        def f(x):

            unit = x[-1]
            length = int(x[:-1])

            if unit == "M":
                return length
            elif unit == "Y":
                return length * 12

        df["rate_len"] = df["tenor"].apply(lambda x: f(x))
        df = df[["tenor", "rate_len", "end_date_cvg"]].rename(columns={"tenor": "tenor_nm"})

        # 반환값: DELTA에 사용 되는 Tenor List
        # list_delta_tenor = df["rate_len"].to_list()

        # 20개 Tenor 강제 지정(임시)
        list_delta_tenor = [3, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120, 144, 180, 240, 300, 360]
        df = pd.DataFrame()

        # 1. 없는 tenor 확인
        cls_date_cls = easily_used.get_date_cls(ccy)
        dcb = df_instruments["dcb"].values[-1]
        list_not_in_tenor = sorted(list(set(list_delta_tenor) - set(df_instruments["rate_len"])))

        # 2. line interpolation
        df = df_instruments.copy()
        cls_date_cls = easily_used.get_date_cls(ccy)
        dcb = df_instruments["dcb"].values[-1]
        for tenor in list_not_in_tenor:

            # 가장 마지막 row를 복제
            df = df.append(df.iloc[-1]).reset_index(drop=True)

            if tenor % 12 == 0:
                tenor_nm = str(tenor // 12) + "Y"
            else:
                tenor_nm = str(tenor) + "M"

            end_date = cls_date_cls.tenor_add(pd.to_datetime(self.close_date), tenor_nm)
            end_cvg = FicNumericPack().getcvg(self.close_date, end_date, dcb=dcb)

            t_rate = m_numeric.lineint(df_instruments["end_date_cvg"].to_list(), df_instruments["rate"].to_list(), end_cvg)

            df.loc[len(df) - 1, "rate"] = t_rate
            df.loc[len(df) - 1, "rate_len"] = tenor
            df.loc[len(df) - 1, "tenor_nm"] = tenor_nm
            df.loc[len(df) - 1, "end_date"] = end_date
            df.loc[len(df) - 1, "end_date_cvg"] = end_cvg

            df = df.sort_values("rate_len").reset_index(drop=True)

        return df, list_delta_tenor

    def set_date_cls(self):
        df_0 = easily_used.get_build_curve_id(self.build_curve_id)
        ccy0 = df_0.iloc[0]['ccy']
        ccy1 = df_0.iloc[0]['ccy2']

        return easily_used.get_date_cls(ccy0, ccy1)

    def get_mmkt_instrument(self, rate_type):
        """
        쿼리 호출 속도 이슈로 추가
        :return:
        """

        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(self.close_date) + "," + str(rate_type)

        cache = server.redis_client.get(output_id)
        if cache is None:

            if rate_type == "CCSSPRDSFR":
                query = f'''
                    select
                    a.rateid as rate_id, 
                    nvl(a.tenornm,'N/A') as tenor_nm,
                    nvl(c.day_cnt_basis,1) as dcb, 
                    nvl(c.roll_conv,2) as roll_conv,  
                    a.rate as rate,
                    nvl(c.reset_lag,0) as reset_lag,
                    nvl(fic_numeric_pack.tenortolen(a.tenornm),0) as rate_len,
                    nvl(d.fixed_freq,0) as fixed_freq,     
                    a.ccy as ccy,
                    a.ccy2 as ccy2,
                    a.ratetype as rate_type          
                    from 
                        fic_curve_vrate_new a
                        left outer join (select * from mmkt_curve_member where use_flag='Y' or use_flag='N') c on c.rate_id=a.rateid 
                        left outer join mmkt_ccy_curve d on d.curve_id=a.curveid
                    where 1=1
                        and a.tdate = '{self.close_date}'
                '''
            else:
                query = f'''
                    select
                    a.rate_id as rate_id, 
                    nvl(a.tenor_name,'N/A') as tenor_nm,
                    nvl(c.day_cnt_basis,1) as dcb, 
                    nvl(c.roll_conv,2) as roll_conv,  
                    a.mid as rate,
                    nvl(c.reset_lag,0) as reset_lag,
                    nvl(fic_numeric_pack.tenortolen(a.tenor_name),0) as rate_len,
                    nvl(d.fixed_freq,0) as fixed_freq,
                    a.ccy as ccy,
                    a.ccy2 as ccy2,
                    a.rate_type as rate_type
                    from 
                        mmkt_rate a
                        left outer join (select * from mmkt_curve_member where use_flag='Y') c on c.rate_id=a.rate_id 
                        left outer join mmkt_ccy_curve d on d.curve_id=a.curve_id
                    where 1=1
                        and a.tdate = '{self.close_date}'
                        and c.day_cnt_basis is not null
                '''
            df = read_sql(query, server.conn)
            df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(cache)

        return df

    def get_vrate_instrument(self):

        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(self.close_date) + "," + str(self.build_curve_id)

        cache = server.redis_client.get(output_id)
        if cache is None:
            query = f'''
                    select
                    a.curveid as curve_id, 
                    a.rateid as rate_id, 
                    nvl(a.tenornm,'N/A') as tenor_nm,
                    nvl(c.day_cnt_basis,1) as dcb, 
                    nvl(c.roll_conv,2) as roll_conv,  
                    a.rate as rate,
                    nvl(c.reset_lag,0) as reset_lag,
                    nvl(fic_numeric_pack.tenortolen(a.tenornm),0) as rate_len,
                    nvl(d.fixed_freq,0) as fixed_freq,
                    a.ccy as ccy,
                    a.ccy2 as ccy2,
                    a.ratetype as rate_type, 
                    d.pay_lag as paylag
                    from 
                        fic_curve_vrate_new a
                        left outer join (select * from mmkt_curve_member where use_flag='Y' or use_flag='N') c on c.rate_id=a.rateid 
                        left outer join mmkt_ccy_curve d on d.curve_id=a.curveid
                    where 1=1
                        and a.tdate = '{self.close_date}'
                        and a.curveid = '{self.build_curve_id_curve_id[self.build_curve_id]}'
                '''
            df = read_sql(query, server.conn)
            df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(cache)

        return df

    def get_mmkt_rate_instrument(self):

        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(self.close_date) + "," + str(self.build_curve_id)

        cache = server.redis_client.get(output_id)
        if cache is None:
            query = f'''
                    select
                    a.curve_id as curve_id, 
                    a.rate_id as rate_id, 
                    nvl(a.tenor_name,'N/A') as tenor_nm,
                    nvl(c.day_cnt_basis,1) as dcb, 
                    nvl(c.roll_conv,2) as roll_conv,  
                    a.mid as rate,
                    nvl(c.reset_lag,0) as reset_lag,
                    nvl(fic_numeric_pack.tenortolen(a.tenor_name),0) as rate_len,
                    nvl(d.fixed_freq,0) as fixed_freq,
                    a.ccy as ccy,
                    a.ccy2 as ccy2,
                    a.rate_type as rate_type, 
                    d.pay_lag as paylag
                    from 
                        mmkt_rate a
                        left outer join (select * from mmkt_curve_member where use_flag='Y' or use_flag='N') c on c.rate_id=a.rate_id 
                        left outer join mmkt_ccy_curve d on d.curve_id=a.curve_id
                    where 1=1
                        and a.tdate = '{self.close_date}'
                        and a.curve_id = '{self.build_curve_id_curve_id[self.build_curve_id]}'
                '''
            df = read_sql(query, server.conn)
            df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(cache)

        return df

    def set_instruments(self, is_delta=False):
        # 1. rate_id 출력

        df_0 = easily_used.get_build_curve_id(self.build_curve_id)
        print(self.build_curve_id)
        # 2. rate 및 reset_flag 칼럼 머지용
        if self.build_curve_id in ['KRW_SWAP_CD3M', 'USD_SWAP_SOFR', 'KRWUSD_CCS_3L_SOFR', 'EUR_SWAP_ESTR']:
            self.build_curve_id_curve_id = {
                "KRW_SWAP_CD3M": "KRWQ3L"
                , "USD_SWAP_SOFR": "USDASFR"
                , "EUR_SWAP_ESTR": "EURASTR"
                , "KRWUSD_CCS_3L_SOFR": "KRWUSD3LSFR"
            }
            df_instruments = self.get_vrate_instrument()
            if len(df_instruments) == 0:
                df_instruments = self.get_mmkt_rate_instrument()
            df_instruments.loc[df_instruments["rate_id"] == "KRWQ3L30M", "reset_lag"] = 1

            # merge
            df_instruments = pd.merge(left=df_instruments, right=df_0[["rate_id", "build_curve_type"]], on="rate_id",
                                      how="left")

        else:
            q_ = []
            for i, rows in df_0.iterrows():
                df_mmkt_instrument = self.get_mmkt_instrument(rows["rate_type"])
                # 2-1. instrument 타입이 CCS SPREAD인 경우 (참조하는 테이블이 다름)
                if rows["rate_type"] == "CCSSPRDSFR":
                    df = df_mmkt_instrument[(df_mmkt_instrument["ccy"] == rows["ccy"])
                                            & (df_mmkt_instrument["ccy2"] == rows["ccy2"])
                                            & (df_mmkt_instrument["rate_id"] == rows["rate_id"])
                                            ]
                    q_.append(df)

                # 2-2. instrument 타입이 CCS SPREAD 타입이 아닌 경우
                else:
                    df = df_mmkt_instrument[(df_mmkt_instrument["ccy"] == rows["ccy"])
                                            & (df_mmkt_instrument["ccy2"] == rows["ccy2"])
                                            & (df_mmkt_instrument["rate_type"] == rows["rate_type"])
                                            & (df_mmkt_instrument["rate_id"] == rows["rate_id"])
                                            ]
                    q_.append(df)

            df_1 = pd.concat(q_)
            df_1.columns = list(map(lambda x: x.lower(), df_1.columns))  # 칼럼명 소문자 변환
            df_1 = df_1[df_1.columns[:-3]]

            # 2. rate 및 reset_flag 칼럼 머지용
            query = f'''select curve_id, rate_id from mmkt_curve_member
                    '''
            df_2 = read_sql(query, server.conn)
            df_2.columns = list(map(lambda x: x.lower(), df_2.columns))  # 칼럼명 소문자 변환
            df_2 = df_2.drop_duplicates(["curve_id", "rate_id"])

            # 3. merge
            df_instruments = reduce(lambda left, right: pd.merge(left=left, right=right, on="rate_id", how="left"), [df_0, df_1, df_2])

        if self.build_curve_id == "USD_SWAP_SOFR":
            df_instruments = df_instruments[~(df_instruments["tenor_nm"].str.contains("N"))]
            df_instruments = df_instruments[~(df_instruments["tenor_nm"].str.contains("W"))]
            df_instruments = df_instruments[~(df_instruments["tenor_nm"].isin(["4M", "5M", "7M", "8M", "10M", "11M"]))]
            # df_instruments = df_instruments[~(df_instruments["tenor_nm"].isin(["1M", "2M"]))]
        elif self.build_curve_id == "KRWUSD_CCS_3F_SOFR":
            df_instruments = df_instruments[
                ~(df_instruments["tenor_nm"].isin(["TN", "2W", "3W", "4M", "5M", "7M", "8M", "10M", "11M"]))]

        # 간혹. mmkt_rate에 특정 데이터가 부재한 경우가 있음.
        df_instruments = df_instruments[~df_instruments["rate"].isna()]

        # Theta 조정
        #  . instrument rate 를 불러온 이후, 기준일(close_date) 시점 변경
        ccy = df_instruments.iloc[0]["ccy"]
        date_cls = easily_used.get_date_cls("KRW")

        self.close_date = date_cls.day_add(pd.to_datetime(self.close_date), self.day_add, 1).strftime("%Y%m%d")

        # 4. start_date , end_date 칼럼 생성
        df_instruments["reset_lag"] = df_instruments["reset_lag"].astype("int32")

        df_instruments["start_date"] = df_instruments["reset_lag"].apply(
            lambda x: self.get_effective_date(pd.to_datetime(self.close_date), x))

        def f(x):
            return self.all_date_cls.tenor_add(x["start_date"], x["tenor_nm"], x["roll_conv"])
        df_instruments["end_date"] = df_instruments.apply(f, axis=1)

        dcb = 2 if df_instruments.iloc[0]["ccy2"] == "KRW" else df_instruments["dcb"].values[0] # 상품 평가 시 dcb=2가 가장 오차가 적음..

        df_instruments["start_date_cvg"] = df_instruments["start_date"].apply(
            lambda x: FicNumericPack().getcvg(pd.to_datetime(self.close_date), x, dcb=dcb))
        df_instruments["end_date_cvg"] = df_instruments["end_date"].apply(
            lambda x: FicNumericPack().getcvg(pd.to_datetime(self.close_date), x, dcb=dcb))

        # "ON" 에 해당되는 start_date이 close_date와 다른 경우 해당 instrument 행은 제거한다.
        if "ON" in df_instruments["tenor_nm"].to_list():
            start_date = df_instruments.loc[df_instruments["tenor_nm"] == "ON", "start_date"].values[0]
            if start_date != pd.to_datetime(self.close_date):
                df_instruments = df_instruments[~(df_instruments["tenor_nm"] == "ON")]

        df_instruments = df_instruments.sort_values("rate_len").reset_index(drop=True)

        # DELTA 연산용 instrument 세팅
        if is_delta:

            ccy = df_instruments["ccy2"].values[0]
            start_date = df_instruments.loc[df_instruments["rate_len"] >= 3, "start_date"].values[0]

            # tenor 추가
            df_delta_tenor, list_delta_tenor = self.get_delta_tenor(ccy, df_instruments)
            df_instruments = pd.concat([df_instruments, df_delta_tenor])
            df_instruments = df_instruments.sort_values(["rate_len", "start_date"])
            df_instruments = df_instruments.drop_duplicates("rate_len")
            df_instruments = df_instruments.fillna(method="ffill")
            df_instruments = df_instruments[df_instruments["rate_len"].isin(list_delta_tenor)].reset_index(drop=True)

            # end_date 생성
            # 통화별 통합 휴일
            ccy_0 = df_instruments.loc[0, "ccy"]
            ccy_1 = df_instruments.loc[0, "ccy2"]

            date_cls = easily_used.get_date_cls(ccy_0, ccy_1)

            df_instruments.loc[df_instruments["rate_len"] >= 1, "end_date"] = [date_cls.month_add(rows["start_date"], rows["rate_len"], rows["roll_conv"]) for _, rows in df_instruments.loc[df_instruments["rate_len"] >= 1].iterrows()]

            df_instruments["paylag"] = df_instruments["paylag"].fillna(0)
            df_instruments[["paylag", "dcb", "roll_conv", "reset_lag", "fixed_freq"]] = df_instruments[
                ["paylag", "dcb", "roll_conv", "reset_lag", "fixed_freq"]].astype("int")
            self.df_instruments = df_instruments

        else:
            df_instruments["paylag"] = df_instruments["paylag"].fillna(0)
            df_instruments[["paylag", "dcb", "roll_conv", "reset_lag", "fixed_freq"]] = df_instruments[
                ["paylag", "dcb", "roll_conv", "reset_lag", "fixed_freq"]].astype("int")
            self.df_instruments = df_instruments

    def shift_instruments(self, df_instruments, rate_len=None, shift=0):
        """
        shift 적용 instruments
        :param df_instruments:
        :param rate_len: Shift 대상 rate_id
        :param shift: Shift 값 (bp)
        :return: shift 적용 df_instruments
        """

        shift = shift * 0.0001

        if rate_len == "ALL":
            df_instruments["rate"] += shift
        elif rate_len is None:
            pass
        else:
            if rate_len not in df_instruments["rate_len"].to_list():
                # raise Exception("[Error] {} not in instruments".format(rate_len))
                pass # 해당되는 tenor가 없는 경우 변경 x
            else:
                df_instruments.loc[df_instruments["rate_len"] == rate_len, "rate"] += shift

        return df_instruments

    @abstractmethod
    def set_cfwd(self):
        """
        cfwd 연산
        """
        pass

    def get_dcf(self, t_date, dcb=2, t_cvg=-1):

        """
        T1 시점에 대한 DCF 값 반환
         . 기준일(t_date) 를 받아서 close_date 와 일자 구간을 연산
         . 앞서 미리 연산된 cvg를 받아서 바로 처리하는 로직도 가능

        :param t_date: T1 시점
        :param  dcb: Day Count Convention
        :param t_cvg: 할인 일자 구간
        :return: DCF(T1)
        """
        dcf = self.calculate_dcf(self.df_cfwd, t_date=t_date, dcb=dcb, t_cvg=t_cvg)  # cfwd 에 대한 dcf 데이터 반환

        return dcf

    def get_zrate(self, t_date):
        """
        Define zero_rate: dcf = exp(-t * zero_rate)
        zero_rate = -ln(dcf) / t

        :param t_date: T1 time
        :return: zero_rate(T1)
        """

        dcf = self.calculate_dcf(self.df_cfwd, t_date = t_date, dcb = 1)
        t = FicNumericPack().getcvg(pd.to_datetime(self.close_date), t_date, 1)
        zrate = -np.log(dcf) / t
        return zrate

    def calculate_dcf(self, df_cfwd, t_date=-1, t_cvg=-1, dcb=2):

        """
        타겟 시점(t_date)에 해당하는 dcf 연산
        :param t_cvg:
        :param df_cfwd:
        :param t_date: 타겟 시점(T)
        :return: dcf
        """

        if t_cvg != -1:
            t_cvg = t_cvg
        elif (t_cvg == -1) & (t_date != -1):
            t_cvg = FicNumericPack().getcvg(pd.to_datetime(self.close_date), t_date, dcb)  # 타겟 cvg
        elif t_cvg == 0:
            return 1
        elif (t_cvg == -1) & (t_date == -1):
            raise ValueError
        else:
            raise ValueError

        # 타겟 시점이 cfwd 범위를 넘어가는 경우, 범위를 타겟 시점으로 변환
        if len(df_cfwd) == 0:
            pass
        else:
            if t_cvg > np.max(df_cfwd["cvg"].values):
                df_cfwd.loc[df_cfwd.index[-1], "cvg"] = t_cvg

        x_cfwd = df_cfwd["cvg"].to_list()  # cfwd x축 (시계열)
        y_cfwd = df_cfwd["cfwd"].to_list()  # cfwd y축 (cfwd 값)

        # 1. t_cvg 시점 까지 각 시점 데이터 필터링
        x_cfwd = np.array(x_cfwd)
        x_cfwd = list(x_cfwd[x_cfwd <= t_cvg])

        # 2. 마지막 시점을 t_cvg 값으로 세팅
        x_cfwd[:0] = [0]
        if x_cfwd[-1] < t_cvg:
            x_cfwd.append(t_cvg)
        x_cfwd = np.array(x_cfwd)

        # 3. 각 구간별 cvg 리스트 생성
        list_cvg = x_cfwd[1:] - x_cfwd[:-1]
        list_cvg = np.array(list_cvg)

        # 4. 각 구간에 대응되는 cfwd 리스트 생성
        list_cfwd = y_cfwd[:len(list_cvg)]
        list_cfwd = np.array(list_cfwd)

        # dcf 연산
        dcf = np.exp((-1) * (np.sum(list_cvg * list_cfwd)))

        return dcf

    def pv_fix(self, swap_sch, df_cfwd, coupon_rate, r_cfwd, is_ccs=False, is_target=True):
        '''
        고정 현금흐름 현가 계산
        :param swap_sch: 스왑 스케줄 클래스
        :param df_cfwd: [cvg, cfwd] dataframe
        :param coupon_rate: 쿠폰 금리
        :param pay_date_cvg: r_cfwd가 적용되는 cvg 값
        :param r_cfwd: 해(cfwd)
        :return: 고정 현금흐름 현가
        '''

        # 해 찾기의 타겟이 되는 현금흐름과 동일한가
        if is_target:
            df_cfwd = pd.concat([df_cfwd, pd.DataFrame([{"cvg": swap_sch.list_swp_pay[-1], "cfwd": r_cfwd}])], ignore_index=True)
        else:
            pass

        pv = 0
        list_swp_pay = swap_sch.list_swp_pay
        for i, t_cvg in enumerate(list_swp_pay):
            dcf = self.calculate_dcf(df_cfwd, t_cvg=t_cvg)
            pv += swap_sch.list_swp_cvg[i] * coupon_rate * dcf

        pv = pv + dcf if is_ccs else pv

        return pv

    def pv_float(self, swap_sch, df_cfwd, r_cfwd, df_instrumets_cfwd=None, is_ccs=False, is_target=True, basis=0):
        """
        변동 현금흐름 현가 계산
        :param swap_sch: 스왑 스케줄 클래스
        :param df_cfwd: [cvg, cfwd] dataframe
        :param pay_date_cvg: r_cfwd가 적용되는 cvg 값
        :param r_cfwd: 해(cfwd)
        :return: 변동 현금흐름 현가
        """

        # 해 찾기의 타겟이 되는 현금흐름과 동일한가
        if is_target:
            df_cfwd = pd.concat([df_cfwd, pd.DataFrame([{"cvg": swap_sch.list_swp_pay[-1], "cfwd": r_cfwd}])],
                                ignore_index=True)
        else:
            pass

        # CCS 인 경우를 위함
        if df_instrumets_cfwd is None:
            df_instrumets_cfwd = df_cfwd

        # pay-end 스케줄이 다른 경우
        is_same = True
        for i, pay_date in enumerate(swap_sch.list_pay_date):
            if pay_date != swap_sch.list_end_date[i]:
                is_same = False
                break

        if is_same:
            dcf_float_0 = np.exp((-1) * (df_cfwd["cfwd"].values[0] * swap_sch.list_swp_start[0]))
            dcf_float_n = self.calculate_dcf(df_cfwd, t_cvg=swap_sch.list_swp_pay[-1])
            pv = dcf_float_0 - dcf_float_n
        else:
            pv = 0
            list_swp_pay = swap_sch.list_swp_pay
            list_swp_start = swap_sch.list_swp_start
            list_swp_end = swap_sch.list_swp_end
            list_swp_cvg = swap_sch.list_swp_cvg

            for t0, t1, p1, cvg in zip(list_swp_start, list_swp_end, list_swp_pay, list_swp_cvg):

                dcf_t0 = self.calculate_dcf(df_instrumets_cfwd, t_cvg=t0)
                dcf_t1 = self.calculate_dcf(df_instrumets_cfwd, t_cvg=t1)
                dcf_p1 = self.calculate_dcf(df_cfwd, t_cvg=p1)

                # cvg = t1 - t0
                r = (dcf_t0 / dcf_t1 - 1) / cvg + basis

                pv += r * cvg * dcf_p1

            # ccs 인 경우, notional 현금 흐름은 end_date에 맞춘다.
            dcf_notional = self.calculate_dcf(df_cfwd, t_cvg=t1)
            pv = pv + dcf_notional if is_ccs else pv

        return pv

    def get_flt_rate(self, start_date, end_date, dcb=1):

        dcf_t0 = self.get_dcf(t_date=pd.to_datetime(start_date))
        dcf_t1 = self.get_dcf(t_date=pd.to_datetime(end_date))

        cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)

        flt_rate = (dcf_t0 / dcf_t1 - 1) / cvg

        return flt_rate

    def get_fwd_lib(self, fixing_date, tenor, dcb=1):
        date_cls = easily_used.get_date_cls(self.base_ccy, self.base_ccy)
        start_date = date_cls.day_add(pd.to_datetime(fixing_date), 1, 1)
        end_date = self.c_m_date_handler.tenor_add(start_date, tenor)

        dcf_t0 = self.get_dcf(t_date=start_date)
        dcf_t1 = self.get_dcf(t_date=pd.to_datetime(end_date))

        cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)

        flt_rate = (dcf_t0 / dcf_t1 - 1) / cvg

        return flt_rate

    @abstractmethod
    def get_effective_date(self, trade_date, reset_leg):
        pass

class IrsCurve(Curve):

    def __init__(self, build_curve_id, close_date, shift_tenor_len=None, shift=0, is_delta=False, day_add=0,
                 base_ccy="krw", curve_ccy='KRW', is_parent_class=False):

        super().__init__(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta,
                         day_add=day_add, base_ccy=base_ccy, curve_ccy=curve_ccy)

        if is_parent_class:
            pass
        else:
            # instrument 초기화
            self.set_instruments(self.is_delta)
            self.df_instruments = self.shift_instruments(self.df_instruments, shift_tenor_len, shift)

            # cfwd 초기화
            self.set_cfwd()

    def bootstrap(self, swap_sch, df_cfwd, coupon_rate):

        def __parity(fwd_rate):

            return self.pv_fix(swap_sch, df_cfwd, coupon_rate, fwd_rate) - self.pv_float(swap_sch, df_cfwd, fwd_rate)

        r_cfwd = newton(__parity, x0=coupon_rate)

        return r_cfwd

    def set_cfwd(self):
        """
        Continuous Forward Rate 생성
        :param rate_len: Tenor 기간
        :param shift: shift 숫자
        :param std_ccy: shift 기준 통화
        :param is_init: 초기화 여부
        :return:
        """

        df_cfwd = pd.DataFrame(columns=["cvg", "cfwd"])
        df_instruments = self.df_instruments

        # 통화별 통합 휴일
        ccy_0 = df_instruments.loc[0, "ccy"]
        date_cls = easily_used.get_date_cls(ccy_0)

        cvg, cfwd = 0, 0  # 임시
        for i, rows in df_instruments.iterrows():

            rate_type = rows["rate_type"]

            if (i == 0) and (rate_type == "LIBOR"):
                # VBA 로직과는 다르게 현시점->eff_date 사이의 구간은 eff_date<->end_date의 cfwd와 동일하게 가져간다.
                # 실제로 VBA의 로직 또한 같은 값을 가지는 결과가 나와야 하지만, 미세하게 다른 값이 들어 가는 이유는 오차 범위로 해석됨.

                cvg = FicNumericPack().getcvg(rows["start_date"], rows["end_date"], dcb=1)
                dcf = 1 / (1 + rows["rate"] * cvg)

                cvg = rows["end_date_cvg"] - rows["start_date_cvg"]
                cfwd = (-1) * np.log(dcf) / cvg
                cvg = rows["end_date_cvg"]

            elif rate_type == "IRS":
                swap_sch = CpnSchedule()
                swap_sch.schedule_ini(date_cls)
                swap_sch.let_swp_convention(dcb=rows["dcb"], rollconv=rows["roll_conv"], resetlag=rows["reset_lag"] ,paylag=rows["paylag"])
                swap_sch.let_swp_freq(rows["fixed_freq"])
                swap_sch.let_rate_convention(rows["dcb"], rows["roll_conv"], rows["reset_lag"])

                if (rows["rate_id"][-1] == "N") or (rows["rate_id"][-1] == "D") or (rows["rate_id"][-1] == "W"):
                    swap_sch.get_swp_schedule(pd.to_datetime(self.close_date), rows["start_date"], rows["end_date"],
                                              rows["fixed_freq"])
                else:
                    swap_sch.get_swp_schedule_bylen(pd.to_datetime(self.close_date), rows["start_date"], rows["rate_len"], rows["fixed_freq"])

                cfwd = self.bootstrap(swap_sch, df_cfwd, rows["rate"])
                cvg = swap_sch.list_swp_pay[-1]

            # save
            df_cfwd.loc[i, "cvg"] = cvg
            df_cfwd.loc[i, "cfwd"] = cfwd

        self.df_cfwd = df_cfwd

    def get_effective_date(self, trade_date, reset_leg):
        """
        IRS 는 기준 통화 하나만 휴일을 고려하는 형식으로 진행한다.

        :param trade_date:
        :param reset_leg:
        :return:
        """
        df_0 = easily_used.get_build_curve_id(self.build_curve_id)
        swap_ccy = df_0.iloc[0]['ccy']

        date_cls = easily_used.get_date_cls(swap_ccy, swap_ccy)
        return date_cls.day_add(trade_date, reset_leg, 1)

    def get_par_swap(self, trade_date, mty_date, freq):

        swap_sch_0 = CpnSchedule()
        swap_sch_0.schedule_ini(self.all_date_cls)
        reset_lag = self.df_instruments['reset_lag'].values[0]
        swap_sch_0.let_swp_convention(dcb=self.df_instruments['dcb'].values[0], resetlag=reset_lag,paylag=self.df_instruments['paylag'].values[0])

        swap_sch_0.let_swp_freq(freq)

        effective_date = trade_date

        # effective_date 역전 현상 처리
        if self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, reset_lag) >= pd.to_datetime(mty_date):
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(self.close_date), swap_sch_0.swp_reset_lag, reset_lag),
                                          self.all_date_cls.day_add(pd.to_datetime(mty_date), swap_sch_0.swp_reset_lag, reset_lag),freq)

        else:
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, reset_lag),
                                          pd.to_datetime(mty_date),freq)

        pv01_fix = 0
        for cvg, paydate in zip(swap_sch_0.list_swp_cvg, swap_sch_0.list_pay_date):
            pv01_fix += self.get_dcf(pd.to_datetime(paydate)) * cvg

        pv_float = 0
        for cvg, paydate, start_date, end_date in zip(swap_sch_0.list_swp_cvg, swap_sch_0.list_pay_date, swap_sch_0.list_swp_start_date, swap_sch_0.list_swp_end_date):
            pv_float += self.get_dcf(pd.to_datetime(paydate)) * cvg * self.get_flt_rate(start_date, end_date, self.df_instruments['dcb'].values[0])

        return pv_float / pv01_fix

    def get_par_swap_by_tenor(self, trade_date, tenor, freq, conv = 2):

        month = easily_used.tenor_to_month(tenor)
        effectiv_date = self.all_date_cls.day_add(pd.to_datetime(trade_date), 1, 1)
        mty_date = self.all_date_cls.month_add(pd.to_datetime(effectiv_date), month, conv)
        return self.get_par_swap(trade_date, mty_date, freq)

class CcsCurve(Curve):

    def __init__(self, build_curve_id, close_date, std_ccy="KRWUSD", shift_tenor_len=None, shift=0, is_delta=False, day_add=0, base_ccy='krw', curve_ccy="KRW"):

        super().__init__(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta, day_add=day_add, base_ccy=base_ccy, curve_ccy=curve_ccy)

        self.ccy_build_curve_id = build_curve_id_config.get(build_curve_id)
        if self.ccy_build_curve_id == None:
            print(f'error) {build_curve_id} build curve id is not match with config')
#        self.ccy_build_curve_id = {
#            "KRW": "KRW_SWAP_CD3M"
#            , "USD": "USD_SWAP_SOFR"
#            , "KRWUSD": "KRWUSD_CCS_3F_SOFR"
#        }

        # shift 기준 통화
        self.df_cfwd = None
        self.std_ccy = std_ccy

        # instrument 초기화
        self.set_instruments(self.is_delta)

        # 통화별 통합 휴일
        ccy_0 = self.df_instruments.loc[0, "ccy"]
        ccy_1 = self.df_instruments.loc[0, "ccy2"]

        self.std_ccy = ccy_0 + ccy_1
        # crs instrument 가 shift 기준인 경우 shift
        self.df_instruments = self.shift_instruments(
            self.df_instruments, shift_tenor_len, shift) if std_ccy == ccy_0 + ccy_1 else self.df_instruments

        # instrument로 사용되는 ccy_0, ccy_1 cfwd
        self.cls_swap_curve_ccy_0 = IrsCurve(self.ccy_build_curve_id[ccy_0], close_date,
                                             shift_tenor_len=shift_tenor_len, shift=shift,
                                             is_delta=is_delta, day_add=day_add) if std_ccy == ccy_0 else IrsCurve(
            self.ccy_build_curve_id[ccy_0], close_date, day_add=day_add)
        self.cls_swap_curve_ccy_1 = IrsCurve(self.ccy_build_curve_id[ccy_1], close_date,
                                             shift_tenor_len=shift_tenor_len, shift=shift,
                                             is_delta=is_delta, day_add=day_add) if std_ccy == ccy_1 else IrsCurve(
            self.ccy_build_curve_id[ccy_1], close_date, day_add=day_add)
        if build_curve_id not in ['KRWUSD_CCS_3L_SOFR', 'KRWUSD_CCS_3F_SOFR']:
            self.cls_swap_curve_ccy_11 = CcsCurve(self.ccy_build_curve_id[self.std_ccy], close_date,
                                                 shift_tenor_len=shift_tenor_len, shift=shift,
                                                 is_delta=is_delta, day_add=day_add)
            self.df_instruments_ccy_11_cfwd = self.cls_swap_curve_ccy_11.df_cfwd
        else:
            self.df_instruments_ccy_11_cfwd = None

        self.df_instruments_ccy_0_cfwd = self.cls_swap_curve_ccy_0.df_cfwd
        self.df_instruments_ccy_1_cfwd = self.cls_swap_curve_ccy_1.df_cfwd


        # cfwd 초기화
        self.set_cfwd()

    def irs_cfwd(self, ccy, shift_tenor_len=None, shift=0, is_delta=False, day_add=0):

        if ccy == "KRW":
            cls_curve = IrsCurve("KRW_SWAP_CD3M", self.close_date, is_delta=is_delta, day_add=day_add,
                                 shift_tenor_len=shift_tenor_len, shift=shift)
        elif ccy == "USD":
            cls_curve = IrsCurve("USD_SWAP_SOFR", self.close_date, is_delta=is_delta, day_add=day_add,
                                 shift_tenor_len=shift_tenor_len, shift=shift)
        else:
            raise

        return cls_curve.df_cfwd

    def bootstrap(self, curve_conv, df_instruments_ccy_0_cfwd, df_instruments_ccy_1_cfwd, df_cfwd,
                  swap_sch_0, swap_sch_1, coupon_rate):
        """
        개선된 Newton-Raphson 방식 적용
        """

        def get_pv(rateid, swap_sch, r, df_instrument_cfwd, is_target, df_fwd_curve=None):
            if rateid == "FIXED":
                return self.pv_fix(swap_sch, df_instrument_cfwd, coupon_rate, r, is_ccs=True, is_target=is_target)
            else:
                return self.pv_float(
                    swap_sch,
                    df_cfwd if is_target else df_instrument_cfwd,
                    r,
                    df_instrumets_cfwd=df_fwd_curve,
                    is_ccs=True,
                    is_target=is_target,
                    basis=coupon_rate if not is_target else 0
                )

        # 1. 초기 cfwd 값
        if len(df_instruments_ccy_1_cfwd[df_instruments_ccy_1_cfwd["cvg"] <= swap_sch_1.list_swp_pay[-1]]) > 0:
            r_cfwd_init = \
            df_instruments_ccy_1_cfwd[df_instruments_ccy_1_cfwd["cvg"] <= swap_sch_1.list_swp_pay[-1]]["cfwd"].values[0]
        else:
            r_cfwd_init = df_instruments_ccy_1_cfwd["cfwd"].values[0]

        # 사전 준비
        dict_target = build_ccs_curve_target.get(self.build_curve_id)
        df_curve_ccy_0 = dict_target.get(curve_conv['ccy']) if dict_target else None

        # 2. newton 방식 적용
        def objective_function(r):
            if df_curve_ccy_0 is None:
                pv_ccy_0 = get_pv(curve_conv["rateid2"], swap_sch_1, r, self.df_instruments_ccy_11_cfwd, False,
                                  df_instruments_ccy_1_cfwd)
                pv_ccy_1 = get_pv(curve_conv["rateid1"], swap_sch_0, r, None, True, df_instruments_ccy_0_cfwd)
            else:
                pv_ccy_0 = get_pv(curve_conv["rateid1"], swap_sch_0, r, df_instruments_ccy_0_cfwd, False,
                                  df_instruments_ccy_0_cfwd)
                pv_ccy_1 = get_pv(curve_conv["rateid2"], swap_sch_1, r, df_instruments_ccy_1_cfwd, True,
                                  df_instruments_ccy_1_cfwd)
            return pv_ccy_0 - pv_ccy_1

        r_cfwd = newton(func=objective_function, x0=r_cfwd_init, tol=1e-15, maxiter=100)

        return r_cfwd

    def set_cfwd(self):

        df_cfwd = pd.DataFrame(columns=["cvg", "cfwd"])
        df_instruments = self.df_instruments.sort_values(["rate_len", "tenor_nm"]).drop_duplicates(
            ["rate_len", "tenor_nm"], keep="first")

        # instrument_cfwd 로드
        df_instruments_ccy_0_cfwd = self.df_instruments_ccy_0_cfwd
        df_instruments_ccy_1_cfwd = self.df_instruments_ccy_1_cfwd

        # 통화별 통합 휴일
        ccy_0 = df_instruments.loc[0, "ccy"]
        ccy_1 = df_instruments.loc[0, "ccy2"]

        date_cls = easily_used.get_date_cls(ccy_0, ccy_1)

        # cfwd 생성
        cvg, cfwd = 0, 0  # 임시
        for i, rows in df_instruments.iterrows():

            rate_type = rows["rate_type"]

            # 1.Instrument 가 FX 마진인 경우
            # USD PV 값에서 0.25 bp 가량의 오차가 발생하는 중
            if rate_type == "XCCY":
                date_cls_temp = easily_used.get_date_cls("KRW")
                close_date_temp = date_cls_temp.day_add(pd.to_datetime(self.close_date), (-1) * self.day_add,
                                                        1).strftime("%Y%m%d")

                if rows["tenor_nm"] in ["ON", "TN"]:
                    f0 = market_data.get_rate(close_date_temp, ccy_0 + ccy_1, tenor_nm=rows["tenor_nm"])  # 현시점 환율
                else:
                    f0 = market_data.get_rate(close_date_temp, ccy_0 + ccy_1)  # 스팟 환율

                if ccy_0 == 'KRW':

                    start_date_cvg = FicNumericPack().getcvg(self.close_date, rows["start_date"], dcb=2)
                    end_date_cvg = FicNumericPack().getcvg(self.close_date, rows["end_date"], dcb=2)

                    cvg_ex = start_date_cvg if i == 0 else df_cfwd.iloc[-1]["cvg"]

                    dcf_ccy0_start = self.calculate_dcf(df_instruments_ccy_0_cfwd, t_cvg=start_date_cvg)
                    dcf_ccy0_end = self.calculate_dcf(df_instruments_ccy_0_cfwd, t_cvg=end_date_cvg)

                    dcf_ccy1_start = self.calculate_dcf(df_cfwd, t_cvg=start_date_cvg)
                    # dcf_ccy1_start = 0 if i == 0 else self.calculate_dcf(df_cfwd, t_cvg=rows["start_date_cvg"])
                    dcf_ccy1_ex = 1 if i == 0 else self.calculate_dcf(df_cfwd, t_cvg=cvg_ex)

                    fwd_dcf_ccy0 = dcf_ccy0_end / dcf_ccy0_start
                    dcf_ccy1 = ((f0 + rows["rate"]) / f0 * fwd_dcf_ccy0) * dcf_ccy1_start
                    cfwd = np.log(dcf_ccy1_ex / dcf_ccy1) / (end_date_cvg - cvg_ex)
                    cvg = end_date_cvg
                else:

                    start_date_cvg = FicNumericPack().getcvg(self.close_date, rows["start_date"], dcb=2)
                    end_date_cvg = FicNumericPack().getcvg(self.close_date, rows["end_date"], dcb=2)

                    cvg_ex = start_date_cvg if i == 0 else df_cfwd.iloc[-1]["cvg"]

                    dcf_ccy1_start = self.calculate_dcf(self.df_instruments_ccy_11_cfwd, t_cvg=start_date_cvg)
                    dcf_ccy1_end = self.calculate_dcf(self.df_instruments_ccy_11_cfwd, t_cvg=end_date_cvg)

                    dcf_ccy0_start = self.calculate_dcf(df_cfwd, t_cvg=start_date_cvg)
                    # dcf_ccy1_start = 0 if i == 0 else self.calculate_dcf(df_cfwd, t_cvg=rows["start_date_cvg"])
                    dcf_ccy0_ex = 1 if i == 0 else self.calculate_dcf(df_cfwd, t_cvg=cvg_ex)

                    fwd_dcf_ccy1 = dcf_ccy1_end / dcf_ccy1_start
                    dcf_ccy0 = (f0/(f0 + rows["rate"]) * fwd_dcf_ccy1) * dcf_ccy0_start
                    cfwd = np.log(dcf_ccy0_ex / dcf_ccy0) / (end_date_cvg - cvg_ex)
                    cvg = end_date_cvg

            # 2. Instrument 가 고정금리인 경우
            elif rate_type == "CCBS":
                curve_conv = pd.DataFrame()
                if rows["build_curve_type"] == "CCBS":
                    curve_conv = CurveBuilding().get_ccs_conv(rows["curve_id"])
                elif rows["build_curve_type"] == "CRS":
                    curve_conv = CurveBuilding().get_crs_conv(rows["curve_id"])
                curve_conv.columns = list(map(lambda x: x.lower(), curve_conv.columns))  # 칼럼명 소문자 변환
                curve_conv = curve_conv.loc[0]

                # 1. ccy0 swap_sch 생성
                swap_sch_0 = CpnSchedule()
                swap_sch_0.schedule_ini(date_cls)
                swap_sch_0.let_swp_convention(dcb=curve_conv["dcb1"], rollconv=curve_conv["rollconv1"], resetlag=curve_conv["resetlag1"],
                                            paylag=2)
                swap_sch_0.let_swp_freq(curve_conv["freq1"])

                # 2. ccy1 swap_sch 생성
                swap_sch_1 = CpnSchedule()
                swap_sch_1.schedule_ini(date_cls)
                swap_sch_1.let_swp_convention(dcb=curve_conv["dcb2"], rollconv=curve_conv["rollconv2"], resetlag=curve_conv["resetlag2"],
                                              paylag=2)
                swap_sch_1.let_swp_freq(curve_conv["freq2"])

                swap_sch_0.get_swp_schedule_bylen(pd.to_datetime(self.close_date), rows["start_date"],
                                                  rows["rate_len"], swap_sch_0.swp_freq)
                swap_sch_1.get_swp_schedule_bylen(pd.to_datetime(self.close_date), rows["start_date"],
                                                  rows["rate_len"], swap_sch_1.swp_freq)

                cfwd = self.bootstrap(curve_conv, df_instruments_ccy_0_cfwd, df_instruments_ccy_1_cfwd, df_cfwd, swap_sch_0, swap_sch_1, rows["rate"])
                cvg = swap_sch_1.list_swp_pay[-1]

            # 3. Instrument 가 CCS SPREAD 인 경우
            elif rate_type in ["CCSSPRDSFR", "CCSSPREAD", "CCSSPRDCRS"]:

                curve_conv = pd.DataFrame()
                if rows["build_curve_type"] == "CCBS":
                    curve_conv = CurveBuilding().get_ccs_conv(rows["curve_id"])
                elif rows["build_curve_type"] == "CRS":
                    curve_conv = CurveBuilding().get_crs_conv(rows["curve_id"])
                curve_conv.columns = list(map(lambda x: x.lower(), curve_conv.columns))  # 칼럼명 소문자 변환
                curve_conv = curve_conv.loc[0]

                # 1. ccy0 swap_sch 생성
                swap_sch_0 = CpnSchedule()
                swap_sch_0.schedule_ini(date_cls)
                swap_sch_0.let_swp_convention(dcb=curve_conv["dcb1"], rollconv=curve_conv["rollconv1"],
                                              resetlag=curve_conv["resetlag1"],
                                              paylag=2)
                swap_sch_0.let_swp_freq(curve_conv["freq1"])

                # 2. ccy1 swap_sch 생성
                swap_sch_1 = CpnSchedule()
                swap_sch_1.schedule_ini(date_cls)
                swap_sch_1.let_swp_convention(dcb=curve_conv["dcb2"], rollconv=curve_conv["rollconv2"],
                                              resetlag=curve_conv["resetlag2"],
                                              paylag=2)
                swap_sch_1.let_swp_freq(curve_conv["freq2"])

                swap_sch_0.get_swp_schedule_bylen(pd.to_datetime(self.close_date), rows["start_date"],
                                                  rows["rate_len"], swap_sch_0.swp_freq)
                swap_sch_1.get_swp_schedule_bylen(pd.to_datetime(self.close_date), rows["start_date"],
                                                  rows["rate_len"], swap_sch_1.swp_freq)

                cfwd = self.bootstrap(curve_conv, df_instruments_ccy_0_cfwd, df_instruments_ccy_1_cfwd, df_cfwd,
                                           swap_sch_0, swap_sch_1, rows["rate"])
                cvg = swap_sch_1.list_swp_pay[-1]

            # save
            df_cfwd.loc[i, "cvg"] = cvg
            df_cfwd.loc[i, "cfwd"] = cfwd

        # 1W 이하의 cfwd 제거
        df_cfwd = df_cfwd[df_cfwd["cvg"] > 0.02].reset_index(drop=True)

        self.df_cfwd = df_cfwd

    def get_effective_date(self, trade_date, reset_leg):
        df_0 = easily_used.get_build_curve_id(self.build_curve_id)
        on_shr_ccy, off_shr_ccy = df_0.iloc[0]['ccy'], df_0.iloc[0]['ccy2']

        date_cls_on = easily_used.get_date_cls(on_shr_ccy)
        date_cls_all = easily_used.get_date_cls(on_shr_ccy, off_shr_ccy)

        eff_date = date_cls_on.day_add(trade_date, reset_leg, 1)

        if not date_cls_all.is_good_day(eff_date):
            eff_date = date_cls_all.day_add(eff_date, 1, 2)

        return eff_date


class SectorCurve(IrsCurve):

    def __init__(self, build_curve_id, sector_curve_id, close_date, shift_tenor_len=None, shift=0, is_delta=False, day_add=0, base_ccy = "krw", curve_ccy="KRW"):

        super().__init__(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta, day_add=day_add, base_ccy=base_ccy, curve_ccy=curve_ccy, is_parent_class=True)

        self.sector_curve_id = sector_curve_id

        # instrument 세팅
        self.set_instruments(self.is_delta)
        print(self.df_instruments)
        # instrument 변경
        self.trans_setting()

        # shift 적용
        self.df_instruments = self.shift_instruments(self.df_instruments, shift_tenor_len, shift)

        # cfwd 초기화
        self.set_cfwd()

    def trans_setting(self):
        """
        기존 IRS instrument -> Sector rate instrument 로 변경
        :return:
        """

        df_instruments = self.df_instruments.copy()

        df_curve_mmkt = easily_used.get_fic_curve_vrate_new(self.close_date).rename(columns={"curveid": "curve_id", "rateid": "rate_id"})
        df_curve_mmkt = df_curve_mmkt[["tdate", "ccy", "curve_id", "tenor_len", "rate"]]

        # instrument 세팅 변경
        ccy = df_instruments["ccy2"].values[0]

        # curve_id 대체
        if self.sector_curve_id in df_curve_mmkt["curve_id"].to_list():
            curve_id = self.sector_curve_id
        else:
            if ccy == "KRW":
                curve_id = "KRWTSY"
            elif ccy == "USD":
                curve_id = "USDTSY"
            else:
                raise

        df_curve_rate = df_curve_mmkt[df_curve_mmkt["curve_id"] == curve_id].copy()
        # 아래 로직 수정하자 ㅠ
        if ccy != 'EUR':
            df_curve_rate = df_curve_rate[df_curve_rate["ccy"] == ccy].copy()
        else:
            df_curve_rate = df_curve_rate.copy()
        df_curve_rate = df_curve_rate[["tenor_len", "rate"]].rename(columns={"tenor_len": "rate_len"})

        df_instruments = pd.merge(left=df_instruments, right=df_curve_rate, on="rate_len", how="left")
        df_instruments = df_instruments[~df_instruments["rate_y"].isna()]
        df_instruments["rate_x"] = df_instruments["rate_y"]
        df_instruments = df_instruments.rename(columns={"rate_x": "rate"})
        df_instruments = df_instruments.drop(columns=["rate_y"])
        df_instruments = df_instruments.reset_index(drop=True)

        self.df_instruments = df_instruments

class KrwTsyCurve(Curve):

    def __init__(self, build_curve_id, close_date, shift_tenor_len=None, shift=0, is_delta=False, day_add=0,
                 base_ccy="krw", curve_ccy='KRW', is_parent_class=False):

        super().__init__(build_curve_id, close_date, shift_tenor_len=shift_tenor_len, shift=shift, is_delta=is_delta,
                         day_add=day_add, base_ccy=base_ccy, curve_ccy=curve_ccy)

        if is_parent_class:
            pass
        else:
            # instrument 초기화
            self.set_instruments(self.is_delta)
            self.df_instruments_curve = self.df_instruments
            self.df_instruments_next_curve = self.df_instruments

            self.df_instruments = self.shift_instruments(self.df_instruments, shift_tenor_len, shift)

            # cfwd 초기화
            self.curve_1 = self.set_cfwd(self.df_instruments[self.df_instruments.curve_building == 'Y'])
            self.curve_2 = self.set_cfwd(self.df_instruments[self.df_instruments.next_curve == 'Y'])

            self.df_adjust_instruments = self.get_adjust_instrument(self.curve_1, self.curve_2)

            self.set_cfwd(self.df_adjust_instruments)
    def get_effective_date(self, trade_date, reset_leg):
        pass

    def get_krwtsy_instrument(self):

        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(self.close_date) + "," + str(self.build_curve_id)

        cache = server.redis_client.get(output_id)
        if cache is None:
            query = f'''
                SELECT INFO.BOND_NAME, INFO.BOND_CODE, INFO.ISSUE_DATE as issue_date, INFO.MTY_DATE as mty_date, 
                       INFO.CPN_RATE, KAP.YTM/100 as ytm, 0 AS SPREAD, KAP.YTM/100 AS ADJ_YLD, NVL(12/CPN_FREQ,0) AS CPN_LEN, KAP.DIRTYPRICE,
                       nvl(std.STANDARD_CURVE,'N') AS CURVE_BUILDING, NVL(std.next_curve, 'N') AS NEXT_CURVE

                FROM FIC_STD_BOND STD

                LEFT OUTER JOIN FIC_BOND_INFO INFO ON STD.BOND_CODE = INFO.BOND_CODE

                LEFT OUTER JOIN 
                    IF_BOND_DATA KAP
                    ON INFO.BOND_CODE = KAP.CODE

                WHERE STD.TDATE = '{self.close_date}'
                    AND KAP.TDATE = '{self.close_date}'
                    AND KAP.DATASOURCE = 'KAP'
                ORDER BY INFO.MTY_DATE
                '''
            df = read_sql(query, server.conn)
            df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(cache)

        return df


    def set_instruments(self, is_delta=False): #여기
        """Override set_instrument method in KrwTsyCurve class"""
        # 1. rate_id 출력
        df_0 = easily_used.get_build_curve_id(self.build_curve_id)

        # 2. rate 및 reset_flag 칼럼 머지용
        df_instruments = self.get_krwtsy_instrument()

        '''' 이거 삭제하기 ytm구할떄 채권 결제일은 그냥 t일
        ccy = df_instruments.iloc[0]["ccy"]
        date_cls = easily_used.get_date_cls("KRW")
        self.close_date = date_cls.day_add(pd.to_datetime(self.close_date), self.day_add, 1).strftime("%Y%m%d")
        '''

        df_instruments["start_date"] = self.close_date

        df_instruments["end_date"] = df_instruments["mty_date"]

        #국채 아래 체크해서 수정하기
        dcb = 5
        df_instruments["dcb"] = dcb
        df_instruments["start_date_cvg"] = df_instruments["start_date"].apply(
            lambda x: FicNumericPack().getcvg(pd.to_datetime(self.close_date), x, dcb=dcb))
        df_instruments["end_date_cvg"] = df_instruments["end_date"].apply(
            lambda x: FicNumericPack().getcvg(pd.to_datetime(self.close_date), x, dcb=dcb))

        df_instruments = df_instruments.sort_values("end_date").reset_index(drop=True)

        self.df_instruments = df_instruments

    def set_cfwd(self, df_instruments):
        """
        Continuous Forward Rate 생성
        :return:
        """

        df_cfwd = pd.DataFrame(columns=["cvg", "cfwd"])

        cvg, cfwd = 0, 0  # 임시
        for i, rows in df_instruments.iterrows():
            bond_sch = easily_used.get_bond_cpn_schedule(rows["bond_code"], self.close_date)

            cfwd = self.bootstrap(bond_sch, df_cfwd, rows["dirtyprice"])

            cvg = bond_sch.pay_len.iloc[-1]

            # save
            df_cfwd.loc[i, "cvg"] = cvg
            df_cfwd.loc[i, "cfwd"] = cfwd

        self.df_cfwd = df_cfwd
        return df_cfwd

    def bootstrap(self, bond_sch, df_cfwd, price):

        price = price/10000
        # 1. 뉴턴법을 통한 cfwd 추출
        r_cfwd = bond_sch.iloc[0].fixing_rate

        max_iter = 100
        for _ in range(max_iter):

            pv = self.pv_bond(bond_sch, df_cfwd, r_cfwd) - price
            if abs(pv) < 0.1**10:
                return r_cfwd
            else:
                pv_0 = self.pv_bond(bond_sch, df_cfwd, r_cfwd-0.0001) - price
                pv_diff = (pv - pv_0) / 0.0001
                r_cfwd = r_cfwd - (pv/pv_diff)

        raise RuntimeError("뉴턴법이 수렴하지 않습니다.")

    def pv_bond(self,  bond_schd, df_cfwd, r_cfwd):
        pv = 0
        if len(df_cfwd) == 0:
            for i, row in bond_schd.iterrows():
                if row.pay_len >= 0:
                    pv += (row.fixing_rate + row.add_margin) * row.cpncvg * np.exp(-1 * r_cfwd * row.pay_len)
            pv += np.exp(-1 * r_cfwd * bond_schd['pay_len'].iloc[-1])

        else:
            last_cvg = df_cfwd.iloc[-1].loc['cvg']
            for i, row in bond_schd.iterrows():
                if row.pay_len > 0:
                    if row.pay_len > last_cvg:
                        pv += (row.fixing_rate + row.add_margin) * row.cpncvg \
                              * self.calculate_dcf(df_cfwd, t_cvg=last_cvg) \
                              * np.exp(-1 * r_cfwd * (row.pay_len - last_cvg))
                    else:
                        pv += (row.fixing_rate + row.add_margin) * row.cpncvg * self.calculate_dcf(df_cfwd, t_cvg=row.pay_len)
        #원금
            if bond_schd['pay_len'].iloc[-1] > last_cvg:
                pv += 1 \
                      * self.calculate_dcf(df_cfwd, t_cvg=last_cvg) \
                      * np.exp(-1 * r_cfwd * (bond_schd['pay_len'].iloc[-1] - last_cvg))
            else:
                pv += 1 * self.calculate_dcf(df_cfwd, t_cvg=bond_schd['pay_len'].iloc[-1])
        return pv
    def pv_bond_by_ytm(self, bond_schd, ytm, settle_date):

        comp = -1
        freq = 2
        cash_pv_amt = 0
        schd_remn = bond_schd[bond_schd.pay_len >= 0]
        for i, row in schd_remn.iterrows():
            comp += 1
            cash_pv_amt += (row.fixing_rate + row.add_margin ) * row.cpncvg / (1 + ytm / freq) ** comp
        cash_pv_amt += 1 / (1 + ytm / freq) ** comp
        start_date = schd_remn.iloc[0].start_date
        end_date = schd_remn.iloc[0].end_date
        if schd_remn.iloc[0].start_date > pd.to_datetime(settle_date):
            end_date = start_date
            start_date = self.all_date_cls.month_add(start_date, -12/freq, 0)
        tau = (end_date - pd.to_datetime(settle_date)) / (end_date - start_date)
        short_term_discount = 1 / (1 + ytm * tau / freq)
        if schd_remn.iloc[0].start_date > pd.to_datetime(settle_date):
            short_term_discount = short_term_discount / (1 + ytm / freq)
        return cash_pv_amt * short_term_discount

    def get_ytm_by_curve(self, bond_code, bond_schd, df_cfwd):
        pv = self.pv_bond(bond_schd, df_cfwd, df_cfwd.iloc[-1].cfwd)
        ytm = self.calculate_fixed_bond_ytm(bond_code, bond_schd, pv)
        return ytm

    def calculate_fixed_bond_ytm(self, bond_code, bond_schd, dirty_price, ytm=0.03):
        """
        채권 YTM 추정
        :param bond_code:
        :param ytm:
        :param t_date:
        :return:
        """
        schd_remn = bond_schd[bond_schd.pay_len >= 0]
        # 3. 뉴턴법 해찾기
        while True:

            pv_diff = dirty_price - self.pv_bond_by_ytm(schd_remn, ytm, self.close_date)
            if abs(pv_diff) < 0.000001:
                break
            else:
                pv01 = -(self.pv_bond_by_ytm(schd_remn, ytm + 0.0001, self.close_date) - self.pv_bond_by_ytm(schd_remn, ytm, self.close_date)) / 0.0001
                ytm = ytm - pv_diff / pv01

        return ytm

    def get_par_swap(self, trade_date, mty_date, freq):

        swap_sch_0 = CpnSchedule()
        swap_sch_0.schedule_ini(self.all_date_cls)
        swap_sch_0.let_swp_convention()

        #swap_sch_0.let_swp_convention(dcb=curve_conv["dcb1"], rollconv=curve_conv["rollconv1"],
        #                              resetlag=curve_conv["resetlag1"],
        #                              paylag=2)
        swap_sch_0.let_swp_freq(freq)

        effective_date = trade_date

        # effective_date 역전 현상 처리
        if self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, 1) >= pd.to_datetime(mty_date):
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(self.close_date), swap_sch_0.swp_reset_lag, 1),
                                          self.all_date_cls.day_add(pd.to_datetime(mty_date), swap_sch_0.swp_reset_lag, 1), freq)

        else:
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, 1),
                                          pd.to_datetime(mty_date), freq)

        pv01_fix = 0
        for cvg, paydate in zip(swap_sch_0.list_swp_cvg, swap_sch_0.list_pay_date):
            pv01_fix += self.get_dcf(pd.to_datetime(paydate)) * cvg

        pv_float = self.get_dcf(pd.to_datetime(swap_sch_0.list_start_date[0])) - self.get_dcf(pd.to_datetime(swap_sch_0.list_pay_date[-1]))

        return pv_float / pv01_fix

    def get_adjust_instrument(self, curve_1, curve_2):
        '''
        inputs
            pd.DataFrame:
        return:
        pd.DataFrame
        '''
        df_ex_intersection = self.df_instruments[(self.df_instruments.curve_building == 'N') | (self.df_instruments.next_curve == 'N')]

        df_adj_instrument = self.df_instruments.copy()
        next_curve_date = easily_used.curve_change_date(self.close_date, True)
        std_curve_date = easily_used.curve_change_date(self.close_date, False)

        for i, rows in df_ex_intersection.iterrows():
            df_temp = self.df_instruments[self.df_instruments.bond_code == rows.bond_code]

            bond_schd = easily_used.get_bond_cpn_schedule(rows.bond_code, self.close_date)

            ytm_1 = self.get_ytm_by_curve(rows.bond_code, bond_schd, curve_1)
            ytm_2 = self.get_ytm_by_curve(rows.bond_code, bond_schd, curve_2)

            pre_issue_date = easily_used.pre_issue_date(rows.bond_code, std_curve_date)

            print(pre_issue_date, next_curve_date)
            w = (pd.to_datetime(self.close_date) - pd.to_datetime(pre_issue_date)) / (pd.to_datetime(next_curve_date) - pd.to_datetime(pre_issue_date))
            new_ytm = (1-w) * ytm_1 + w * ytm_2

            df_adj_instrument.loc[i,'ytm'] = new_ytm
            df_adj_instrument.loc[i, 'dirtyprice'] = self.pv_bond_by_ytm(bond_schd, new_ytm, self.close_date) * 10000

        return df_adj_instrument

    def get_par_bond(self, trade_date, mty_date, freq):

        swap_sch_0 = CpnSchedule()
        swap_sch_0.schedule_ini(self.all_date_cls)
        swap_sch_0.let_swp_convention()

        swap_sch_0.let_swp_freq(freq)

        effective_date = trade_date

        # effective_date 역전 현상 처리
        if self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, 1) >= pd.to_datetime(mty_date):
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(self.close_date), swap_sch_0.swp_reset_lag, 1),
                                          self.all_date_cls.day_add(self.all_date_cls.day_add(pd.to_datetime(mty_date), swap_sch_0.swp_reset_lag, 1), swap_sch_0.swp_reset_lag, 1),freq)

        else:
            swap_sch_0.get_swp_schedule(pd.to_datetime(self.close_date), self.all_date_cls.day_add(pd.to_datetime(trade_date), swap_sch_0.swp_reset_lag, 1),
                                          pd.to_datetime(mty_date),freq)

        pv01_fix = 0
        for cvg, paydate in zip(swap_sch_0.list_swp_cvg, swap_sch_0.list_pay_date):
            pv01_fix += self.get_dcf(pd.to_datetime(paydate)) * cvg

        pv_float = self.get_dcf(pd.to_datetime(swap_sch_0.list_swp_start_date[0])) - self.get_dcf(pd.to_datetime(swap_sch_0.list_pay_date[-1]))

        return pv_float / pv01_fix