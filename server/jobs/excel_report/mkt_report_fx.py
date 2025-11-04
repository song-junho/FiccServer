from server.lib.sub_module import easily_used
import server
from server.lib.excel_report import *
from server.db.ficc_sql import read_sql, execute
import time
from scipy.stats import percentileofscore

import xlwings as xw

INDEX_ID = ['DXY', 'BBDXY', 'ASIADOLR', 'BFXEMES', 'BFXAPAES', 'BFXLATES']


class UploadFxData:

    """
    Fx 및 Index Upload 클래스
        MktReportFx 에서 우선적으로 쌓아야할 작업
    """

    def __init__(self, close_date):

        self.close_date = close_date

        query = f'''
        select * from FIC_FX_INDEX_INFO
        where 1=1
        '''
        self.df_index_info = pd.read_sql(query, server.conn)

        query = f'''
        select * from FIC_FX_INFO
        where 1=1
        '''
        self.df_fx_info = pd.read_sql(query, server.conn)

    def upload_fx_data(self):
        '''
        Daily FX DATA Upload
        :return:
        '''

        query = f'''
        DELETE FROM FIC_FX_DATA
        WHERE 1=1
        and TDATE = '{self.close_date}'
        '''
        execute(query)

        file_dr = r"C:\Program Files\마켓레포트\DAILY_FX.xlsx"
        base_name = "DAILY_FX.xlsx"
        wb, app, own_app = self.open_workbook(base_name, file_dr, visible=True)

       # app, wb = easily_used.set_excel_mode()

        # 인포맥스 추가기능 사용 강제
        addin_path = r"C:\Infomax\bin\excel\infomaxexcel.xlam"
        app.api.Workbooks.Open(addin_path)

        wb = app.books.open(file_dr)
        ws = wb.sheets['Sheet1']

        ws.range('B1').value = pd.to_datetime(self.close_date)
        ws.range('E1').value = pd.to_datetime(self.close_date)

        time.sleep(1)

        # 초기화
        ws.api.Calculate()

        # 인포맥스 데이터 업데이트 대기
        time.sleep(20)

        df = pd.DataFrame(ws.range('A3:AO6').value)
        if own_app:
            app.quit()
        else:
            wb.close()

        # 데이터 재구조화
        df = df.drop(index=1)
        df = df.drop(columns=[1])
        df.columns = df.loc[0].values
        df = df.drop(index=[0, 2])
        df.columns = df.columns[1:].insert(0, 'TDATE')
        df.ffill(inplace=True)

        df = df.set_index('TDATE')

        df = df.reset_index().melt(id_vars='TDATE', var_name='FX_ID', value_name='VAL')
        df['TDATE'] = df['TDATE'].apply(lambda x: x.strftime('%Y%m%d'))
        df['CCY'] = df['FX_ID'].apply(lambda x: x.replace('USD', ''))

        # DB 업로드
        easily_used.insert_many("FIC_FX_DATA", df)
        server.conn.commit()

    def open_workbook(self, base_name: str, copy_path: str, visible: bool):
        """
        1) 이미 열린 같은 파일이 있으면 그 워크북에 붙기
        2) 없으면 '실행 중인 Excel 앱'을 재사용하여 열기
        3) 실행 중인 앱이 하나도 없으면 새 App을 만들고 열기
        return: (book, app, own_app)
          - own_app=True : 이 호출에서 새 App을 만든 경우(단, 기본 정책상 닫지 않음)
        """
        import xlwings as xw
        from pathlib import Path

        target_name = Path(base_name).name.lower()
        abs_path = str(Path(copy_path).resolve())

        # 1) 이미 열린 워크북 탐색
        try:
            for pid in xw.apps.keys():
                app = xw.apps[pid]
                for wb in app.books:
                    try:
                        if Path(wb.fullname).name.lower() == target_name:
                            # 사용자가 열어둔 앱/워크북을 존중: 보이기 설정은 변경하지 않음
                            return wb, app, False
                    except Exception:
                        pass
        except Exception:
            pass

        # 2) 실행 중인 Excel 앱 재사용
        target_app = None
        try:
            # 16.x(2019) or 14.x (2010)
            for pid in xw.apps.keys():
                app = xw.apps[pid]
                try:
                    if app.version.startswith("14"):
                        target_app = app
                        break
                except Exception:
                    pass
            # 없으면 실행 중인 아무 앱이나 재사용
            if target_app is None:
                for pid in xw.apps.keys():
                    target_app = xw.apps[pid]
                    break
        except Exception:
            target_app = None

        if target_app is not None:
            # 기존 앱의 표시 상태는 건드리지 않음
            book = target_app.books.open(abs_path, update_links=False, read_only=False)
            return book, target_app, False

        # 3) 실행 중인 앱이 없으면 새 App 생성 (64비트라면 2019가 뜸)
        app = xw.App(visible=bool(visible), add_book=False)
        try:
            book = app.books.open(abs_path, update_links=False, read_only=False)
            # 숨김으로 띄운 채 오래 방치하면 크래시가 날 수 있으므로
            # 새로 띄운 경우이고 visible=False라면 안정성을 위해 보이게 전환
            if not visible:
                app.visible = True
            return book, app, True
        except Exception:
            try:
                app.quit()
            except Exception:
                pass
            raise

    @staticmethod
    def get_base_year(t_date):

        year = t_date[:4]

        if t_date < str(int(year)) + '0701':
            base_year = str(int(year) - 1)
        else:
            base_year = year

        return base_year

    @staticmethod
    def get_fx_rate(t_date, ccy):

        query = f'''
        select * from FIC_FX_DATA
        where 1=1
        and tdate ='{t_date}'
        and ccy = '{ccy}'
        '''

        df = pd.read_sql(query, server.conn)
        val = df['VAL'].values[0]

        return val

    @staticmethod
    def get_df_fx_data(t_date):
        query = f'''
        select * from FIC_FX_DATA
        where 1=1
        and tdate ='{t_date}'
        '''
        df = pd.read_sql(query, server.conn)

        return df

    @staticmethod
    def is_start_with_usd(ccy):
        '''
        USD/@ 라면 TRUE
        @/USD 라면 FALSE
        '''
        query = f'''
        select * from FIC_FX_INFO
        where 1=1
        '''
        df_fx_info = pd.read_sql(query, server.conn)

        fx_id = df_fx_info.loc[df_fx_info['CCY'] == ccy, 'FX_ID'].values[0]
        val = fx_id.startswith('USD')

        return val

    @staticmethod
    def is_usd_long(index_id):

        if index_id in ['DXY', 'BBDXY']:
            is_usd_long = True
        elif index_id in ['ASIADOLR', 'BFXEMES', 'BFXAPAES', 'BFXLATES']:
            is_usd_long = False
        else:
            raise

        return is_usd_long

    def get_index_ccy_weight(self, index_id, ccy, t_date=None):
        """
        INDEX 내 CCY Weight 값 반환
        :param index_id:
        :param ccy:
        :param t_date:
        :return:
        """

        if t_date is None:
            t_date = self.close_date

        df_index_info = self.df_index_info
        base_year = '9999' if index_id == 'DXY' else self.get_base_year(t_date)

        df = df_index_info[(df_index_info['INDEX_ID'] == index_id) & (df_index_info['CCY'] == ccy)]
        index_type = df['INDEX_TYPE'].values[0]

        if index_type == 'WEIGHT':
            wgt = df.loc[df['BASE_YEAR'] == base_year, 'WEIGHT'].values[0]
        else:
            wgt = 1 / len(df_index_info[df_index_info['INDEX_ID'] == index_id])

        return wgt

    def get_index_ccy_chg_pct(self, index_id, ccy, close_date, ex_date):
        """
        INDEX 내 CCY 변화율 (USD LONG/SHORT 감안)
        :param index_id:
        :param ccy:
        :param close_date:
        :param ex_date:
        :return:
        """

        is_usd_long = self.is_usd_long(index_id)
        val = self.get_ccy_chg_pct(close_date, ex_date, ccy, is_usd_long)

        return val

    def get_ccy_chg_pct(self, close_date, ex_date, ccy, is_usd_long=True):
        """
        FX RATE 변화 반환

        :param close_date:
        :param ex_date:
        :param ccy:
        :param is_usd_long: True(USD가 분자) , FALSE(USD가 분모)
        :return:
        """

        if is_usd_long:

            # @/USD or USD/@ 에 대한 구분
            if self.is_start_with_usd(ccy):
                chg_pct = self.get_fx_rate(close_date, ccy) / self.get_fx_rate(ex_date, ccy) - 1
            else:
                chg_pct = self.get_fx_rate(ex_date, ccy) / self.get_fx_rate(close_date, ccy) - 1

        else:

            # @/USD or USD/@ 에 대한 구분
            if self.is_start_with_usd(ccy):
                chg_pct = self.get_fx_rate(ex_date, ccy) / self.get_fx_rate(close_date, ccy) - 1
            else:
                chg_pct = self.get_fx_rate(close_date, ccy) / self.get_fx_rate(ex_date, ccy) - 1

        return chg_pct

    def get_weighted_chg(self, index_id, t_date):
        """
        Weighted 고려된 변화값 반환
            DXY 인덱스를 제외한 모든 인덱스는 변화값(CHG)에 대한 Weighted 로 산출된다.
        :param index_id:
        :param t_date:
        :return:
        """

        df_index_info = self.df_index_info.copy()
        df_index_info = df_index_info[df_index_info['INDEX_ID'] == index_id]
        list_ccy = df_index_info['CCY'].unique()

        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.day_add(pd.to_datetime(t_date), -1, 1).strftime('%Y%m%d')

        if ex_date == '20241231':
            ex_date = '20241230'

        # INDEX 내 CCY 구성별 WEIGHT 값 저장
        arr_wgt = [self.get_index_ccy_weight(index_id, ccy, t_date) for ccy in list_ccy]
        arr_wgt = np.array(arr_wgt)

        # INDEX 내 CCY 변화값 저장(INDEX에 따라 USD LONG, SHORT 이 다름)
        arr_chg = np.array([self.get_index_ccy_chg_pct(index_id, ccy, t_date, ex_date) for ccy in list_ccy])

        index_chg = sum(arr_wgt * arr_chg)

        return index_chg

    def get_dxy_value(self, t_date):
        """
        INDEX 산출(DXY)
        :param t_date:
        :return:
        """

        df = self.get_df_fx_data(t_date)
        fx_data_0 = df.set_index('FX_ID')['VAL'].to_dict()

        val = 50.14348112 * (fx_data_0['EURUSD'] ** (-0.576)) * (fx_data_0['USDJPY'] ** (0.136)) \
              * (fx_data_0['GBPUSD'] ** (-0.119)) * (fx_data_0['USDCAD'] ** (0.091)) \
              * (fx_data_0['USDSEK'] ** (0.042)) * (fx_data_0['USDCHF'] ** (0.036))

        return val

    @staticmethod
    def get_index_value(t_date, index_id):
        """
        저장된 INDEX 데이터 반환
        :param index_id:
        :param t_date:
        :return:
        """

        query = f'''
        SELECT * FROM FIC_FX_INDEX_DATA
        WHERE 1=1
        AND TDATE = '{t_date}'
        AND INDEX_ID = '{index_id}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['VAL'].values[0]

        return val

    def create_index_value(self, index_id):
        """
        평가일(Close_date) INDEX 값 생성 후 반환
        :param index_id:
        :return:
        """

        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        if index_id == 'DXY':
            val = self.get_dxy_value(self.close_date)

        elif index_id in ['BBDXY', 'ASIADOLR', 'BFXEMES', 'BFXAPAES', 'BFXLATES']:
            # 직전 인덱스 값
            latest_val = self.get_index_value(ex_date, index_id)

            # weighted change
            wgt_chg = self.get_weighted_chg(index_id, self.close_date)

            val = latest_val * (1 + wgt_chg)
        else:
            raise

        return val

    def upload_index_data(self):

        query = f'''
                DELETE FROM FIC_FX_INDEX_DATA
                WHERE 1=1
                and TDATE = '{self.close_date}'
                '''
        execute(query)

        list_index_id = list(self.df_index_info['INDEX_ID'].unique())
        # list_index_id.append('DXY')

        q_ = list()
        for index_id in list_index_id:
            val = self.create_index_value(index_id)
            q_.append([self.close_date, index_id, val])

        df = pd.DataFrame(columns=['TDATE', 'INDEX_ID', 'VAL'], data=q_)
        easily_used.insert_many("FIC_FX_INDEX_DATA", df)
        server.conn.commit()

    @staticmethod
    def get_opt_data(t_date, ccy, opt_type):
        """
        저장된 INDEX 데이터 반환
        :param t_date:
        :param ccy:
        :param opt_type:
        :return:
        """

        query = f'''
            SELECT * FROM FIC_FX_OPT_DATA
            WHERE 1=1
            AND TDATE = '{t_date}'
            AND FX_ID LIKE '%{ccy}%'
            AND OPT_TYPE = '{opt_type}'
            '''
        df = pd.read_sql(query, server.conn)
        try:
            val = df['VAL'].values[0]
        except:
            print(query)

        return val

class MktReportFx:

    def __init__(self, close_date, file_path):

        self.close_date = close_date
        self.file_path = file_path

        self.cls_fx_data = UploadFxData(self.close_date)

        query = f'''
        select * from FIC_FX_INDEX_INFO
        where 1=1
        '''
        self.df_index_info = pd.read_sql(query, server.conn)

        query = f'''
        select * from FIC_FX_INFO
        where 1=1
        '''
        self.df_fx_info = pd.read_sql(query, server.conn)

        self.list_index_id = ['DXY', 'BBDXY', 'ASIADOLR']

        self.CATEGORY_CURRENCY = {
            'APAC': ['KRW', 'JPY', 'CNH', 'HKD', 'VND', 'TWD', 'AUD', 'NZD']
            , 'WESTERN': ['EUR', 'GBP', 'CAD', 'CHF', 'SEK', 'NOK', 'DKK']
            , 'EMEA': ['RUB', 'HUF', 'CZK', 'TRY', 'ILS', 'ZAR']
            , 'SOUTH_ASIA': ['SGD', 'INR', 'IDR', 'THB', 'PHP']
            , 'LATAM': ['MXN', 'BRL', 'ARS', 'COP', 'CLP']
        }

        self.list_ccy_all = list()
        self.list_ccy_all.extend(self.CATEGORY_CURRENCY['APAC'])
        self.list_ccy_all.extend(self.CATEGORY_CURRENCY['WESTERN'])
        self.list_ccy_all.extend(self.CATEGORY_CURRENCY['EMEA'])
        self.list_ccy_all.extend(self.CATEGORY_CURRENCY['SOUTH_ASIA'])
        self.list_ccy_all.extend(self.CATEGORY_CURRENCY['LATAM'])

        self.CATEGORY_EXCEL_MAP = {
            'APAC': "E12"
            , 'WESTERN': "E21"
            , 'EMEA': "E29"
            , 'SOUTH_ASIA': "E36"
            , 'LATAM': "E42"
        }

    def __set_history_data(self):

        # 통계치 용도(INDEX)
        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12, 1).strftime('%Y%m%d')
        query = f'''
                select * from FIC_FX_INDEX_DATA
                where 1=1
                AND TDATE >= '{ex_date}'
                '''
        self.df_fx_index_data_1y = pd.read_sql(query, server.conn)

        # 통계치 용도(FX)
        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12, 1).strftime('%Y%m%d')
        query = f'''
                select * from FIC_FX_DATA
                where 1=1
                AND TDATE >= '{ex_date}'
                '''
        self.df_fx_data_1y = pd.read_sql(query, server.conn)

        # 통계치 용도(FX 3M)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -3, 1).strftime('%Y%m%d')
        self.df_fx_data_3m = self.df_fx_data_1y[self.df_fx_data_1y['TDATE'] >= ex_date]

        # 통계치 용도(FX_OPT)
        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12, 1).strftime('%Y%m%d')
        query = f'''
                        select * from FIC_FX_OPT_DATA
                        where 1=1
                        AND TDATE >= '{ex_date}'
                        '''
        self.df_fx_opt_data_1y = pd.read_sql(query, server.conn)

    @staticmethod
    def __get_df_index_data(t_date, index_id):

        query = f'''
        SELECT * FROM FIC_FX_INDEX_DATA
        WHERE 1=1
        AND TDATE = '{t_date}'
        AND INDEX_ID = '{index_id}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['VAL'].values[0]

        return val

    @staticmethod
    def __get_df_fx_data(t_date, ccy):
        query = f'''
        SELECT * FROM FIC_FX_DATA
        WHERE 1=1
        AND TDATE = '{t_date}'
        AND CCY = '{ccy}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['VAL'].values[0]

        return val

    def get_index_level_table(self):

        """
        FX 첫번째 테이블 내 'LEVEL' table 생성
        :return:
        """

        list_index_id = self.list_index_id

        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        q_ = list()
        for index_id in list_index_id:

            val_0 = self.__get_df_index_data(self.close_date, index_id)
            val_1 = self.__get_df_index_data(ex_date, index_id)

            chg = val_0 - val_1
            q_.append([val_0, chg])

        df = pd.DataFrame(index=list_index_id, data=q_, columns=['LAST', 'CHG'])

        return df

    def get_index_statistic_table(self):

        """
        FX 첫번째 테이블 내 'STAT' table 생성
        :return:
        """

        list_index_id = self.list_index_id

        df_fx_index_data_1y = self.df_fx_index_data_1y

        q_ = list()
        for index_id in list_index_id:

            df = df_fx_index_data_1y[df_fx_index_data_1y['INDEX_ID'] == index_id]
            df = df.sort_values('TDATE', ascending=False).reset_index(drop=True)
            # df['PCT_CHG'] = df['VAL'].pct_change(-1)
            df['PCT_CHG'] = np.log(df['VAL']).diff(-1)
            df = df.iloc[:-1]

            arr_val = np.array(df['VAL'])
            arr_pct = np.array(df['PCT_CHG'])

            avg = np.average(arr_val)
            min = np.min(arr_val)
            max = np.max(arr_val)

            val = arr_val[0]
            rnk = round(100 - percentileofscore(arr_val, val), 0)

            hvol = arr_pct.std() * 100 * (252 ** (1 / 2))  # 연율화

            q_.append([avg, min, max, rnk, hvol])

        df = pd.DataFrame(index=list_index_id, data=q_, columns=['AVG', 'MIN', 'MAX', 'RANK', 'HVOL'])

        return df

    def get_index_chg_table(self):

        """
        FX 첫번째 테이블 내 'CHG' table 생성
        :return:
        """

        list_index_id = self.list_index_id
        df_fx_index_data = self.df_fx_index_data_1y.copy()

        date_cls = easily_used.get_date_cls('KRW')
        ex_date_1d = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')
        ex_date_1w = date_cls.week_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')
        ex_date_1m = date_cls.month_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')
        ex_date_3m = date_cls.month_add(pd.to_datetime(self.close_date), -3, 1).strftime('%Y%m%d')
        ex_date_6m = date_cls.month_add(pd.to_datetime(self.close_date), -6, 1).strftime('%Y%m%d')

        list_date = list()
        list_date.append(df_fx_index_data.loc[df_fx_index_data['TDATE'] <= ex_date_1d, 'TDATE'].max())
        list_date.append(df_fx_index_data.loc[df_fx_index_data['TDATE'] <= ex_date_1w, 'TDATE'].max())
        list_date.append(df_fx_index_data.loc[df_fx_index_data['TDATE'] <= ex_date_1m, 'TDATE'].max())
        list_date.append(df_fx_index_data.loc[df_fx_index_data['TDATE'] <= ex_date_3m, 'TDATE'].max())
        list_date.append(df_fx_index_data.loc[df_fx_index_data['TDATE'] <= ex_date_6m, 'TDATE'].max())

        q_ = list()
        for index_id in list_index_id:

            df = df_fx_index_data[df_fx_index_data['INDEX_ID'] == index_id]
            val_0 = df.loc[df['TDATE'] == self.close_date, 'VAL'].values[0]

            q_chg = list()
            for t_date in list_date:
                val_1 = df.loc[df['TDATE'] == t_date, 'VAL'].values[0]
                pct_chg = val_0 / val_1 - 1
                pct_chg *= 100
                q_chg.append(pct_chg)

            q_.append(q_chg)

        df = pd.DataFrame(index=list_index_id, data=q_, columns=['1D', '1W', '1M', '3M', '6M'])

        return df

    def get_df_index_member(self):

        list_index_id = self.list_index_id
        df_index_info = self.df_index_info

        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        q_ = list()
        for index_id in list_index_id:
            df = df_index_info[df_index_info['INDEX_ID'] == index_id].copy()
            list_ccy = df['CCY'].unique()

            qq_ = list()
            for ccy in list_ccy:
                pct_chg = self.cls_fx_data.get_index_ccy_chg_pct(index_id, ccy, self.close_date, ex_date)
                wgt = self.cls_fx_data.get_index_ccy_weight(index_id, ccy)
                qq_.append([index_id, ccy, wgt, pct_chg, wgt * pct_chg])
            q_.append(pd.DataFrame(qq_))

        df = pd.concat(q_).reset_index(drop=True)
        df.columns = ['INDEX_ID', 'CCY', 'WGT', 'PCT_CHG', 'WGT_CHG']
        df['ABS_WGT_CHG'] = df['WGT_CHG'].abs()

        return df

    def get_index_members_table(self):

        list_index_id = self.list_index_id
        df_index_memeber = self.get_df_index_member()

        q_ = list()
        for index_id in list_index_id:

            df = df_index_memeber[df_index_memeber['INDEX_ID'] == index_id]
            df['ABS_WGT_CHG'] = df['WGT_CHG'].abs()
            df = df.sort_values(['WGT'], ascending=False).reset_index(drop=True)

            qq_ = list()
            for i in range(5):
                ccy = df.loc[i, 'CCY']
                wgt = df.loc[i, 'WGT']
                chg = df.loc[i, 'WGT_CHG'] * 100

                df_ = pd.DataFrame([ccy, wgt, chg]).T
                df_.columns = [f"M{i + 1}", f"S{i + 1}", f"CHG(%){i + 1}"]

                qq_.append(df_)
            df_concat = pd.concat(qq_, axis=1)
            df_concat['RES(%)'] = df.loc[5:]['WGT_CHG'].sum() * 100
            q_.append(df_concat)

        df = pd.concat(q_)
        df.index = self.list_index_id

        return df

    def get_ccy_level_table(self, category):
        """
        두번째 테이블 "LEVEL" 생성
        :param category:
        :return:
        """
        list_ccy = self.CATEGORY_CURRENCY[category]

        date_cls = easily_used.get_date_cls('KRW')
        ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        q_ = list()
        for ccy in list_ccy:
            val_0 = self.cls_fx_data.get_fx_rate(self.close_date, ccy)
            val_1 = self.cls_fx_data.get_fx_rate(ex_date, ccy)

            chg = val_0 - val_1
            q_.append([val_0, chg])

        df = pd.DataFrame(index=list_ccy, columns=['LAST', 'CHG'], data=q_)

        return df

    def get_stat_data(self, arr, stat_type):

        if stat_type == 'AVG':
            val = arr.mean()
        elif stat_type == 'MIN':
            val = arr.min()
        elif stat_type == 'MAX':
            val = arr.max()
        elif stat_type == 'RANK':
            val = round(100 - percentileofscore(arr, arr[0]), 0)
        elif stat_type == 'HVOL':
            val = arr.std() * 100 * (252 ** (1/2))  # 연율화
        else:
            raise

        return val

    def get_ccy_statistic_table(self, category, period='3M'):

        """
        FX 첫번째 테이블 내 'STAT' table 생성
        :return:
        """

        list_ccy = self.CATEGORY_CURRENCY[category]
        list_stat_col = ['AVG', 'MIN', 'MAX', 'RANK']

        if period == '3M':
            df_fx_data = self.df_fx_data_3m
        elif period == '1Y':
            df_fx_data = self.df_fx_data_1y
        else:
            raise

        q_ = list()
        for ccy in list_ccy:

            df = df_fx_data[df_fx_data['CCY'] == ccy]
            df = df.sort_values('TDATE', ascending=False).reset_index(drop=True)
            # df['PCT_CHG'] = df['VAL'].pct_change(-1)
            df['PCT_CHG'] = np.log(df['VAL']).diff(-1)
            df = df.iloc[:-1]

            arr_val = np.array(df['VAL'])
            arr_pct = np.array(df['PCT_CHG'])

            qq_ = list()
            for stat_type in list_stat_col:
                arr = arr_pct if stat_type == 'HVOL' else arr_val
                qq_.append(self.get_stat_data(arr, stat_type))
            q_.append(qq_)

        df = pd.DataFrame(index=list_ccy, data=q_, columns=list_stat_col)

        return df

    def get_ccy_change_table(self, category):

        """
        FX 첫번째 테이블 내 'STAT' table 생성
        :return:
        """
        list_ccy = self.CATEGORY_CURRENCY[category]

        date_cls = easily_used.get_date_cls('KRW')

        list_ex_date = list()
        list_ex_date.append(date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d'))
        list_ex_date.append(date_cls.week_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d'))
        list_ex_date.append(date_cls.month_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d'))
        list_ex_date.append(date_cls.month_add(pd.to_datetime(self.close_date), -3, 1).strftime('%Y%m%d'))

        q_ = list()
        for ccy in list_ccy:
            chg_1d = self.cls_fx_data.get_ccy_chg_pct(self.close_date, list_ex_date[0], ccy, is_usd_long=True) * 100
            chg_1w = self.cls_fx_data.get_ccy_chg_pct(self.close_date, list_ex_date[1], ccy, is_usd_long=True) * 100
            chg_1m = self.cls_fx_data.get_ccy_chg_pct(self.close_date, list_ex_date[2], ccy, is_usd_long=True) * 100
            chg_3m = self.cls_fx_data.get_ccy_chg_pct(self.close_date, list_ex_date[3], ccy, is_usd_long=True) * 100
            q_.append([chg_1d, chg_1w, chg_1m, chg_3m])

        df = pd.DataFrame(index=list_ccy, data=q_, columns=['1M', '1W', '1M', '3M'])

        return df

    def get_volatility_table(self, category):

        list_ccy = self.CATEGORY_CURRENCY[category]

        df_fx_opt_data_1y = self.df_fx_opt_data_1y
        df_fx_data_1y = self.df_fx_data_1y

        q_ = list()
        for ccy in list_ccy:

            is_start_usd = self.cls_fx_data.is_start_with_usd(ccy)

            df = df_fx_opt_data_1y.loc[df_fx_opt_data_1y['FX_ID'].str.contains(ccy)].sort_values('TDATE')

            df_ccy = df_fx_data_1y[df_fx_data_1y['CCY'] == ccy]
            df_ccy = df_ccy.sort_values('TDATE', ascending=False).reset_index(drop=True)
            df_ccy['PCT_CHG'] = df_ccy['VAL'].pct_change(-1)
            df_ccy = df_ccy.iloc[:-1]
            arr_pct = np.array(df_ccy['PCT_CHG'])

            hvol = self.get_stat_data(arr_pct, "HVOL")

            atm = self.cls_fx_data.get_opt_data(self.close_date, ccy, "ATM")
            arr = np.array(df.loc[df['OPT_TYPE'] == 'ATM', 'VAL'])
            rnk_atm = round(100 - percentileofscore(arr, arr[-1]), 0)

            rr = self.cls_fx_data.get_opt_data(self.close_date, ccy, "RR")
            arr = np.array(df.loc[df['OPT_TYPE'] == 'RR', 'VAL'])
            arr = arr if is_start_usd else arr * -1  # USD 방향 고려
            rnk_rr = round(100 - percentileofscore(arr, arr[-1]), 0)

            bf = self.cls_fx_data.get_opt_data(self.close_date, ccy, "BF")
            arr = np.array(df.loc[df['OPT_TYPE'] == 'BF', 'VAL'])
            rnk_bf = round(100 - percentileofscore(arr, arr[-1]), 0)

            q_.append([hvol, atm, rnk_atm, rr, rnk_rr, bf, rnk_bf])

        df = pd.DataFrame(index=list_ccy, data=q_,
                          columns=["HVOL", "ATM", "RANK_ATM", "RR", "RANK_RR", "BF", "RANK_BF"])

        return df

    def get_sensitivity_table(self, category):

        list_ccy = self.CATEGORY_CURRENCY[category]

        df_fx_index_data_1y = self.df_fx_index_data_1y
        df_fx_data_1y = self.df_fx_data_1y

        q_ = list()
        for ccy in list_ccy:

            df_0 = df_fx_data_1y.loc[df_fx_data_1y['FX_ID'].str.contains(ccy)].sort_values('TDATE').reset_index(drop=True)
            df_0 = df_0.rename(columns={'VAL': ccy})

            for index_id in self.list_index_id:
                df_1 = df_fx_index_data_1y[df_fx_index_data_1y["INDEX_ID"] == index_id].sort_values('TDATE').reset_index(drop=True)
                df_1 = df_1.rename(columns={'VAL': index_id})

                df = pd.merge(left=df_0, right=df_1, on='TDATE', how='inner')

                is_usd_long = self.cls_fx_data.is_usd_long(index_id)
                is_start_usd = self.cls_fx_data.is_start_with_usd(ccy)

                # INDEX 및 CCY 의 USD_LONG 성격을 고려해서 통계치 산출
                if is_usd_long == is_start_usd:
                    x = df[ccy].pct_change(1)[1:]
                else:
                    x = (1 / df[ccy]).pct_change(1)[1:]

                y = df[index_id].pct_change(1)[1:]

                beta = x.cov(y) / y.var()
                r_sqr = x.corr(y) ** 2 * 100

                q_.append([ccy, index_id, beta, r_sqr])

            for ccy_2 in self.list_ccy_all:

                if ccy_2 == ccy:
                    continue
                if (ccy + ccy_2) in ['DKKEUR', 'EURDKK', 'NZDAUD', 'AUDNZD', 'EURCZK', 'CZKEUR']:
                    continue

                df_1 = df_fx_data_1y.loc[df_fx_data_1y['FX_ID'].str.contains(ccy_2)].sort_values('TDATE').reset_index(
                    drop=True)
                df_1 = df_1.rename(columns={'VAL': ccy_2})

                df = pd.merge(left=df_0, right=df_1, on='TDATE', how='inner')

                is_start_usd_0 = self.cls_fx_data.is_start_with_usd(ccy)
                is_start_usd_1 = self.cls_fx_data.is_start_with_usd(ccy_2)

                # INDEX 및 CCY 의 USD_LONG 성격을 고려해서 통계치 산출
                if is_start_usd_0 == is_start_usd_1:
                    x = df[ccy].pct_change(1)[1:]
                else:
                    x = (1 / df[ccy]).pct_change(1)[1:]

                y = df[ccy_2].pct_change(1)[1:]

                beta = x.cov(y) / y.var()
                r_sqr = x.corr(y) ** 2 * 100

                q_.append([ccy, ccy_2, beta, r_sqr])

        df_metrix = pd.DataFrame(data=q_, columns=["CCY", "INDEX_ID", "BETA", "R_SQR"])
        df_0 = df_metrix[df_metrix['INDEX_ID'] == 'DXY'].set_index('CCY')
        df_0 = df_0.drop(columns=['INDEX_ID'])

        df_1 = df_metrix.sort_values(['CCY', 'R_SQR'], ascending=False).drop_duplicates(['CCY'], keep='first')
        df_1['CCY'] = pd.Categorical(df_1['CCY'], categories=list_ccy, ordered=True)
        df_1 = df_1.sort_values('CCY').set_index('CCY')

        df = pd.concat([df_0, df_1], axis=1)

        return df

    def get_historical_data(self, freq, period=1, ccy='KRW'):

        date_cls = easily_used.get_date_cls("KRW")
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12 * period, 1).strftime('%Y%m%d')

        query = f'''
        select * from FIC_FX_DATA
        where 1=1
        and tdate <= '{self.close_date}'
        and tdate >= '{ex_date}'
        '''

        df_fx_data = pd.read_sql(query, server.conn)

        query = f'''
        select * from FIC_FX_INDEX_DATA
        where 1=1
        and tdate <= '{self.close_date}'
        and tdate >= '{ex_date}'
        '''

        df_fx_index = pd.read_sql(query, server.conn)

        q_ = list()

        df = df_fx_data[df_fx_data["CCY"] == ccy].sort_values('TDATE').copy()
        df['TDATE'] = pd.to_datetime(df['TDATE'])
        df = df.set_index('TDATE')
        df = df.resample(freq).last()

        # 초기 환율값
        usdkrw = df.iloc[0]['VAL']

        df = df.rename(columns={'VAL': ccy})
        q_.append(df[[ccy]])

        for index_id in ['DXY', 'ASIADOLR']:

            df = df_fx_index[df_fx_index["INDEX_ID"] == index_id].sort_values('TDATE').copy()
            df['TDATE'] = pd.to_datetime(df['TDATE'])
            df = df.set_index('TDATE')
            df = df.resample(freq).last()

            if index_id == 'DXY':
                df['VAL'] = df['VAL'] / df['VAL'].values[0] * usdkrw
            else:
                df['VAL'] = df['VAL'].values[0] / df['VAL'] * usdkrw

            df = df.rename(columns={'VAL': index_id})

            q_.append(df[[index_id]])

        df = pd.concat(q_, axis=1)
        df = df.dropna()
        df = df.sort_index(ascending=False)
        df = df.reset_index(drop=False)

        return df

    def run(self):

        # Daily Fx & Index Upload
        cls_upload = UploadFxData(self.close_date)
        cls_upload.upload_fx_data()
        cls_upload.upload_index_data()

        # 통계치 데이터 업데이트
        self.__set_history_data()

        # Excel Table 생성
        wb = xw.Book(self.file_path)
        ws = wb.sheets['FX']
        ws.range('AD2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')


        # # 1. Table 1
        q_df = list()
        q_df.append(self.get_index_level_table())
        q_df.append(self.get_index_statistic_table())
        q_df.append(self.get_index_chg_table())
        q_df.append(self.get_index_members_table())

        df = pd.concat(q_df, axis=1)

        # 테이블 표시
        ws.range('C6').value = df.values

        for category in self.CATEGORY_CURRENCY.keys():
            q_df = list()
            q_df.append(self.get_ccy_level_table(category))
            q_df.append(self.get_ccy_statistic_table(category, '3M'))
            q_df.append(self.get_ccy_statistic_table(category, '1Y'))
            q_df.append(self.get_ccy_change_table(category))
            q_df.append(self.get_volatility_table(category))
            q_df.append(self.get_sensitivity_table(category))

            df = pd.concat(q_df, axis=1)

            ws.range(self.CATEGORY_EXCEL_MAP[category]).value = df.values

        # 3. 시계열 차트용 테이블 생성
        ws.range('A67').value = self.get_historical_data(freq='1W', period=5, ccy='KRW')
        ws.range('O67').value = self.get_historical_data(freq='1D', period=1, ccy='KRW')