from server.db.query_pkg.fic_close_write import FicCloseWrite
from server.db.query_pkg.fic_close_read import FicCloseRead
from server.db.query_pkg.fic_book_misc import FicBookMisc
from server.lib.sub_module import DateHandler, MDateHandler
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used
from server.db.ficc_sql import read_sql, execute

from datetime import datetime
import pandas as pd
import server


class GenCpnAndFixingCpn(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def load_bond_cpn(self):

        def is_short_coupon(issue_date, end_date, cpn_freq):

            month_len = 12 * (end_date.year - issue_date.year) + (end_date.month - issue_date.month)
            cpn_month = 12 / cpn_freq

            if month_len % cpn_month != 0:
                return True
            else:
                return False

        def adjusted_krw_bond_cpn_dcb(issue_date, end_date, dcb, cpnfreq):
            '''
            '1) issue date, end date의 day가 다른 경우
            '-> 둘 중 하나가 end of month인지 체크, 해당되는 경우에만 short coupon인지 아닌지 체크
            'end of month이면서 short coupon이 아닌 경우 기존 DCB / 이외의 경우 전부 ACT/365로 처리.
            '2) issue date, end date의 day가 같은 경우
            '-> short coupon인지 아닌지 체크, short coupon이면 ACT/365 처리 / 나머지는 전부 기존 DCB로 처리

            '이자지급주기가 월단위 미만인 경우(ex) 1일, 1주일, 2주일 등) 제대로 동작하지 않음.
            '''
            #여기가 아직 이해가 안된다. short cpn인 경우 dbc=1로 만들어주는건데... short cpn인걸 인지하는 로직을 다시 만들자.
            '''
            if issue_date != end_date:
                if MDateHandler().is_eom(issue_date, 0) or MDateHandler().is_eom(end_date, 0):
                    if is_short_coupon(issue_date, end_date, cpnfreq):
                        return 1
                    else:
                        return dcb
                else:
                    return 1
            else:
                if is_short_coupon(issue_date, end_date, cpnfreq):
                    return 1
                else:
                    return dcb
            '''
            if is_short_coupon(issue_date, end_date, cpnfreq):
                return 1
            else:
                return dcb

        alternative_frn_info = FicCloseRead().get_alternative_frn_info()
        new_bond_conv = FicBookMisc().get_new_bond_conv(self.close_date)

        for j, rows in new_bond_conv.iterrows():

            if rows["CPNFREQ"] > 0:
                bond_code = rows["BOND_CODE"]
                date_cls = easily_used.get_date_cls(rows["CCY"])

                df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, rows["ISSUEDATE"], rows["MTYDATE"], rows["CPNFREQ"], 1, rows["DCB"], rows["RESETLAG"], 0,
                              0, 0, rows["FROMEND"], rows["LONGPERIOD"], rows["EOM"])

                for i, row_cpn_date in df_cpn_date.iterrows():

                    insert_data = {"fix_date": row_cpn_date["cpnfixdate"].strftime("%Y%m%d"),
                                   "start_date": row_cpn_date["cpnstartdate"].strftime("%Y%m%d"),
                                   "end_date": row_cpn_date["cpnenddate"].strftime("%Y%m%d"),
                                   "pay_date": row_cpn_date["cpndate"].strftime("%Y%m%d"),
                                   "bond_code": rows["BOND_CODE"]}

                    if alternative_frn_info["BOND_CODE"] is not None:
                        insert_data["rate_id"] = rows["CPNRATEID"]
                    else:
                        insert_data["rate_id"] = alternative_frn_info["RATE_ID"]

                    if bond_code[:2] == "KR" and (bond_code[3] >= "0" or bond_code[3] <= "9"):
                        insert_data["dcb"] = adjusted_krw_bond_cpn_dcb(row_cpn_date["cpnstartdate"], row_cpn_date["cpnenddate"], rows["DCB"], rows["CPNFREQ"])
                    else:
                        insert_data["dcb"] = rows["DCB"]

                    insert_data["mult"] = rows["MULTMARGIN"]
                    insert_data["add"] = rows["ADDMARGIN"]

                    if rows["CPNTYPE"] == 1:
                        insert_data["rate"] = rows["CPNRATE"]
                    elif i == 0 and len(alternative_frn_info) > 0 :
                        initial_rate = alternative_frn_info.loc[alternative_frn_info["BOND_CODE"] == bond_code, "INITIAL_RATE"].values[0] if bond_code in alternative_frn_info["BOND_CODE"].to_list() else None
                        if (initial_rate == 0) or (initial_rate is None):
                            insert_data["rate"] = 0
                        else:
                            insert_data["rate"] = (initial_rate - rows["ADDMARGIN"]) / rows["MULTMARGIN"]
                    else:
                        insert_data["rate"] = 0

                    insert_data["seq"] = i

                    FicCloseWrite().ccy_bondcpn_load(insert_data)

                for bond_code in alternative_frn_info["BOND_CODE"]:
                    initial_rate = alternative_frn_info.loc[alternative_frn_info["BOND_CODE"] == bond_code, "INITIAL_RATE"].values[0]
                    if not ((initial_rate == 0) or (initial_rate is None)):
                        add_margin = alternative_frn_info.loc[alternative_frn_info["BOND_CODE"] == bond_code, "ADD_MARGIN"].values[
                            0]
                        mult_margin = alternative_frn_info.loc[alternative_frn_info["BOND_CODE"] == bond_code, "MULT_MARGIN"].values[
                            0]
                        first_rate = (initial_rate - add_margin) / mult_margin

                        FicCloseWrite().update_coupon_rate(bond_code, first_rate, 1)

    def tb_ratefix(self, ccy=".", rate_id="."):

        FicCloseWrite().tb_rate_fix(MDateHandler().day_add(pd.to_datetime(self.close_date), -5, 1).strftime("%Y%m%d"), self.close_date, ccy, rate_id)
        FicCloseWrite().payment_cal(self.close_date)

    def fixing_bond_cpn(self):
        query = \
            f'''
            update fic_bond_cpn cpn
            set cpn.fixing_rate = (
                select mid
                from mmkt_rate r
                where r.tdate = cpn.fixing_date and r.rate_id = cpn.rate_id
            )
            where 1=1
              and bond_code in (select bond_code from fic_bond_book where tdate ='{self.close_date}' and notional <> 0 AND FUND_CODE NOT LIKE '%AA%')
              and rate_id <> 'FIXED'
              AND FIXING_DATE <= '{self.close_date}'
              AND FIXING_DATE >= '20150225'
              AND (FIXING_RATE = 0 or  FIXING_RATE is null) 
            '''
        execute(query)

    def reset_alternative_frn_initial_fixing_rate(self):

        alternative_frn_info = FicCloseRead().get_alternative_frn_info()
        alternative_frn_initial_pay_info = FicCloseRead().get_alternative_frn_initial_pay_info()

        for i, rows in alternative_frn_initial_pay_info.iterrows():

            bond_code = rows["BOND_CODE"]

            initial_rate = \
            alternative_frn_info.loc[alternative_frn_info["BOND_CODE"] == bond_code, "INITIAL_RATE"].values[0]

            if not ((initial_rate == 0) or (initial_rate is None)):
                fixing_rate = (initial_rate - rows["ADD_MARGIN"]) / rows["MULT_MARGIN"]

                query=\
                f'''
                UPDATE FIC_BOND_CPN
                SET FIXING_RATE = {fixing_rate}
                WHERE
                    BOND_CODE = '{bond_code}' AND
                    PAY_DATE = '{rows["PAY_DATE"]}'
                '''
                execute(query)

    def run(self, **kwargs):

        super().run()
        try:
            self.load_bond_cpn()
            self.tb_ratefix()
            self.reset_alternative_frn_initial_fixing_rate()
            self.fixing_bond_cpn()
        except Exception as e:
            self.fail(e)

        self.success()
