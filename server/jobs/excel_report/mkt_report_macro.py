import server
import pandas as pd
import numpy as np
from scipy.stats import percentileofscore
import xlwings as xw
from server.lib.sub_module import easily_used
from typing import Dict, List, Tuple, Optional
from server.lib.excel_report import MacroEconomics

# ----------------------------------------------------------------------
# 데이터 로더
# ----------------------------------------------------------------------
class MarketDataLoader:
    def __init__(self, conn, close_date: str):
        self.conn = conn
        self.close_date = close_date
        # 외부 유틸
        self.date_cls = easily_used.get_date_cls('KRW')

        # 기간 경계
        self.ex_10y = self.date_cls.month_add(pd.to_datetime(close_date), -120, 1).strftime('%Y%m%d')

        self.df_macro_info = self._load_cds_info()
        self.df_release_sch = self._load_release_sch()

        self.df_macro_release_data = self._load_release_data(self.ex_10y)
        self.df_macro_consensus_data = self._load_consensus_data(self.ex_10y)
        self.df_macro_last_data = self._load_last_data(self.ex_10y)

    def _load_cds_info(self) -> pd.DataFrame:
        sql = "SELECT * FROM FIC_MACRO_INFO"
        df = pd.read_sql(sql, server.conn)
        return df

    def _load_release_sch(self) -> pd.DataFrame:
        query = f"""
        select * from FIC_MACRO_RELEASE_SCHEDULE
        """
        df = pd.read_sql(query, server.conn)
        df['RELEASE_DATE'] = df["RELEASE_TIME"].apply(lambda x: x.split(' ')[0].replace('/', ''))
        return df

    def _load_release_data(self, from_date: str) -> pd.DataFrame:
        sql = f"""
        SELECT *
        FROM FIC_MACRO_RELEASE_DATA
        WHERE RELEASE_DATE >= '{from_date}'
        """
        df = pd.read_sql(sql, server.conn)
        return df

    def _load_consensus_data(self, from_date: str) -> pd.DataFrame:
        sql = f"""
        SELECT TICKER, REF_DATE, RELEASE_DATE, MID AS VAL
        FROM FIC_MACRO_CONSENSUS_DATA
        WHERE RELEASE_DATE >= '{from_date}'
        """
        df = pd.read_sql(sql, server.conn)
        return df

    def _load_last_data(self, from_date: str) -> pd.DataFrame:
        sql = f"""
        SELECT *
        FROM FIC_MACRO_LAST_DATA
        WHERE REF_DATE >= '{from_date}'
        """
        df = pd.read_sql(sql, server.conn)
        return df

