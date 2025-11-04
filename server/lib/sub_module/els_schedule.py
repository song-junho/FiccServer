import pandas as pd
import numpy as np
from server.lib import easily_used
from server.db.ficc_sql import execute

class ElsProduct:
    def __init__(self, asset_code):
        self.asset_code = asset_code
        self.vbond_asset_code = None
        self.issue_date = None
        self.mty_date = None
        self.fund_code = None
        self.els_type = None

        self.underlying = []
        self.init_price = []
        self.auto_call_det_schedule = []
        self.auto_call_pay_schedule = []
        self.barrier = []
        self.call_freq_month = 0

        self.is_call_det = 'N'
        self.is_call_det_date = ''
        self.is_call_pay_date = ''

        self.error = []

    def set_els_info(self, **kwargs):
        self.asset_code = kwargs.get('indv_iscd')
        self.hedge_asset_code = kwargs.get('hedge_asset_code')
        self.issue_date = kwargs.get('pblc_date')
        self.mty_date = kwargs.get('mtrt_date')
        self.fund_code = kwargs.get('prod_fncd')
        self.els_type = kwargs.get('prod_kind_code')
        self.call_freq_month = kwargs.get('prod_kind_code')
        self.is_call_det = kwargs.get('clrd_yn')
        if self.is_call_det == 'Y':
            self.is_call_det_date = kwargs.get('clrd_dtrm_date')
            self.is_call_pay_date = kwargs.get('clrd_date')
        return 0

    def set_els_underlying(self, **kwargs):
        self.underlying = kwargs.get('underlying')
        self.init_price = kwargs.get('init_price')
        return 0

    def set_els_call_schedule(self, auto_call_det_schedule, auto_call_pay_schedule, barrier):
        self.auto_call_det_schedule = auto_call_det_schedule
        self.auto_call_pay_schedule = auto_call_pay_schedule
        self.barrier = barrier
        return 0

    def get_next_call_date(self):
        if len(self.auto_call_det_schedule) > 0 and len(self.auto_call_pay_schedule):
            return self.auto_call_det_schedule[0], self.auto_call_pay_schedule[0]
        else:
            return '', ''

    def get_expected_call_date(self, **kwargs):
        if self.check_info() == False:
            return self.mty_date, self.mty_date
        if self.is_call_det == 'Y':
            return self.is_call_det_date, self.is_call_pay_date

        exp_date = self.mty_date

        #0. 현재 주가 레벨 list 만들기

        current_level = []
        for underlying in self.underlying:
            level = kwargs.get(underlying)
            if level is not None:
                current_level.append(level)
            else:
                self.error.append(f"{underlying} is not in input -> get_expected_call_date")

        #1.initial price # of underlying x # of schedule
        barrier_price = np.zeros((len(self.underlying), len(self.auto_call_det_schedule)))

        for idx, init_price in enumerate(self.init_price):
            barrier_price[idx,:] = init_price

        #2. barrier level price
        barrier_level = barrier_price * self.barrier / 100

        try:
            if current_level == []:
                return exp_date, exp_date
            #3. 시나리오 결과
            call_back_result = barrier_level <= np.array(current_level)[:,np.newaxis]
            call_back_result = call_back_result.prod(axis = 0)
            if sum(call_back_result) == 0:
                i = len(call_back_result) -1
            else:
                i = np.argmax(call_back_result == 1)
            exp_det_date = self.auto_call_det_schedule[i]
            exp_pay_date = self.auto_call_pay_schedule[i]

        except:
            if len(current_level) != barrier_level.shape[0]:
                print('기초자산 가격 없음.', self.underlying)
            else:
                print('오류', self.underlying)
            return exp_date, exp_date

        return exp_det_date, exp_pay_date

    def check_info(self):
        if len(self.underlying) != len(self.init_price):
            print('error')
            return False

        if len(self.auto_call_det_schedule) != len(self.auto_call_pay_schedule):
            print('error')
            return False

        return True


def get_vbond_list(tdate):
    query = f'''
        SELECT *
        FROM
        tbsimo201m00
        where
        (
        (MTRT_DATE >= '{tdate}' and RDMP_CMPT_YN is null) or 
        (CLRD_DATE >= '{tdate}' and RDMP_CMPT_YN is not null)
        )
        and PROD_KIND_CODE = 27
    '''
    return easily_used.request_query(query)

def get_call_schedule(tdate):
    query = f'''
        SELECT*
        FROM TBSIMO203D00
        where CLRD_DTRM_DATE >= '{tdate}'
    '''
    return easily_used.request_query(query)

