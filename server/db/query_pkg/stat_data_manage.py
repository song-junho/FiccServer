from server.db.ficc_sql import execute


__all__ = ["StatDataManage"]


class StatDataManage:

    @staticmethod
    def calc_stat_rate_data(pstart_date, pend_date):

        query = f'''
        delete from STAT_RATE_DATA DATA
        where tdate >= '{pstart_date}' and tdate <= '{pend_date}'
        '''
        execute(query)

        query = f'''
        insert into STAT_RATE_DATA
                    
        SELECT R1.TDATE, A.RATE_ID_1, A.FACTOR_1, A.RATE_ID_2, A.FACTOR_2, A.RATE_ID_3, A.FACTOR_3, A.RATE_ID_4, A.FACTOR_4, A.RATE_ID_5, A.FACTOR_5, A.RATE_ID_6, A.FACTOR_6,
               NVL(R1.MID * a.factor_1,0) + nvl(R2.MID * a.factor_2,0) + nvl(R3.MID * a.factor_3,0) + 
               nvl(R4.MID * a.factor_4,0) + nvl(R5.MID * a.factor_5,0) + nvl(R6.MID * a.factor_6,0) AS MID
               
        FROM STAT_RATE_INPUT A
        left outer join mmkt_rate_exp R1 ON A.RATE_ID_1 = R1.RATE_ID
        left outer join mmkt_rate_exp R2 ON A.RATE_ID_2 = R2.RATE_ID AND R1.TDATE = R2.TDATE
        left outer join mmkt_rate_exp R3 ON A.RATE_ID_3 = R3.RATE_ID AND R1.TDATE = R3.TDATE
        left outer join mmkt_rate_exp R4 ON A.RATE_ID_4 = R4.RATE_ID AND R1.TDATE = R4.TDATE
        left outer join mmkt_rate_exp R5 ON A.RATE_ID_5 = R5.RATE_ID AND R1.TDATE = R5.TDATE
        left outer join mmkt_rate_exp R6 ON A.RATE_ID_6 = R6.RATE_ID AND R1.TDATE = R6.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          AND A.CALC_YN = 'Y'
          AND A.TABLE_NAME = 'MMKT_RATE_EXP'
        '''
        execute(query)

        query = f'''
        insert into STAT_RATE_DATA
                    
        SELECT R1.TDATE, A.RATE_ID_1, A.FACTOR_1, A.RATE_ID_2, A.FACTOR_2, A.RATE_ID_3, A.FACTOR_3, A.RATE_ID_4, A.FACTOR_4, A.RATE_ID_5, A.FACTOR_5, A.RATE_ID_6, A.FACTOR_6,
               NVL(R1.MID * a.factor_1,0) + nvl(R2.MID * a.factor_2,0) + nvl(R3.MID * a.factor_3,0) + 
               nvl(R4.MID * a.factor_4,0) + nvl(R5.MID * a.factor_5,0) + nvl(R6.MID * a.factor_6,0) AS MID
               
        FROM STAT_RATE_INPUT A
        left outer join mmkt_rate R1 ON A.RATE_ID_1 = R1.RATE_ID
        left outer join mmkt_rate R2 ON A.RATE_ID_2 = R2.RATE_ID AND R1.TDATE = R2.TDATE
        left outer join mmkt_rate R3 ON A.RATE_ID_3 = R3.RATE_ID AND R1.TDATE = R3.TDATE
        left outer join mmkt_rate R4 ON A.RATE_ID_4 = R4.RATE_ID AND R1.TDATE = R4.TDATE
        left outer join mmkt_rate R5 ON A.RATE_ID_5 = R5.RATE_ID AND R1.TDATE = R5.TDATE
        left outer join mmkt_rate R6 ON A.RATE_ID_6 = R6.RATE_ID AND R1.TDATE = R6.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          AND A.CALC_YN = 'Y'
          AND A.TABLE_NAME = 'MMKT_RATE'
        '''
        execute(query)

        query = f'''
        INSERT INTO STAT_RATE_DATA
        SELECT R1.TDATE, A.RATE_ID_1, A.FACTOR_1, A.RATE_ID_2, A.FACTOR_2, A.RATE_ID_3, A.FACTOR_3, A.RATE_ID_4, A.FACTOR_4, A.RATE_ID_5, A.FACTOR_5, A.RATE_ID_6, A.FACTOR_6,
               NVL(R1.VAL * a.factor_1,0) + nvl(R2.VAL * a.factor_2,0) + nvl(R3.VAL * a.factor_3,0) + 
               nvl(R4.VAL * a.factor_4,0) + nvl(R5.VAL * a.factor_5,0) + nvl(R6.VAL * a.factor_6,0) AS MID
               
        FROM STAT_RATE_INPUT A
        left outer join mmkt_rate_processed R1 ON A.RATE_ID_1 = R1.RATE_ID
        left outer join mmkt_rate_processed R2 ON A.RATE_ID_2 = R2.RATE_ID AND R1.TDATE = R2.TDATE
        left outer join mmkt_rate_processed R3 ON A.RATE_ID_3 = R3.RATE_ID AND R1.TDATE = R3.TDATE
        left outer join mmkt_rate_processed R4 ON A.RATE_ID_4 = R4.RATE_ID AND R1.TDATE = R4.TDATE
        left outer join mmkt_rate_processed R5 ON A.RATE_ID_5 = R5.RATE_ID AND R1.TDATE = R5.TDATE
        left outer join mmkt_rate_processed R6 ON A.RATE_ID_6 = R6.RATE_ID AND R1.TDATE = R6.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          AND A.CALC_YN = 'Y'
          AND A.TABLE_NAME = 'MMKT_RATE_PROCESSED'
        '''
        execute(query)

        query = f'''
        insert into STAT_RATE_DATA         
        SELECT R1.TDATE, A.RATE_ID_1, A.FACTOR_1, A.RATE_ID_2, A.FACTOR_2, A.RATE_ID_3, A.FACTOR_3, A.RATE_ID_4, A.FACTOR_4, A.RATE_ID_5, A.FACTOR_5, A.RATE_ID_6, A.FACTOR_6,
               NVL(R1.MID * a.factor_1,0) + nvl(R2.MID * a.factor_2,0) + nvl(R3.MID * a.factor_3,0) + 
               nvl(R4.MID * a.factor_4,0) + nvl(R5.MID * a.factor_5,0) + nvl(R6.MID * a.factor_6,0) AS MID
               
        FROM STAT_RATE_INPUT A
        left outer join mmkt_rate_self R1 ON A.RATE_ID_1 = R1.RATE_ID
        left outer join mmkt_rate_exp R2 ON A.RATE_ID_2 = R2.RATE_ID AND R1.TDATE = R2.TDATE
        left outer join mmkt_rate_self R3 ON A.RATE_ID_3 = R3.RATE_ID AND R1.TDATE = R3.TDATE
        left outer join mmkt_rate_exp R4 ON A.RATE_ID_4 = R4.RATE_ID AND R1.TDATE = R4.TDATE
        left outer join mmkt_rate_exp R5 ON A.RATE_ID_5 = R5.RATE_ID AND R1.TDATE = R5.TDATE
        left outer join mmkt_rate_exp R6 ON A.RATE_ID_6 = R6.RATE_ID AND R1.TDATE = R6.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          AND A.CALC_YN = 'N'
          AND A.TABLE_NAME = 'MMKT_RATE_SELF'
          ORDER BY TDATE desc
        '''
        execute(query)

    @staticmethod
    def calc_stat_tr_data(pstart_date, pend_date):

        query = f'''
        delete from STAT_RATE_TR_DATA DATA
        where tdate >= '{pstart_date}' and tdate <= '{pend_date}'
        '''
        execute(query)

        query = f'''
        insert into STAT_RATE_TR_DATA
                    
        SELECT R1.TDATE, 
               A.CCY_1, A.CURVE_ID_1, A.TENOR_1, A.TENOR_MONTH_1, 
               A.CCY_2, A.CURVE_ID_2, A.TENOR_2, A.TENOR_MONTH_2, 
               A.HOLDING_MONTH, A.TR_TYPE,
               (
               (R1.MID + NVL(PV01_1.PV01,0) * (R1.MID - NVL(R1_ROLL.MID,0)) / (A.HOLDING_MONTH / 12 )) -
               NVL((R2.MID + NVL(PV01_2.PV01,0) * (R2.MID - NVL(R2_ROLL.MID,0)) / (A.HOLDING_MONTH / 12 )),0) 
               ) * 10000 AS TOTAL_RETURN
               
        FROM STAT_RATE_TR_INPUT A
        LEFT OUTER JOIN MMKT_RATE_EXP R1 ON A.CURVE_ID_1 = R1.CURVE_ID AND A.TENOR_MONTH_1 = R1.TENOR_MONTH
        LEFT OUTER JOIN MMKT_RATE_EXP R2 ON A.CURVE_ID_2 = R2.CURVE_ID AND A.TENOR_MONTH_2 = R2.TENOR_MONTH                                    AND R1.TDATE = R2.TDATE
        LEFT OUTER JOIN MMKT_RATE_EXP R1_ROLL ON A.CURVE_ID_1 = R1_ROLL.CURVE_ID AND A.TENOR_MONTH_1 - A.HOLDING_MONTH = R1_ROLL.TENOR_MONTH   AND R1.TDATE = R1_ROLL.TDATE
        LEFT OUTER JOIN MMKT_RATE_EXP R2_ROLL ON A.CURVE_ID_2 = R2_ROLL.CURVE_ID AND A.TENOR_MONTH_2 - A.HOLDING_MONTH = R2_ROLL.TENOR_MONTH   AND R1.TDATE = R2_ROLL.TDATE
        LEFT OUTER JOIN MMKT_RATE_PV01 PV01_1 ON A.CCY_1 = PV01_1.CCY AND A.TENOR_MONTH_1 - A.HOLDING_MONTH = PV01_1.TENOR                     AND R1.TDATE = PV01_1.TDATE
        LEFT OUTER JOIN MMKT_RATE_PV01 PV01_2 ON A.CCY_2 = PV01_2.CCY AND A.TENOR_MONTH_2 - A.HOLDING_MONTH = PV01_2.TENOR                     AND R1.TDATE = PV01_2.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          and a.calc_yn = 'Y'
        '''
        execute(query)

        query = f'''
        INSERT INTO STAT_RATE_TR_DATA
        SELECT R1.TDATE, 
               A.CCY_1, A.CURVE_ID_1, A.TENOR_1, A.TENOR_MONTH_1, 
               A.CCY_2, A.CURVE_ID_2, A.TENOR_2, A.TENOR_MONTH_2, 
               A.HOLDING_MONTH, A.TR_TYPE,
               (
               (R1.MID + NVL(PV01_1.PV01,0) * (R1.MID - NVL(R1_ROLL.MID,0)) / (A.HOLDING_MONTH / 12 )) -
               NVL((R2.MID + NVL(PV01_2.PV01,0) * (R2.MID - NVL(R2_ROLL.MID,0)) / (A.HOLDING_MONTH / 12 )),0) 
               ) * 10000 AS TOTAL_RETURN
               
        FROM STAT_RATE_TR_INPUT A
        LEFT OUTER JOIN mmkt_rate_self R1 ON A.CURVE_ID_1 = R1.CURVE_ID AND A.TENOR_MONTH_1 = FIC_NUMERIC_PACK.tenortolen(R1.TENOR_NAME)
        LEFT OUTER JOIN MMKT_RATE_EXP R2 ON A.CURVE_ID_2 = R2.CURVE_ID AND A.TENOR_MONTH_2 = R2.TENOR_MONTH                                    AND R1.TDATE = R2.TDATE
        LEFT OUTER JOIN mmkt_rate_self R1_ROLL ON A.CURVE_ID_1 = R1_ROLL.CURVE_ID AND A.TENOR_MONTH_1 - A.HOLDING_MONTH = FIC_NUMERIC_PACK.tenortolen(R1_ROLL.TENOR_NAME)   AND R1.TDATE = R1_ROLL.TDATE
        LEFT OUTER JOIN MMKT_RATE_EXP R2_ROLL ON A.CURVE_ID_2 = R2_ROLL.CURVE_ID AND A.TENOR_MONTH_2 - A.HOLDING_MONTH = R2_ROLL.TENOR_MONTH   AND R1.TDATE = R2_ROLL.TDATE
        LEFT OUTER JOIN MMKT_RATE_PV01 PV01_1 ON A.CCY_1 = PV01_1.CCY AND A.TENOR_MONTH_1 - A.HOLDING_MONTH = PV01_1.TENOR                     AND R1.TDATE = PV01_1.TDATE
        LEFT OUTER JOIN MMKT_RATE_PV01 PV01_2 ON A.CCY_2 = PV01_2.CCY AND A.TENOR_MONTH_2 - A.HOLDING_MONTH = PV01_2.TENOR                     AND R1.TDATE = PV01_2.TDATE
        
        WHERE R1.TDATE BETWEEN '{pstart_date}' AND '{pend_date}'
          and a.calc_yn = 'N'
        ORDER BY R1.TDATE DESC
        '''
        execute(query)

    @staticmethod
    def calc_stat_rate_data_statistics(pstart_date, pvalue_date, pobservation_period):

        query = f'''
        delete from SPT.STAT_RATE_DATA_STATISTICS
        where tdate = '{pvalue_date}'
          and observation_period = '{pobservation_period}'
        '''
        execute(query)

        query = f'''
        INSERT INTO SPT.STAT_RATE_DATA_STATISTICS 
        
        with static_data as 
        
        (
            select count(*) as cnt, '{pobservation_period}', rate_id_1, factor_1, rate_id_2, factor_2, rate_id_3, factor_3, rate_id_4, factor_4, rate_id_5, factor_5, rate_id_6, factor_6,
                   min(mid) as minimum, max(mid) as maximum, avg(mid) as average, stddev(mid) as stddeviation
            from STAT_RATE_DATA
            where tdate >= '{pstart_date}' and tdate <= '{pvalue_date}'
            
            group by rate_id_1, factor_1, rate_id_2, factor_2, rate_id_3, factor_3, rate_id_4, factor_4, rate_id_5, factor_5, rate_id_6, factor_6
        )
        
        select tdate, cnt, '{pobservation_period}', spot.rate_id_1, spot.factor_1, spot.rate_id_2, spot.factor_2, 
                      spot.rate_id_3, spot.factor_3, spot.rate_id_4, spot.factor_4, spot.rate_id_5, spot.factor_5, spot.rate_id_6, spot.factor_6,
                      spot.mid, stat.average, stat.maximum, stat.minimum, stat.stddeviation
                      
        from STAT_RATE_DATA spot 
        left outer join static_data stat on nvl(spot.rate_id_1,'N') = NVL(stat.rate_id_1,'N') and
                                            nvl(spot.factor_1,0) = NVL(stat.factor_1,0) and
                                            nvl(spot.rate_id_2,'N') = NVL(stat.rate_id_2,'N') and
                                            nvl(spot.factor_2,0) = NVL(stat.factor_2,0) and
                                            nvl(spot.rate_id_3,'N') = NVL(stat.rate_id_3,'N') and  
                                            nvl(spot.factor_3,0) = NVL(stat.factor_3,0) and
                                            nvl(spot.rate_id_4,'N') = NVL(stat.rate_id_4,'N') and 
                                            nvl(spot.factor_4,0) = NVL(stat.factor_4,0) and
                                            nvl(spot.rate_id_5,'N') = NVL(stat.rate_id_5,'N') and  
                                            nvl(spot.factor_5,0) = NVL(stat.factor_5,0) and
                                            nvl(spot.rate_id_6,'N') = NVL(stat.rate_id_6,'N') and 
                                            nvl(spot.factor_6,0) = NVL(stat.factor_6,0)   
                                            
        where spot.tdate = '{pvalue_date}'
        '''
        execute(query)

    @staticmethod
    def calc_stat_rate_tr_data_stat(pstart_date, pvalue_date, pobservation_period):

        query = f'''
        delete from SPT.STAT_RATE_TR_DATA_STATISTICS
        where tdate = '{pvalue_date}'
          and observation_period = '{pobservation_period}'
        '''
        execute(query)

        query = f'''
        INSERT INTO SPT.STAT_RATE_TR_DATA_STATISTICS 
        
        with static_data as
        
        (
        select count(*) as cnt, holding_month, ccy_1, curve_id_1, tenor_1, tenor_month_1, ccy_2, curve_id_2, tenor_2, tenor_month_2,
               min(mid) as minimum, max(mid) as maximum, avg(mid) as average, stddev(mid) as stddeviation
        from STAT_RATE_TR_DATA
        where tdate >= '{pstart_date}' and tdate <= '{pvalue_date}'
        
        group by holding_month, ccy_1, curve_id_1, tenor_1, tenor_month_1, ccy_2, curve_id_2, tenor_2, tenor_month_2
        )
        
        select tdate, cnt, '{pobservation_period}', spot.holding_month, spot.ccy_1, spot.curve_id_1, spot.tenor_1, spot.tenor_month_1, 
                      spot.ccy_2, spot.curve_id_2, spot.tenor_2, spot.tenor_month_2,
                      spot.mid, stat.average, stat.maximum, stat.minimum, stat.stddeviation
                      
        from STAT_RATE_TR_DATA spot 
        left outer join static_data stat on nvl(spot.holding_month,0) = nvl(stat.holding_month,0) and 
                                            nvl(spot.ccy_1,'N') = NVL(stat.ccy_1,'N') and
                                            nvl(spot.curve_id_1,'N') = NVL(stat.curve_id_1,'N') and
                                            nvl(spot.tenor_1,'N') = NVL(stat.tenor_1,'N') and
                                            nvl(spot.tenor_month_1,0) = NVL(stat.tenor_month_1,0) and
                                            nvl(spot.ccy_2,'N') = NVL(stat.ccy_2,'N') and  
                                            nvl(spot.curve_id_2,'N') = NVL(stat.curve_id_2,'N') and
                                            nvl(spot.tenor_2,'N') = NVL(stat.tenor_2,'N') and 
                                            nvl(spot.tenor_month_2,0) = NVL(stat.tenor_month_2,0)
                                            
        where spot.tdate = '{pvalue_date}'
        '''
        execute(query)