# ----------------------------------------------------------------------
# 테이블 생성기
# ----------------------------------------------------------------------
class MacroTable:

    CATEGORY = {
        "USA": {
            "CENTRAL_BANK": ["FDTR Index", "FARWSHO Index"]
            , "NATIONAL_ACCOUNT": ["GDP CQOQ Index_0"
                                    , "GDP CQOQ Index_1"
                                    , "GDP CQOQ Index_2"
                                    , "WGPDCUSA Index"
                                    , "FDDSGDP Index"]
            , "INFLATION": ["PCE DEFY Index"
                            ,"PCE CYOY Index"
                            ,"CPI YOY Index"
                            ,"CPI XYOY Index"
                            ,"FDIUFDYO Index"
                            ,"FDIUSGYO Index"]
            , "LABOR": ["USURTOT Index"
                        ,"INJCJC Index"
                        ,"NFP TCH Index"
                        ,"ADP CHNG Index"
                        ,"JOLTTOTL Index"]
            , "ETC": ["NAPMPMI Index"
                        ,"NAPMNMI Index"
                        ,"CONSSENT Index"
                        ,"CONSCURR Index"
                        ,"CONSEXP Index"
                        ,"SPCS20Y% Index"
                        ,"NHSPATOT Index"
                        ,"USHBMIDX Index"]
        },
        "KOR": {
            "CENTRAL_BANK": ["KORP7DR Index"]
            , "NATIONAL_ACCOUNT": ["KOGDPQOQ Index_0"
                                    , "KOGDPQOQ Index_2"
                                    , "GDDI542G Index"
                                    , "EHBBKRY Index"]
            , "INFLATION": ["KOCPIYOY Index"
                            ,"SKCIFEY Index"
                            ,"KOPPIYOY Index"]
            , "LABOR": ["KOEAUERS Index"]
            , "ETC": ["KOEXTOTY Index"
                        , "KOEMESI Index"
                        , "KOCCCSI Index"
                        , "KOHPSMOM Index"
                        , "KOIILNI Index"
                        , "KOIIAPF Index"
                        , "KOBLLCHL Index"]
        },
        "JPN": {
            "CENTRAL_BANK": ["BOJDTR Index"]
            , "NATIONAL_ACCOUNT": ["JGDPAGDP Index_1"
                , "JGDPAGDP Index_2"
                , "GDDI158G Index"
                , "EHBBJPY Index"]
            , "INFLATION": ["JNCPIYOY Index"
                , "JNCPIXFF Index"
                , "JNWSDYOY Index"
                , "JNPIY Index"]
            , "LABOR": ["JNUE Index"]
        },
        "EUR": {
            "CENTRAL_BANK": ["EURR002W Index"]
            , "NATIONAL_ACCOUNT": ["EUGNEMUQ Index_0"
                , "EUGNEMUQ Index_1"
                , "EUGNEMUQ Index_2"]
            , "INFLATION": ["ECCPEMUY Index"
                , "CPEXEMUY Index"]
            , "LABOR": ["UMRTEMU Index"]
            , "ETC": ["MPMIEZMA Index"
                , "MPMIEZSA Index"]
        },
        "GBR": {
            "CENTRAL_BANK": ["UKBRBASE Index"]
            , "NATIONAL_ACCOUNT": ["UKGRABIQ Index_1"
                , "UKGRABIQ Index_2"
                , "GDDI112G Index"
                , "EHBBGB Index"
                                   ]
            , "INFLATION": ["UKRPCJYR Index"
                , "UKHCA9IQ Index"
                , "UKPPD73Y Index"
                , "UKPPHIPY Index"]
            , "LABOR": ["UKUEILOR Index", "UKUEMOM Index"]
            , "ETC": ["MPMIGBMA Index"
                , "MPMIGBSA Index"]
        },
        "DEU": {
            "NATIONAL_ACCOUNT": ["GRGDPPGQ Index_0"
                , "GRGDPPGQ Index_1"
                , "GDDI134G Index"
                , "EHBBDEY Index"
                                   ]
            , "INFLATION": ["GRCP20YY Index"
                , "GRCPXEEY Index"
                , "GRPFIYOY Index"
                , "GRWPYOYI Index"]
            , "LABOR": ["GCUETOTL Index", "GRUECHNG Index"]
            , "ETC": ["MPMIDEMA Index"
                , "MPMIDESA Index"
                , "GRZEWI Index"
                , "ECO1GFKC Index"]
        },
        "FRA": {
            "NATIONAL_ACCOUNT": ["FRGEGDPQ Index_0"
                , "GRGDPPGQ Index_1"
                , "GDDI132G Index"
                , "EHBBFRY Index"
                                   ]
            , "INFLATION": ["FRCPIYOY Index"
                , "FRCPXEGY Index"
                , "FRPIYOY Index"]
            , "LABOR": ["FRUEREUO Index", "FRJSTQ Index"]
            , "ETC": ["MPMIFRMA Index"
                , "MPMIFRSA Index"
                , "FRCCO Index"]
        }


    }

    GDP_TICKER = ["GDP CQOQ", "KOGDPQOQ", "JGDPAGDP", "EUGNEMUQ", "UKGRABIQ", "GRGDPPGQ", "FRGEGDPQ"]

    def __init__(self, loader: MarketDataLoader):
        self.ld = loader
        self.close_date = loader.close_date
        self.date_cls = loader.date_cls

    # ---------- 공개 메서드 ----------
    def get_df_stage_data(self, df_data, announce_num='0') -> Optional[float]:

        # GDP 1st
        if announce_num == '0':
            df_data = df_data[df_data["RELEASE_DATE"].str[4:6].isin(["01", "04", "07", "10"])]

        # GDP 2nd
        elif announce_num == '1':
            df_data = df_data[df_data["RELEASE_DATE"].str[4:6].isin(["02", "05", "08", "11"])]

        # GDP 3rd
        elif announce_num == '2':
            df_data = df_data[df_data["RELEASE_DATE"].str[4:6].isin(["03", "06", "09", "12"])]

        return df_data

    def get_macro_data(self, ticker, data_type="RELEASE", stage=False, announce_num="0")-> pd.DataFrame:

        """
        어떤 매크로 데이터 타입 DataFrame을 사용할지 반환
        """

        if data_type == "RELEASE":
            df_data = self.ld.df_macro_release_data
            df_data = df_data.loc[df_data["TICKER"] == ticker]
            df_data = df_data.sort_values(["TICKER", "REF_DATE", "RELEASE_DATE"])

            # RELEASE 가 없는 데이터는 LAST 사용
            if len(df_data) == 0:
                df_data = self.get_macro_data(ticker, "LAST")

            # 잠정치 발표가 있는 데이터인 경우
            if stage is True:
                df_data = self.get_df_stage_data(df_data, announce_num)

        elif data_type == "CONSENSUS":
            df_data = self.ld.df_macro_consensus_data
            df_data = df_data.loc[df_data["TICKER"] == ticker]
            df_data = df_data.sort_values(["TICKER", "REF_DATE", "RELEASE_DATE"])

            # RELEASE 가 없는 데이터는 LAST 사용
            if len(df_data) == 0:
                df_data = None

        elif data_type == "LAST":
            df_data = self.ld.df_macro_last_data
            df_data = df_data.loc[df_data["TICKER"] == ticker]
            df_data = df_data.sort_values(["TICKER", "REF_DATE"])

            if len(df_data) == 0:
                raise ticker + "NO LAST DATA"
        else:
            raise

        return df_data

    def get_value(self, ticker: str, table_type: str, stage=False, announce_num=None, release_date=None, ref_date=None) -> Optional[float]:

        df_data = self.get_macro_data(ticker, data_type=table_type, stage=stage, announce_num=announce_num)
        if df_data is None:
            return None

        if release_date is not None:
            val = df_data.loc[df_data['RELEASE_DATE'] == release_date, "VAL"].values[0]
        elif ref_date is not None:
            val = df_data.loc[df_data['REF_DATE'] == ref_date, "VAL"].values[0]
        else:
            val = df_data["VAL"].tail(1).values[0]

        if ticker == 'FARWSHO Index':
            val = val / 1000

        return val

    def get_latest_date(self, ticker: str, data_type="RELEASE", date_col="RELEASE_DATE", stage=False, announce_num=None) -> Optional[float]:

        df_data = self.get_macro_data(ticker, data_type=data_type, stage=stage, announce_num=announce_num)

        if df_data is None:
            return None
        else:

            # RELEASE_DATE 가 없는 데이터인 경우 "REF_DATE"로 강제한다.
            if date_col not in df_data.columns:
                date_col = "REF_DATE"
            tdate = df_data[date_col].tail(1).values[0]
            return tdate

    def __get_next_release_date(self, ticker):

        df = self.ld.df_release_sch.loc[self.ld.df_release_sch["TICKER"] == ticker]
        if len(df) == 0:
            return None
        else:
            return df['RELEASE_DATE'].values[0]

    def row_appending(self, rows, ticker, section="LAST", val=None, est=None, ref_date=None, rel_date=None):

        if section == "LAST":
            ref_date = self.get_latest_date(ticker, date_col="REF_DATE") if ref_date is None else ref_date
            rel_date = self.get_latest_date(ticker, date_col="RELEASE_DATE") if rel_date is None else rel_date

            val = self.get_value(ticker, table_type="RELEASE") if val is None else val
            try:
                est = self.get_value(ticker, table_type="CONSENSUS", release_date=rel_date) if est is None else est
            except:
                est = self.get_value(ticker, table_type="CONSENSUS", ref_date=ref_date) if est is None else est

            ref_date = "'" + ref_date[2:4] + "." + ref_date[4:6]
            rel_date = "'" + rel_date[2:4] + "." + rel_date[4:6] + "." + rel_date[6:]

            rows.append([val, est, ref_date, rel_date])

        elif section == "NEXT":
            release_cns = self.ld.df_macro_info.loc[self.ld.df_macro_info["TICKER"] == ticker, "CONSENSUS"].values[0]

            if release_cns == 'O':

                # 최근 발표된 데이터 기준일
                ref_date = self.get_latest_date(ticker, data_type="RELEASE", date_col="REF_DATE") if ref_date is None else ref_date

                # 다음 발표일
                rel_date = self.__get_next_release_date(ticker)

                # 다음 발표될 데이터 기준일자
                freq = self.ld.df_macro_info.loc[self.ld.df_macro_info["TICKER"] == ticker, "FREQ"].values[0]
                ref_date_next = MacroEconomics(self.close_date).get_ref_date(ref_date, freq=freq, add=1)

                # 다음 발표될 컨센서스 데이터
                est = self.get_value(ticker, table_type="CONSENSUS") if est is None else est

                # 다음 발표될 컨센서스 데이터 기준일
                ref_date_cns = self.get_latest_date(ticker, data_type="CONSENSUS", date_col="REF_DATE")

                # 다음 발표될 컨센서스가 업데이트되지 않은 경우, 컨센서스 값을 None 으로 처리한다.
                est = None if ref_date == ref_date_cns else est

                # 날짜 전처리 작업
                ref_date = None if ref_date is None else "'" + ref_date[2:4] + "." + ref_date[4:6]
                rel_date = None if rel_date is None else "'" + rel_date[2:4] + "." + rel_date[4:6] + "." + rel_date[6:]
            else:
                est, ref_date, rel_date = None, None, None
            rows.append([est, ref_date, rel_date])

        return rows

    def get_last_table(self, category="USA", sub_category="CENTRAL_BANK") -> pd.DataFrame:

        section = "LAST"

        rows = []
        for ticker in self.CATEGORY[category][sub_category]:

            if len(ticker.split(" / ")) > 1:

                rel_date = self.get_latest_date(ticker.split(" / ")[0], date_col="RELEASE_DATE")

                val_0 = self.get_value(ticker.split(" / ")[0], table_type="RELEASE")
                val_1 = self.get_value(ticker.split(" / ")[1], table_type="RELEASE")

                est_0 = self.get_value(ticker.split(" / ")[0], table_type="CONSENSUS", release_date=rel_date)
                est_1 = self.get_value(ticker.split(" / ")[1], table_type="CONSENSUS", release_date=rel_date)

                val = '(' + str(val_0) + '/' + str(val_1) + ')'
                est = '(' + str(est_0) + '/' + str(est_1) + ')'

                rows = self.row_appending(rows, ticker.split(" / ")[0], section, val, est)

            elif ticker.split(" Index")[0] in self.GDP_TICKER:
                _ticker = ticker.split('_')[0]
                announce_num = ticker.split('_')[1]

                release_date = self.get_latest_date(_ticker, date_col="RELEASE_DATE", stage=True,
                                                    announce_num=announce_num)
                ref_date = self.get_latest_date(_ticker, date_col="REF_DATE", stage=True, announce_num=announce_num)

                val = self.get_value(_ticker, table_type="RELEASE", stage=True, announce_num=announce_num)
                est = self.get_value(_ticker, table_type="CONSENSUS", stage=True, announce_num=announce_num,
                                     ref_date=ref_date)

                rows = self.row_appending(rows, _ticker, section, val=val, est=est, ref_date=ref_date,
                                          rel_date=release_date)

            else:
                rows = self.row_appending(rows, ticker, section)

        return pd.DataFrame(rows, columns=['VALUE','EST','REF','DATE'])

    def get_next_table(self, category="USA", sub_category="CENTRAL_BANK") -> pd.DataFrame:

        # 1. Ticker 의 가장 최근 발표 데이터 RELEASE_DATE 추출
        # 2. RELEASE_DATE 보다 큰 예측치 데이터 조회
        # 2-1. 없다면, 공란으로 반환
        # 2-2. 있다면, EST, REF, DATE 반환

        # 발표 스케줄에 있는 데이터만 NEXT 에 표기한다.
        section = "NEXT"

        rows = []
        for ticker in self.CATEGORY[category][sub_category]:

            if len(ticker.split(" / ")) > 1:

                rel_date = self.get_latest_date(ticker.split(" / ")[0], date_col="RELEASE_DATE")

                val_0 = self.get_value(ticker.split(" / ")[0], table_type="RELEASE")
                val_1 = self.get_value(ticker.split(" / ")[1], table_type="RELEASE")

                est_0 = self.get_value(ticker.split(" / ")[0], table_type="CONSENSUS", release_date=rel_date)
                est_1 = self.get_value(ticker.split(" / ")[1], table_type="CONSENSUS", release_date=rel_date)

                val = '(' + str(val_0) + '/' + str(val_1) + ')'
                est = '(' + str(est_0) + '/' + str(est_1) + ')'

                rows = self.row_appending(rows, ticker.split(" / ")[0], section, val, est)

            elif ticker.split(" Index")[0] in self.GDP_TICKER:
                _ticker = ticker.split('_')[0]
                announce_num = ticker.split('_')[1]

                release_date = self.get_latest_date(_ticker, date_col="RELEASE_DATE", stage=True,
                                                    announce_num=announce_num)
                ref_date = self.get_latest_date(_ticker, date_col="REF_DATE", stage=True, announce_num=announce_num)

                val = self.get_value(_ticker, table_type="RELEASE", stage=True, announce_num=announce_num)
                est = self.get_value(_ticker, table_type="CONSENSUS", stage=True, announce_num=announce_num,
                                     ref_date=ref_date)

                rows = self.row_appending(rows, _ticker, section, val=val, est=est, ref_date=ref_date,
                                          rel_date=release_date)

            else:
                rows = self.row_appending(rows, ticker, section)

        return pd.DataFrame(rows, columns=['EST','REF','DATE'])

    def get_schedule_table(self, list_date) -> pd.DataFrame:

        df_release_sch = self.ld.df_release_sch
        df_release_sch = df_release_sch.sort_values(["RELEASE_TIME"])

        df_macro_info = self.ld.df_macro_info
        df_release_sch = pd.merge(left=df_release_sch, right=df_macro_info, how='left')
        df_release_sch = df_release_sch[df_release_sch['MAIN_CODE'] == 1]
        df_release_sch = df_release_sch.sort_values(by=['RELEASE_DATE', 'SCORE'], ascending=[True, False])

        q_ = list()
        for tdate in list_date:
            df = df_release_sch.loc[df_release_sch["RELEASE_DATE"] == tdate]
            df = df.sort_values(by=['RELEASE_DATE', 'SCORE'], ascending=[True, False])

            list_ticker = df["TICKER"].to_list()

            for i in range(5):

                if i + 1 > len(list_ticker):
                    q_.append([None, None, None, None, None, None, None])
                else:
                    ticker = list_ticker[i]

                    time = df_release_sch.loc[df_release_sch["TICKER"] == ticker, "RELEASE_TIME"].values[0].split(' ')[
                        1]
                    region = df_release_sch.loc[df_release_sch["TICKER"] == ticker, "COUNTRY"].values[0]
                    variable = df_release_sch.loc[df_release_sch["TICKER"] == ticker, "INFO"].values[0]

                    ref_date_cns = self.get_latest_date(ticker, data_type="CONSENSUS", date_col="REF_DATE")
                    ref_date_rel = self.get_latest_date(ticker, data_type="RELEASE",date_col="REF_DATE")

                    est = self.get_value(ticker, table_type="CONSENSUS")
                    prev = self.get_value(ticker, table_type="RELEASE")

                    if ref_date_cns == ref_date_rel:
                        freq = self.ld.df_macro_info.loc[self.ld.df_macro_info["TICKER"] == ticker, "FREQ"].values[0]
                        ref_date = MacroEconomics(self.close_date).get_ref_date(self.close_date, freq=freq, add=1)
                        est = None

                    else:
                        ref_date = ref_date_rel
                        pass

                    ref_date = ref_date[2:4] + "." + ref_date[4:6]

                    q_.append([time, region, variable, None, ref_date, est, prev])

        df_res = pd.DataFrame(q_)

        return df_res

    def get_trend_table(self, category, sub_category):
        """
        최근 10년 데이터를 추출한뒤, Freq 에 맞게 최근 10개 freq 로 끊어낸다.
        ex) freq = 'Y' 라면, 최근 10년
            freq != 'Y' 라면, 최근 10개 분기(3M)
        """

        section = "LAST"

        date_cls = easily_used.get_date_cls("KRW")

        t0 = pd.to_datetime(self.close_date)
        t1 = date_cls.month_add(t0, k=-12 * 10, conv=1).strftime('%Y%m%d')  # 10년 단위로

        rows = []
        for ticker in self.CATEGORY[category][sub_category]:

            ticker = ticker.split("_")[0]
            freq = self.ld.df_macro_info.loc[self.ld.df_macro_info["TICKER"] == ticker, "FREQ"].values[0]

            if freq == 'Y':
                freq = 'Y'
            else:
                freq = '3M'

            df_data = self.get_macro_data(ticker, data_type="LAST")
            df_data = df_data.loc[df_data["REF_DATE"] >= t1]
            df_data['REF_DATE'] = df_data['REF_DATE'].apply(lambda x: pd.to_datetime(x))
            df_data = df_data.set_index('REF_DATE')

            period = 10 if freq == 'Y' else 12  # 10년 or 3년 기간
            df_data = df_data.resample(rule=freq).last().tail(period)

            rows.append(df_data['VAL'].to_list())

        return pd.DataFrame(rows)