def get_underlyings(tdate):
    query = f'''
        select underlying.INDV_ISCD,UNAS_ISCD,UNAS_INTL_PRC,ISSU_DVRT
        from tbsimo201m00 i
        left outer join tbsimo202d00 underlying on i.indv_iscd = underlying.indv_iscd
        where i.MTRT_DATE >= '{tdate}'
    '''
    return easily_used.request_query(query)

def get_equity_price(tdate):
    query = f'''
            select trade_date, id_isin, px_last
            from (
                select e.*, rank() over (partition by ID_ISIN order by trade_date desc) as rn
                from mmkt_equity e
                where trade_date <= '{tdate}'
            )
            where rn = 1            
            
            union
            
            select stnd_date as trade_date, iscd as id_isin, ovrs_nmix_clpr as px_last
            from (
                select e.*, rank() over (partition by iscd order by stnd_date desc) as rn
                from TBFNIA031L00 e
                where stnd_date <= '{tdate}'
            )
            where rn = 1            
              and iscd not in (select id_isin from mmkt_equity where trade_date <= '{tdate}')
            
    '''
    return easily_used.request_query(query)
def get_elsProduct(tdate):
    df_list = get_vbond_list(tdate)
    df_schedule = get_call_schedule(tdate)
    df_price = get_equity_price(tdate)
    df_underlying_info = get_underlyings(tdate)

    shift_level = [0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5]
    dict_price = {}
    for i, row in df_price.iterrows():
        dict_price[row['id_isin']] = row['px_last']

    #els 상품별 info, schedule 세팅
    for i, els in df_list.iterrows():
        #1. els info setting
        dict_els = els.to_dict()
        els_cls = ElsProduct(dict_els['indv_iscd'])
        els_cls.set_els_info(**dict_els)

        #2. els call schedule setting
        temp_schedule = df_schedule[df_schedule['indv_iscd'] == dict_els['indv_iscd']]
        temp_schedule = temp_schedule.sort_values(by='clrd_date')
        auto_call_det_schedule = []
        auto_call_pay_schedule = []
        barrier = []
        for i, row in temp_schedule.iterrows():
            auto_call_det_schedule.append(row['trth_clrd_dtrm_date'])
            auto_call_pay_schedule.append(row['clrd_date'])
            barrier.append(row['unas_sdrt1'])

        els_cls.set_els_call_schedule(auto_call_det_schedule, auto_call_pay_schedule, barrier)

        next_det_date, next_pay_date = els_cls.get_next_call_date()

        # 3.기초자산 정보 입력
        temp_underlying = df_underlying_info[df_underlying_info['indv_iscd'] == dict_els['indv_iscd']]

        if els_cls.asset_code == 'IO340024001T':
            print(df_underlying_info['indv_iscd'])
        for shift in shift_level:
            ls_underlying, ls_init_price = [], []
            temp_price_dict = {}
            for i, row in temp_underlying.iterrows():
                ls_underlying.append(row['unas_iscd'])
                ls_init_price.append(row['unas_intl_prc'])
                if dict_price.get(row['unas_iscd']) == None:
                    temp_price_dict[row['unas_iscd']] = dict_price.get(row['unas_iscd'])
                else:
                    temp_price_dict[row['unas_iscd']] = dict_price.get(row['unas_iscd']) * shift

            temp_dict = {}
            temp_dict['underlying'] = ls_underlying
            temp_dict['init_price'] = ls_init_price
            els_cls.set_els_underlying(**temp_dict)

            date1, date2 = els_cls.get_expected_call_date(**temp_price_dict)


            if els_cls.is_call_det == 'Y':
                date1,date2 = '',''
            insert_data = (tdate, els_cls.asset_code, "test", next_det_date, date1, date2, els_cls.is_call_det, els_cls.is_call_det_date, els_cls.is_call_pay_date, round(shift*100,0))
            query = f'''
            insert into fic_vbond_exp_call values {insert_data}
            '''
            try:
                execute(query)
            except:
                print(query)

def delete_fic_vbond_exp_call(tdate):
    query = \
        f'''
        delete from fic_vbond_exp_call
        where tdate = '{tdate}'
        '''
    execute(query)

def delete_dash_vbond_list(tdate):
    query = \
        f'''
        delete from dash_vbond_list
        where tdate = '{tdate}'
        '''
    execute(query)

