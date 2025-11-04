import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["FicCashFlow", "FicCcyTrade"]


class FicCashFlow:

    @staticmethod
    def get_fund_deal_seq(ccy, fund_code):

        query = f''' select count(*)+1 as cnt from FIC_CASH_FLOW where ccy='{ccy}' and fund_code='{fund_code}' '''
        deal_seq = read_sql(query, server.conn)["CNT"].values[0]

        return deal_seq

    def insert(self, *args):

        if len(args) != 9:
            raise Exception

        deal_seq = args[0]
        val_date = args[1]
        ccy = args[2]
        cpn_amount = args[3]
        bond_code = args[4]
        bond_name = args[5]
        fund_code = args[6]
        trade_source = args[7]
        book_type = args[8]

        deal_seq = self.get_fund_deal_seq(ccy, fund_code) + deal_seq

        query = \
        f'''
        insert into FIC_CASH_FLOW
        values({deal_seq}, {val_date}, '{ccy}', {cpn_amount}, '{bond_code}', '{bond_name}', '{fund_code}', '{trade_source}', {book_type})
        '''
        execute(query)


class FicCcyTrade:

    @staticmethod
    def get_fund_deal_seq(fund_code, bond_code):
        query = \
        f'''
            select count(*)+1 as cnt
            from FIC_CCY_TRADE
            where 1=1
            and fund_code = '{fund_code}'
            and cparty_code = '{bond_code}'
            and trade_source=2
            '''
        deal_seq = read_sql(query, server.conn)["CNT"].values[0]

        return deal_seq

    @staticmethod
    def get_asset_code(fund_code, ccy1, ccy2, val_date, bond_name, deal_seq):

        asset_code = f'''{fund_code}@{ccy1}@{ccy2}@{val_date}@{bond_name}@{deal_seq}'''

        return asset_code

    def insert(self, *args):

        if len(args) != 15:
            raise Exception

        deal_seq = args[0]
        tdate = args[1]
        ccy1 = args[2]
        ccy2 = args[3]
        sell_buy = args[4]
        val_date = args[5]
        notional = args[6]
        ref_rate = args[7]
        ccy_amt = args[8]
        cparty_code = args[9]
        cparty_name = args[10]
        fund_code = args[11]
        asset_code = args[12]
        trade_type = args[13]
        trade_source = args[14]

        deal_seq = self.get_fund_deal_seq(fund_code, cparty_code)
        asset_code = self.get_asset_code(fund_code, ccy1, ccy2, val_date, cparty_name, deal_seq)

        query = \
        f'''
            insert into FIC_CCY_TRADE
            values({deal_seq}, 
                   {tdate}, 
                   '{ccy1}', 
                   '{ccy2}', 
                    {sell_buy}, 
                    {val_date}, 
                    {notional}, 
                    {ref_rate}, 
                    {ccy_amt}, 
                    '{cparty_code}', 
                    '{cparty_name}', 
                    '{fund_code}', 
                    '{asset_code}', 
                    '{trade_type}', 
                    {trade_source}
                    )
            '''
        execute(query)