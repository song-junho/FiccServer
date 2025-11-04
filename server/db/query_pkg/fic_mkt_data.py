import pandas as pd
import server
from server.db.ficc_sql import read_sql
import pickle
from datetime import timedelta
__all__ = ["FicMktData"]


class FicMktData:

    def holiday_retrv(self, ccy1, ccy2, ccy3, pflag) -> pd.DataFrame:

        pflag = pflag.upper()
        ccy1 = ccy1.upper()
        ccy2 = ccy2.upper()
        ccy3 = ccy3.upper()

        output_id = ccy1 +"," + ccy2 + "," + ccy3 + "," + pflag
        if server.redis_client.get(output_id) is None:
            if pflag == "ALL":

                query=\
                f'''
                select u.date_cd as holidate, nvl(x.description, 'N/A') as des1, nvl(y.description, 'N/A') as des2, 
                nvl(z.description, 'N/A') as des3 from
                (select date_cd from holiday where ccy='{ccy1}' union 
                select date_cd from holiday where ccy='{ccy2}' union   
                select date_cd from holiday where ccy='{ccy3}' order by date_cd asc) u left outer join
                (select date_cd, description from holiday where ccy='{ccy1}') x on u.date_cd=x.date_cd left outer join
                (select date_cd, description from holiday where ccy='{ccy2}') y on u.date_cd=y.date_cd left outer join          
                (select date_cd, description from holiday where ccy='{ccy3}') z on u.date_cd=z.date_cd
                order by u.date_cd asc
                '''

            elif pflag == "SE":

                query = \
                f'''
                select u.date_cd as holidate, nvl(x.description, 'N/A') as des1, nvl(y.description, 'N/A') as des2, 
                nvl(z.description, 'N/A') as des3 from
                (select date_cd from holiday where ccy='{ccy1}' and stock_exchg_flag=0 union 
                select date_cd from holiday where ccy='{ccy2}' and stock_exchg_flag=0 union   
                select date_cd from holiday where ccy='{ccy3}' and stock_exchg_flag=0 order by date_cd asc) u left outer join
                (select date_cd, description from holiday where ccy='{ccy1}') x on u.date_cd=x.date_cd left outer join
                (select date_cd, description from holiday where ccy='{ccy2}') y on u.date_cd=y.date_cd left outer join          
                (select date_cd, description from holiday where ccy='{ccy3}') z on u.date_cd=z.date_cd
                order by u.date_cd asc
                '''

            elif pflag == "BANK":

                query = \
                f'''
                select u.date_cd as holidate, nvl(x.description, 'N/A') as des1, nvl(y.description, 'N/A') as des2, 
                nvl(z.description, 'N/A') as des3 from
                (select date_cd from holiday where ccy='{ccy1}' and bank_flag=0 union 
                select date_cd from holiday where ccy='{ccy2}' and bank_flag=0 union   
                select date_cd from holiday where ccy='{ccy3}' and bank_flag=0 order by date_cd asc) u left outer join
                (select date_cd, description from holiday where ccy='{ccy1}') x on u.date_cd=x.date_cd left outer join
                (select date_cd, description from holiday where ccy='{ccy2}') y on u.date_cd=y.date_cd left outer join          
                (select date_cd, description from holiday where ccy='{ccy3}') z on u.date_cd=z.date_cd
                order by u.date_cd asc
                '''

            df = read_sql(query, server.conn)
            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
        else:
            df = pickle.loads(server.redis_client.get(output_id))

        return df


    @staticmethod
    def ccy_dateseq(pstartdate, penddate, pccy, pccy2):

        '''
        pvaldate: 입력일자(전일) 환율
        plastdate: 최근 업데이트 일자
        p
        전일자 환율과 전일, 최근 업데이트 일자 반환
        '''

        pvaldate, plastdate, pbasic = [], [], []

        query = f'''
        select max(tdate) as sdate from mmkt_ccy_basic where ccy='{pccy}' and ccy2='{pccy2}' and tdate<'{pstartdate}'
        '''
        sdate = read_sql(query, server.conn)["SDATE"].values[0]

        query = f'''
        select max(tdate) as edate from mmkt_ccy_basic where ccy='{pccy}' and ccy2='{pccy2}' and tdate<'{penddate}'
        '''
        edate = read_sql(query, server.conn)["EDATE"].values[0]

        if sdate < pstartdate and edate < penddate:

            query = f'''
            select distinct tdate as pvaldate, basic as pbasic
            from mmkt_ccy_basic 
            where ccy='{pccy}' and ccy2='{pccy2}' 
            and tdate>='{pstartdate}' and tdate<='{penddate}' 
            order by tdate asc
            '''
            pvaldate = read_sql(query, server.conn)["PVALDATE"]
            pbasic = read_sql(query, server.conn)["PBASIC"]

            query = f'''
            select distinct tdate as plastdate 
            from mmkt_ccy_basic 
            where ccy='{pccy}' and ccy2='{pccy2}' 
            and tdate>='{sdate}' and tdate<='{edate}' order by tdate asc
            '''
            plastdate = read_sql(query, server.conn)["PLASTDATE"]

        if len(pvaldate) == 1:
            return pvaldate[0], plastdate[0], pbasic[0]
        else:
            return pvaldate, plastdate, pbasic

    def curve_ccy(self, pccy, pprimaryflag, puseflag):
        '''
        통화별 대표 curve_id 반환
        :param pccy:
        :param pprimaryflag:
        :param puseflag:
        :return:
        '''

        query = f'''
                select 
                x.ccy, 
                x.curve_id as curveid,
                x.curve_name as curvenm,
                x.rel_rate_id as rateid,
                y.tenor_name as ratetenornm,
                nvl(x.day_cnt_basis,1) as dcb,
                nvl(x.roll_conv,2) as rollconv,
                nvl(x.reset_lag,0) as resetlag,
                nvl(x.fixed_freq,0) as fixedfreq, 
                nvl(x.adjusted,1) as adjusted,
                nvl(x.end_adjust,1) as endadjust,
                nvl(x.pay_lag,0) as paylag,
                nvl(x.arrears,0) as arrears,
                nvl(x.payend,1) as payend,
                nvl(x.fromend,1) as fromend,
                nvl(x.longperiod,1) as longperiod,
                nvl(x.eom,1) as eom,        
                x.curve_type as curvetype,
                y.rate_type as ratetype
                from mmkt_ccy_curve x left outer join
                mmkt_curve_member y on x.rel_rate_id=y.rate_id
                where (x.primary_flag='Y' or x.primary_flag='{pprimaryflag}') and (x.use_flag='Y' or x.use_flag='{puseflag}') and
                (case '{pccy}' when 'ALL' then '{pccy}' else x.ccy end)='{pccy}' and x.curve_type = 1
                order by x.ccy_order asc
            '''
        df = read_sql(query, server.conn)

        return df

    def rate_return(self, ptdate, prateid, is_ccy_basic=False):

        if is_ccy_basic:

            ccy_0 = prateid[:3]
            ccy_1 = prateid[3:]

            query = f'''
             select * from mmkt_ccy_basic
             where 1=1
             and tdate = '{ptdate}'
             and ccy = '{ccy_0}'
             and ccy2 = '{ccy_1}'
            '''
            rate = read_sql(query, server.conn)["BASIC"].values[0]

        else:

            query = f'''
                SELECT mid
                from
                    (
                    select mid from mmkt_rate where tdate='{ptdate}' and rate_id='{prateid}'
                    union
                    select val as mid from mmkt_rate_processed where tdate = '{ptdate}' and rate_id = '{prateid}'
                    )
            '''
            try:
                rate = read_sql(query, server.conn)["MID"].values[0]
            except Exception:
                raise ValueError(f'{ptdate}, {prateid}')

        return rate
