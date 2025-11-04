import pandas as pd
from server.lib.excel import book_report_funcs
import server

class HierarchyRefactor:

    def __init__(self, list_std_col, list_sort=None, t_date=None, group_name=None):

        self.t_date = server.close_date if t_date is None else t_date

        if list_sort is None:
            list_sort = ['notional', 'dv01']

        self.list_std_col = list_std_col
        self.list_sort = list_sort

        self.group_name = group_name  # CP/STB 인 경우 tenor를 달리하기 위해

        self.q_ = list()

    @staticmethod
    def get_df_smp(df, std_col, group_nm):
        """
        sampling된 데이터 반환
        """

        if std_col == 'issuer_nm':
            df_smp = df.loc[df['main_issuer'] == group_nm]
        elif std_col == 'sector_nm':
            df_smp = df.loc[df['bond_sector'] == group_nm]
        else:
            df_smp = df.loc[df[std_col] == group_nm]

        return df_smp

    def get_list_std_value(self, df, std_col):

        """
        기준 칼럼 내 Unique한 데이터 리스트 반환
        ('notional', 'dv01') 내림차순으로!!
        """

        if std_col in ['issuer_nm', 'issuer_name']:
            df.loc[:, 'main_issuer'] = df.apply(lambda x: x.issuer_name if x.asset_holder == '' else x.asset_holder,
                                                axis=1)
            list_std_value = df.groupby('main_issuer').sum().sort_values(self.list_sort, ascending=False).index

        elif std_col == 'sector_nm':
            list_std_value = df.groupby('bond_sector').sum().sort_values(self.list_sort, ascending=False).index
        elif std_col == 'credit_grade':
            list_std_value = df.sort_values('credit_score', ascending=False).drop_duplicates(std_col)[std_col].to_list()
        else:
            list_std_value = df.groupby(std_col).sum().sort_values(self.list_sort, ascending=False).index

        return list(list_std_value)

    def run(self, df, list_std_col):
        """
        재귀함수 적용
        """

        for i, std_col in enumerate(list_std_col):

            # 기준 칼럼에 해당되는 data값들
            list_group_type = self.get_list_std_value(df, std_col)

            for group_nm in list_group_type:

                df_smp = self.get_df_smp(df, std_col, group_nm)

                # 1. stat_table 생성
                df_stat = book_report_funcs.get_stat_table(df_smp)
                df_stat['hierarchy'] = len(self.list_std_col) - self.list_std_col.index(std_col)

                df_stat['std_col'] = self.list_std_col.index(std_col) * ' ' + group_nm.replace(' ', '')
                cols = ['std_col'] + [col for col in df_stat.columns if col != 'std_col']
                df_stat = df_stat[cols]

                # 2. tenor_booke table 생성
                df_tenor = book_report_funcs.get_tenor_booked_table(self.t_date
                                                                    , df_smp
                                                                    , std_col='notional'
                                                                    , list_tenor_nm=['1W', '2W', '3W', '1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y'] if self.group_name in ['CP/STB'] else None)

                # 3. 옆으로 붙이기
                df_concat = pd.concat([df_stat, df_tenor], axis=1)

                # 4. 계층 컬럼 채우기
                h_col = 'h_' + str(len(self.list_std_col) - self.list_std_col.index(std_col))

                self.q_.append(df_concat)

                # 재귀
                if len(list_std_col) > 1:
                    self.run(df_smp, list_std_col[i + 1:])

            if std_col == self.list_std_col[0]:
                break

    def get_hierarchy_data(self):

        return pd.concat(self.q_)