# ----------------------------------------------------------------------
# 리포트 작성
# ----------------------------------------------------------------------
class MktReportMacro:
    def __init__(self, close_date: str, file_path: str):
        self.close_date = close_date
        self.file_path = file_path

        wb = xw.Book(self.file_path)
        self.ws = wb.sheets['Final']

    def insert_regional_economic_table(self, tbl: MacroTable):
        opt = dict(index=False, header=False)
        ws = self.ws

        # USA
        ws.range("M8").options(**opt).value = tbl.get_last_table("USA", "CENTRAL_BANK")
        ws.range("Q8").options(**opt).value = tbl.get_next_table("USA", "CENTRAL_BANK")
        ws.range("BA8").options(**opt).value = tbl.get_trend_table("USA", "CENTRAL_BANK")

        ws.range("M11").options(**opt).value = tbl.get_last_table("USA", "NATIONAL_ACCOUNT")
        ws.range("Q11").options(**opt).value = tbl.get_next_table("USA", "NATIONAL_ACCOUNT")
        ws.range("BA11").options(**opt).value = tbl.get_trend_table("USA", "NATIONAL_ACCOUNT")

        ws.range("M17").options(**opt).value = tbl.get_last_table("USA", "INFLATION")
        ws.range("Q17").options(**opt).value = tbl.get_next_table("USA", "INFLATION")
        ws.range("BA17").options(**opt).value = tbl.get_trend_table("USA", "INFLATION")
        #
        ws.range("M24").options(**opt).value = tbl.get_last_table("USA", "LABOR")
        ws.range("Q24").options(**opt).value = tbl.get_next_table("USA", "LABOR")
        ws.range("BA24").options(**opt).value = tbl.get_trend_table("USA", "LABOR")
        #
        ws.range("M30").options(**opt).value = tbl.get_last_table("USA", "ETC")
        ws.range("Q30").options(**opt).value = tbl.get_next_table("USA", "ETC")
        ws.range("BA30").options(**opt).value = tbl.get_trend_table("USA", "ETC")

        # KOR
        ws.range("M39").options(**opt).value = tbl.get_last_table("KOR", "CENTRAL_BANK")
        ws.range("Q39").options(**opt).value = tbl.get_next_table("KOR", "CENTRAL_BANK")
        ws.range("BA39").options(**opt).value = tbl.get_trend_table("KOR", "CENTRAL_BANK")

        ws.range("M41").options(**opt).value = tbl.get_last_table("KOR", "NATIONAL_ACCOUNT")
        ws.range("Q41").options(**opt).value = tbl.get_next_table("KOR", "NATIONAL_ACCOUNT")
        ws.range("BA41").options(**opt).value = tbl.get_trend_table("KOR", "NATIONAL_ACCOUNT")

        ws.range("M46").options(**opt).value = tbl.get_last_table("KOR", "INFLATION")
        ws.range("Q46").options(**opt).value = tbl.get_next_table("KOR", "INFLATION")
        ws.range("BA46").options(**opt).value = tbl.get_trend_table("KOR", "INFLATION")

        ws.range("M50").options(**opt).value = tbl.get_last_table("KOR", "LABOR")
        ws.range("Q50").options(**opt).value = tbl.get_next_table("KOR", "LABOR")
        ws.range("BA50").options(**opt).value = tbl.get_trend_table("KOR", "LABOR")

        ws.range("M52").options(**opt).value = tbl.get_last_table("KOR", "ETC")
        ws.range("Q52").options(**opt).value = tbl.get_next_table("KOR", "ETC")
        ws.range("BA52").options(**opt).value = tbl.get_trend_table("KOR", "ETC")

        # JPN
        ws.range("M60").options(**opt).value = tbl.get_last_table("JPN", "CENTRAL_BANK")
        ws.range("Q60").options(**opt).value = tbl.get_next_table("JPN", "CENTRAL_BANK")
        ws.range("BA60").options(**opt).value = tbl.get_trend_table("JPN", "CENTRAL_BANK")

        ws.range("M62").options(**opt).value = tbl.get_last_table("JPN", "NATIONAL_ACCOUNT")
        ws.range("Q62").options(**opt).value = tbl.get_next_table("JPN", "NATIONAL_ACCOUNT")
        ws.range("BA62").options(**opt).value = tbl.get_trend_table("JPN", "NATIONAL_ACCOUNT")

        ws.range("M67").options(**opt).value = tbl.get_last_table("JPN", "INFLATION")
        ws.range("Q67").options(**opt).value = tbl.get_next_table("JPN", "INFLATION")
        ws.range("BA67").options(**opt).value = tbl.get_trend_table("JPN", "INFLATION")

        ws.range("M72").options(**opt).value = tbl.get_last_table("JPN", "LABOR")
        ws.range("Q72").options(**opt).value = tbl.get_next_table("JPN", "LABOR")
        ws.range("BA72").options(**opt).value = tbl.get_trend_table("JPN", "LABOR")

        # EU
        ws.range("Y8").options(**opt).value = tbl.get_last_table("EUR", "CENTRAL_BANK")
        ws.range("AC8").options(**opt).value = tbl.get_next_table("EUR", "CENTRAL_BANK")
        ws.range("CA8").options(**opt).value = tbl.get_trend_table("EUR", "CENTRAL_BANK")

        ws.range("Y10").options(**opt).value = tbl.get_last_table("EUR", "NATIONAL_ACCOUNT")
        ws.range("AC10").options(**opt).value = tbl.get_next_table("EUR", "NATIONAL_ACCOUNT")
        ws.range("CA10").options(**opt).value = tbl.get_trend_table("EUR", "NATIONAL_ACCOUNT")

        ws.range("Y14").options(**opt).value = tbl.get_last_table("EUR", "INFLATION")
        ws.range("AC14").options(**opt).value = tbl.get_next_table("EUR", "INFLATION")
        ws.range("CA14").options(**opt).value = tbl.get_trend_table("EUR", "INFLATION")

        ws.range("Y17").options(**opt).value = tbl.get_last_table("EUR", "LABOR")
        ws.range("AC17").options(**opt).value = tbl.get_next_table("EUR", "LABOR")
        ws.range("CA17").options(**opt).value = tbl.get_trend_table("EUR", "LABOR")

        ws.range("Y19").options(**opt).value = tbl.get_last_table("EUR", "ETC")
        ws.range("AC19").options(**opt).value = tbl.get_next_table("EUR", "ETC")
        ws.range("CA19").options(**opt).value = tbl.get_trend_table("EUR", "ETC")

        # GBR
        ws.range("Y22").options(**opt).value = tbl.get_last_table("GBR", "CENTRAL_BANK")
        ws.range("AC22").options(**opt).value = tbl.get_next_table("GBR", "CENTRAL_BANK")
        ws.range("CA22").options(**opt).value = tbl.get_trend_table("GBR", "CENTRAL_BANK")

        ws.range("Y24").options(**opt).value = tbl.get_last_table("GBR", "NATIONAL_ACCOUNT")
        ws.range("AC24").options(**opt).value = tbl.get_next_table("GBR", "NATIONAL_ACCOUNT")
        ws.range("CA24").options(**opt).value = tbl.get_trend_table("GBR", "NATIONAL_ACCOUNT")

        ws.range("Y29").options(**opt).value = tbl.get_last_table("GBR", "INFLATION")
        ws.range("AC29").options(**opt).value = tbl.get_next_table("GBR", "INFLATION")
        ws.range("CA29").options(**opt).value = tbl.get_trend_table("GBR", "INFLATION")

        ws.range("Y34").options(**opt).value = tbl.get_last_table("GBR", "LABOR")
        ws.range("AC34").options(**opt).value = tbl.get_next_table("GBR", "LABOR")
        ws.range("CA34").options(**opt).value = tbl.get_trend_table("GBR", "LABOR")

        ws.range("Y37").options(**opt).value = tbl.get_last_table("GBR", "ETC")
        ws.range("AC37").options(**opt).value = tbl.get_next_table("GBR", "ETC")
        ws.range("CA37").options(**opt).value = tbl.get_trend_table("GBR", "ETC")

        # DEU
        ws.range("Y40").options(**opt).value = tbl.get_last_table("DEU", "NATIONAL_ACCOUNT")
        ws.range("AC40").options(**opt).value = tbl.get_next_table("DEU", "NATIONAL_ACCOUNT")
        ws.range("CA40").options(**opt).value = tbl.get_trend_table("DEU", "NATIONAL_ACCOUNT")

        ws.range("Y45").options(**opt).value = tbl.get_last_table("DEU", "INFLATION")
        ws.range("AC45").options(**opt).value = tbl.get_next_table("DEU", "INFLATION")
        ws.range("CA45").options(**opt).value = tbl.get_trend_table("DEU", "INFLATION")

        ws.range("Y50").options(**opt).value = tbl.get_last_table("DEU", "LABOR")
        ws.range("AC50").options(**opt).value = tbl.get_next_table("DEU", "LABOR")
        ws.range("CA50").options(**opt).value = tbl.get_trend_table("DEU", "LABOR")

        ws.range("Y53").options(**opt).value = tbl.get_last_table("DEU", "ETC")
        ws.range("AC53").options(**opt).value = tbl.get_next_table("DEU", "ETC")
        ws.range("CA53").options(**opt).value = tbl.get_trend_table("DEU", "ETC")

        # FRA
        ws.range("Y58").options(**opt).value = tbl.get_last_table("FRA", "NATIONAL_ACCOUNT")
        ws.range("AC58").options(**opt).value = tbl.get_next_table("FRA", "NATIONAL_ACCOUNT")
        ws.range("CA58").options(**opt).value = tbl.get_trend_table("FRA", "NATIONAL_ACCOUNT")

        ws.range("Y63").options(**opt).value = tbl.get_last_table("FRA", "INFLATION")
        ws.range("AC63").options(**opt).value = tbl.get_next_table("FRA", "INFLATION")
        ws.range("CA63").options(**opt).value = tbl.get_trend_table("FRA", "INFLATION")

        ws.range("Y67").options(**opt).value = tbl.get_last_table("FRA", "LABOR")
        ws.range("AC67").options(**opt).value = tbl.get_next_table("FRA", "LABOR")
        ws.range("CA67").options(**opt).value = tbl.get_trend_table("FRA", "LABOR")

        ws.range("Y70").options(**opt).value = tbl.get_last_table("FRA", "ETC")
        ws.range("AC70").options(**opt).value = tbl.get_next_table("FRA", "ETC")
        ws.range("CA70").options(**opt).value = tbl.get_trend_table("FRA", "ETC")

    def insert_schedule_table(self, tbl: MacroTable):

        opt = dict(index=False, header=False)
        ws = self.ws

        date_cls = easily_used.get_date_cls("KRW")

        t0 = pd.to_datetime(self.close_date)

        list_yymmdd = [date_cls.day_add(t0, add, flag=1).strftime('%Y%m%d') for add in range(1, 6)]
        list_date = [tdate[4:6] + "/" + tdate[6:] for tdate in list_yymmdd]

        # 날짜 스케줄 기입
        ws.range("B6").options(**opt).value = list_date[0]
        ws.range("B11").options(**opt).value = list_date[1]
        ws.range("B16").options(**opt).value = list_date[2]
        ws.range("B21").options(**opt).value = list_date[3]
        ws.range("B26").options(**opt).value = list_date[4]

        ws.range("C6").options(**opt).value = tbl.get_schedule_table(list_yymmdd)



    def run(self):

        self.ws.range('AF2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        loader = MarketDataLoader(server.conn, self.close_date)
        table = MacroTable(loader)

        self.insert_regional_economic_table(table)
        self.insert_schedule_table(table)

