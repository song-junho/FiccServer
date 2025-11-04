import pandas as pd
import server
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.query_pkg.test_mh import TEST_MH
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_WT"]


class TEST_WT:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def funding_house_close(self, pbookdate, pstartdate, penddate, palpha=0):

        pstartdate = self.close_date if pstartdate is None else pstartdate
        penddate = self.close_date if penddate is None else penddate
        pbookdate = pbookdate.strftime('%Y%m%d')

        # 1. fic_funding_book 초기화
        query = f'''
         delete from fic_funding_house
         where  1=1
         and tdate >= '{pstartdate}' 
         and tdate <= '{penddate}' 
        '''
        execute(query)

        # 2. 일자에 해당되는 환율 설정
        valuedate, lastdate, basicrate = FicMktData.ccy_dateseq(self.close_date, self.close_date, "KRW", "KRW")

        # 3. ficc fund_type 초기화
        query = f'''
         select distinct fund_type
          from fic_fund_code
           where dep_type = 352
            order by fund_type
        '''
        list_fund_type = read_sql(query, server.conn)["FUND_TYPE"]

        for fund_type in list_fund_type:

            fndamt, fndamt_sales, fndcost = self.funding_cost_house(pbookdate, pbookdate, valuedate, fund_type, palpha)

            query = f'''
            insert into fic_funding_house
            values({valuedate}, {fund_type}, {palpha}, {fndamt}, {fndcost}, {fndamt_sales})
            '''
            execute(query)

    def funding_cost_house(self, pbookdate, pstartdate, penddate, pfundtype, palpha):

        fndamt = 0
        fndamtchg = 0
        fnddeal = 0
        fnddeal_sales = 0
        pfundingcost = 0

        # 2. 일자에 해당되는 환율 설정
        list_valuedate, list_lastdate, list_basicrate = FicMktData.ccy_dateseq(pstartdate, penddate, "KRW", "KRW")

        # 3. fic fund 추출
        query = f'''
         select fund_code, cost_type
          from fic_fund_code
           where dep_type = 352
           and fund_type = {pfundtype}
        '''
        df_fic_fund = read_sql(query, server.conn)
        df_fic_fund.columns = list(map(lambda x: x.lower(), df_fic_fund.columns))

        for i, rows in df_fic_fund.iterrows():
            query = f'''
            select nvl(sum(amt),0) as fndamtchg from (
                select nvl(sum(notional),0) as amt from fic_cash_flow 
                where 1=1
                and ccy='KRW' and fund_code='{rows["fund_code"]}' and 
                tdate<'{pstartdate}' and tdate>(case {rows["cost_type"]} when 2 then '00000000' else '{pbookdate}' end)              
        
                union
                    select nvl(sum(-1*book_amt),0) as amt from fic_ccy_book where 
                    fund_code='{rows["fund_code"]}' and tdate=(case {rows["cost_type"]} when 2 then null else '{pbookdate}' end)
                union                
                    select nvl(sum(-1*book_amt),0) as amt from fic_bond_book where tdate='{pbookdate}' and notional<>0 and ccy='KRW' 
                    and bond_code not like 'KR41%' and fund_code='{rows["fund_code"]}'
                )
            '''
            fndamtchg = read_sql(query, server.conn)["FNDAMTCHG"].values[0]
            fndamt += fndamtchg

        if pfundtype == 1:
            query = f'''
            select nvl(sum(notional),0) as fndamtchg 
            from fic_cash_flow_funding 
            where ccy='KRW' and tdate>'{pbookdate}' and
            tdate<'{pstartdate}'
            '''
            fndamtchg = read_sql(query, server.conn)["FNDAMTCHG"].values[0]
            fndamt += fndamtchg

        query = f'''
        select nvl(sum(adjust_amt),0) as fndamtchg 
        from fic_funding_adjust 
        where valdate < '{pbookdate}' and fund_type = {pfundtype}
        group by fund_type
        '''
        df = read_sql(query, server.conn)
        fndamtchg = 0 if len(df) == 0 else df["FNDAMTCHG"].values[0]
        fndamt += fndamtchg

        for i, valuedate in enumerate(list_valuedate[:-1]):

            fndamtchg = 0
            if valuedate != pbookdate:
                query = f'''
                select sum(amt) as fndamtchg from (    
                    select  nvl(sum(notional),0) as amt from fic_cash_flow
                    where ccy='KRW'
                    and tdate='{valuedate}' 
                    and fund_code in (select fund_code from fic_fund_code
                                        where fund_type={pfundtype} 
                                        and dep_type = 352)             
                union
                    select  nvl(sum(notional),0) 
                    from fic_cash_flow_funding 
                    where  ccy='KRW' 
                    and tdate='{valuedate}' 
                    and fund_code=(case {pfundtype} when 1 then fund_code else null end)            
                )
                '''
                fndamtchg = read_sql(query, server.conn)["FNDAMTCHG"].values[0]
            fndamt += fndamtchg

            query = f'''
            select nvl(sum(-1*funding_amt),0) as fnddeal, nvl(sum(-1*funding_amt_sales),0) as fnddeal_sales  
            from fic_funding_book 
            where tdate='{valuedate}' 
            and ccy='KRW'
            and fund_code=(case {pfundtype} when 1 then fund_code else null end)
            '''
            fnddeal = read_sql(query, server.conn)["FNDDEAL"].values[0]
            fnddeal_sales = read_sql(query, server.conn)["FNDDEAL_SALES"].values[0]

            query = f'''
            select nvl(sum(adjust_amt),0) as fndamtchg 
            from fic_funding_adjust 
            where valdate > '{pbookdate}' 
            and valdate < '{valuedate}' 
            and fund_type = {pfundtype} 
            group by fund_type
            '''
            df = read_sql(query, server.conn)
            fndamtchg = 0 if len(df) == 0 else df["FNDAMTCHG"].values[0]

            fndamt = fndamt + fndamtchg

            if valuedate > '20220125':
                fndrate = TEST_MH().funding_rate(valuedate)
            else:
                query = f'''
                select avg(mid) as fndrate 
                from mmkt_rate 
                where rate_id IN ('KRWTSY3Y', 'MSB1Y', 'KRWCDKBP3M', 'KRWCDKBP1D') 
                and tdate= '{valuedate}'
                '''
                fndrate = read_sql(query, server.conn)["FNDRATE"].values[0]

            pfundingcost = pfundingcost + (fndamt + fnddeal) * (fndrate + palpha) * FicNumericPack().getcvg(
                pd.to_datetime(valuedate), pd.to_datetime(list_valuedate[i+1]), 1)

        pfundingamt = fndamt + fnddeal
        pfundingamt_sales = fndamt + fnddeal_sales

        return pfundingamt, pfundingamt_sales, pfundingcost

    def curve_rate(self, pstartdate, penddate, pcurveid, puseflag):

        query = f'''
        select
        a.tdate as curvedate,
        a.curve_id as curveid,
        a.rate_id as rateid, 
        nvl(a.tenor_name,'N/A') as tenornm, 
        a.mid as rate,
        nvl(a.mid-b.mid, -999) as ratechg,
        nvl(c.day_cnt_basis,1) as dcb,        
        nvl(c.roll_conv,2) as rollconv,   
        nvl(c.reset_lag,0) as resetlag,         
        nvl(d.fixed_freq,0) as fixedfreq,
        nvl(fic_numeric_pack.tenortolen(a.tenor_name),0) as ratelen,
        nvl(c.use_flag,'N') as useflag              
        from 
            mmkt_rate a 
            left outer join mmkt_rate b on b.rate_id=a.rate_id and b.tdate='{pstartdate}' 
            left outer join (select * from mmkt_curve_member where use_flag='Y' or use_flag='{puseflag}') c on c.rate_id=a.rate_id 
            left outer join mmkt_ccy_curve d on d.curve_id=a.curve_id
    
            where a.tdate='{penddate}' and (case '{pcurveid}' when 'ALL' then '{pcurveid}' else a.curve_id end)='{pcurveid}'             
            order by a.curve_id asc, ratelen asc
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df