def get_vbond_detail_info(tdate):
    query = f'''
        insert into dash_vbond_list
        SELECT 
        '{tdate}',
            A.indv_iscd, 
            e.abbr,
            CASE WHEN c.prod_kind_code = '00' THEN 'ELB/DLB'
                 WHEN A.INDV_ISCD  = 'IO340021102T' THEN 'Range Accrual' ELSE
                CASE nvl(c.clrd_type_code, 99)                 
                WHEN '01' THEN 'HighFive'
                WHEN '02' THEN 'StepDown'
                WHEN '17' THEN 'SafeStepDown'                
                when '22' then 'CouponStepDown'
                when '23' then 'PowerStepDown'
                when '29' then 'EarlyExit'
                when '31' then 'StepUp'
                when '36' then 'AverageWin'                
                when '38' then 'FiveChance'
                when '39' then 'BirdieChance'                
                else nvl(c.clrd_type_code, 'NA')                 
                end 
            end as ac_type,
            a.PBLC_DATE, 
            a.MTRT_DATE, 
            a.EXCL_DATE, 
            case nvl(b.bond_prc_calc_form_code,0) 
            when '1' then 'FIXED'
            when '3' then 'FLT'
            WHEN '0' then 'NA'
            end as rate_type,

            a.intrt as fixing_rate,
            a.prvs_adtn_mnrt as spread,
            a.TOTAL_PBLC_AMT, 
            a.STLM_CRCD, 
            remn.STLM_RMND_QTY * a.INIS_FCVL_PRC AS NOTIONAL, 
            NVL(C.CLRD_BARR_HIT_YN,'N'),
            C.NEXT_CALL_DET_DATE AS NEXT_DET_DATE,
            nvl(c.DET_CALL_DATE, nvl(c.EXP_CALL_DET_DATE, a.mtrt_date)) as exp_det_date,
            nvl(c.PAY_CALL_DATE, nvl(c.EXP_CALL_PAY_DATE, a.EXCL_DATE)) as exp_pay_date,
            CASE WHEN C.NEXT_CALL_DET_DATE = nvl(c.DET_CALL_DATE, nvl(c.EXP_CALL_DET_DATE, a.mtrt_date)) THEN 'Y' ELSE 'N' END AS IS_NEXT_PAY,
            CASE c.prod_kind_code WHEN '27' THEN 'CALL' WHEN '12' THEN 'CALL' ELSE 'SECURED' END AS VBOND_TYP,
            
            underlying.UNDERLYINGS,
            underlying.INIT_PRICE,
            underlying.UNDERLYING_CNT,
            b.HEDG_ISCD
        FROM
        tbsimo201m00 a
        left outer join tbsimo201m00 b on a.HEDG_ISCD = b.indv_iscd
        left outer join tbsimo201m00 c on b.HEDG_ISCD = c.indv_iscd
        left outer join tbfnom021l00 remn on a.indv_iscd = remn.iscd and remn.STND_DATE = '{tdate}'
        left outer join mha01m00 e on e.stk_code=a.otc_fund_iscd 
        left outer join fic_vbond_exp_call c on b.HEDG_ISCD = c.asset_code AND c.SHIFT_LEVEL ='100' AND C.TDATE = '{tdate}'
        left outer join (
        SELECT 
          INDV_ISCD, 
          RTRIM(XMLAGG(XMLELEMENT(e, UNAS_ISCD || ',') ORDER BY UNAS_ISCD).extract('//text()'), ',') as underlyings, 
          RTRIM(XMLAGG(XMLELEMENT(e, UNAS_INTL_PRC || ',') ORDER BY UNAS_ISCD).extract('//text()'), ',') as init_price, 
          count(*) as underlying_cnt
        FROM TBSIMO202D00
        where indv_iscd in (select indv_iscd from tbsimo201m00 where pblc_date <= '{tdate}' and excl_date > '{tdate}' and nvl(CLRD_DATE,'99991231') >= '{tdate}' and PROD_KIND_CODE = 27)
        group by indv_iscd
        ) underlying on b.HEDG_ISCD = underlying.indv_iscd
        where
            a.prod_fncd in ('OZ995') and
            a.prod_kind_code in ('00', '12') and 
            a.pblc_date <= '{tdate}' and 
            a.excl_date > '{tdate}'  and
            nvl(remn.STLM_RMND_QTY,0) > 0

        UNION

        SELECT 
        '{tdate}',
          T.ASSET_CODE,
          T.ASSET_name as name,
          'Range Accrual' as AC_TYPE,
          trade_date,
          mty_date,
          mty_date,
          'FLT',
          0,
          0.65,
          NOTIONAL,
          CCY,
          NOTIONAL,
          'N',
          CALL_DATE,
          MTY_DATE,
          MTY_DATE,
          'N' AS IS_NEXT_PAY,
          'CALL' AS VBOND_TYP,
          '',
          '',
          0,
          ''
        FROM FIC_SWAP_TRADE T
        LEFT OUTER JOIN (
        SELECT ASSET_CODE,MIN(CALL_DATE) AS CALL_DATE FROM FIC_SWT_CALL_SCHEDULE WHERE CALL_DATE >= '{tdate}' GROUP BY ASSET_CODE) S ON T.ASSET_CODE = S.ASSET_CODE
        WHERE ASSET_NAME LIKE '%DLB42%'
    '''
    execute(query)

    return 0