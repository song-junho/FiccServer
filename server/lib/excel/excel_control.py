import numpy as np
import pandas as pd
from server.lib.excel.xl_display_config import XlStyle, ColumnsDisplayType

class XlDataFrameDisplayType:
    def __init__(self):
        self.table_name = ''
        self.summary = False
        self.is_display_header = True
        self.is_display_index = False

        self.display_columns = []
        self.display_columns_format = {}

        # header style
        self.header_height = 33
        self.header_alignment = XlStyle.HAlignment['CENTER']
        self.header_top_border_style = XlStyle.LineStyle['CONTINUOUS']
        self.header_bottom_border_style = XlStyle.LineStyle['DOUBLE']
        self.header_top_border_weight = XlStyle.BorderWeight['THICK']
        self.header_bottom_border_weight = XlStyle.BorderWeight['THICK']
        self.header_color = XlStyle.Color['GRAY_1']

        # body style
        self.body_row_height = 16
        self.body_vertical_border_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_vertical_border_weight = XlStyle.BorderWeight['THIN']
        self.body_horizontal_border_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_horizontal_border_weight = XlStyle.BorderWeight['THIN']

        # #
        self.body_edge_left_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_edge_left_weight = XlStyle.BorderWeight['THICK']
        self.body_edge_right_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_edge_right_weight = XlStyle.BorderWeight['THICK']
        self.body_edge_top_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_edge_top_weight = XlStyle.BorderWeight['THICK']
        self.body_edge_bottom_style = XlStyle.LineStyle['CONTINUOUS']
        self.body_edge_bottom_weight = XlStyle.BorderWeight['THICK']

        # 선색깔
        self.body_even_color = XlStyle.Color['GRAY_0']
        self.body_odd_color = XlStyle.Color['NULL']

        # summary style
        self.summary_top_border_style = XlStyle.LineStyle['DOUBLE']
        self.summary_bottom_border_style = XlStyle.LineStyle['CONTINUOUS']
        self.summary_top_border_weight = XlStyle.BorderWeight['THICK']
        self.summary_bottom_border_weight = XlStyle.BorderWeight['THICK']
        self.summary_color = XlStyle.Color['GRAY_1']
    def set_default_format(self, df):
        for field in df.columns:
            self.display_columns_format[field] = ColumnsDisplayType()

    def set_format(self, dict_format):
        self.display_columns_format = dict_format


class XlDataFrameDisplayer:
    def __init__(self):
        self.display_type = XlDataFrameDisplayType()
        self.df_data = pd.DataFrame()
        self.df_col_count = 0
        self.df_data_count = 0

        self.dir = ''
        self.file_name = ''

        # 계층 구조 여부
        self.is_hierarchy_group = False

    def set_display_type(self, xl_df_display_type):
        self.display_type = xl_df_display_type

    def set_dataframe(self, df):
        self.df_data = df
        self.df_col_count = df.columns.size
        self.df_data_count = df.index.size
        # self.display_type.set_default_format(df)

    def set_dir(self, str_dir):
        self.dir = str_dir

    def set_file_name(self, file_name):
        self.file_name = file_name

    def clear_table(self, rng):
        rng_expand = rng.expand('table')
        rng_expand.resize(rng_expand.rows.count + 1, rng_expand.columns.count).api.Clear()

    def calc_summary_value(self, col_name, summary_type_dict):
        if type(summary_type_dict) != dict:
            return None

        summary_type = summary_type_dict.get('type')
        if summary_type==None:
            return None

        if summary_type == "WEIGHTED_AVG":
            weighted_bm = summary_type_dict.get('column')
            if weighted_bm == None:
                #raise
                print("가중평균인 경우 weight로 설정할 column을 입력하세요. ex {column: col1}")
                return None
        else:
            weighted_bm = None

        if self.is_hierarchy_group:
            start_col = self.df_data.columns[0]
            index_list = self.df_data[self.df_data[start_col].str[0] == ' '].index
        else:
            index_list = self.df_data.index

        if summary_type == "MAX":
            return max(self.df_data.loc[index_list][col_name].values)
        elif summary_type == "MIN":
            return min(self.df_data.loc[index_list][col_name].values)
        elif summary_type == "SUMMATION":
            return sum(self.df_data.loc[index_list][col_name].values)
        elif summary_type == "AVG":
            return np.average(self.df_data.loc[index_list][col_name].values)
        elif summary_type == "WEIGHTED_AVG":
            return np.average(self.df_data.loc[index_list][col_name].values, weights=self.df_data.loc[index_list][weighted_bm].values)
    def decorate_body(self, rng):

        rng_expand = rng.expand('table')
        if self.display_type.summary == True:
            rng_expand = rng_expand.resize(rng_expand.rows.count+1, rng_expand.columns.count)
        rng_expand.api.Borders(XlStyle.BorderIndex['ALL_LEFT']).LineStyle = self.display_type.body_vertical_border_style
        rng_expand.api.Borders(
            XlStyle.BorderIndex['ALL_TOP']).LineStyle = self.display_type.body_horizontal_border_style

        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_LEFT']).LineStyle = self.display_type.body_edge_left_style
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_RIGHT']).LineStyle = self.display_type.body_edge_right_style
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_TOP']).LineStyle = self.display_type.body_edge_top_style
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_BOTTOM']).LineStyle = self.display_type.body_edge_bottom_style

        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_LEFT']).Weight = self.display_type.body_edge_left_weight
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_RIGHT']).Weight = self.display_type.body_edge_right_weight
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_TOP']).Weight = self.display_type.body_edge_top_weight
        rng_expand.api.Borders(XlStyle.BorderIndex['EDGE_BOTTOM']).Weight = self.display_type.body_edge_bottom_weight

        if self.display_type.is_display_header == True:
            row_num = 1
        else:
            row_num = 0

        while True:

            # 계층 구조 Row 색칠 로직 추가
            if self.is_hierarchy_group:
                if rng.value is not None:
                    if rng.value[0] == ' ':
                        rng.resize(1, self.df_col_count).color = self.display_type.body_odd_color
                    else:
                        rng.resize(1, self.df_col_count).color = self.display_type.body_even_color
                else:
                    break
            else:
                if rng.value is not None:
                    if row_num % 2 == 1:
                        rng.resize(1, self.df_col_count).color = self.display_type.body_even_color
                    else:
                        rng.resize(1, self.df_col_count).color = self.display_type.body_odd_color
                else:
                    break
            row_num += 1
            rng = rng.offset(1, 0)

    def decorate_body_format(self, rng):
        dict_display_format = self.display_type.display_columns_format
        if len(dict_display_format) == 0:
            return 0

        if self.display_type.summary == True:
            cnt_add = 1
        else:
            cnt_add = 0

        ex_range = rng.resize(1, self.df_col_count + cnt_add)
        for col_rng in ex_range:
            if col_rng.value in dict_display_format.keys():
                ex_col_range = col_rng.offset(1, 0).resize(1, self.df_data_count + cnt_add)

    def decorate_column_format(self, rng, format_type):

        if self.display_type.summary == True:
            cnt_add = 2
        else:
            cnt_add = 1

        expand_rng = rng.resize(self.df_data_count + cnt_add, 1)
        expand_rng_without_col = rng.offset(1, 0).resize(self.df_data_count +cnt_add - 1, 1)

        if format_type.LABEL != '':
            rng.value = format_type.LABEL

        if format_type.MAX_LEN is True:

            q_ = list()
            for x in expand_rng.value:
                if x is None:
                    q_.append([x])
                else:
                    i = 0
                    while True:
                        x = x[:len(x)-i]
                        byte_size = len(x.encode('utf-8'))

                        if byte_size <= 48:
                            q_.append([x])
                            break
                        else:
                            i+=1

                        # 20자를 지워도 안되면 그냥 아웃!
                        if i > 20:
                            break

            expand_rng.value = q_

        if format_type.STR_FORMAT != None:
            if format_type.STR_FORMAT == 'yyyy-mm-dd':
                for cll in expand_rng_without_col:
                    if cll.value is not None:
                        cll.value = pd.to_datetime(str(cll.value), format='%Y%m%d')
            expand_rng_without_col.number_format = format_type.STR_FORMAT

        if format_type.WIDTH != None:
            expand_rng.column_width = format_type.WIDTH

        if format_type.ALIGN != None:
            expand_rng_without_col.api.HorizontalAlignment = format_type.ALIGN

        if format_type.TRANSFORM != None:
            print("do something")

        if format_type.LEFT_BORDER_STYLE != None:
            expand_rng.api.Borders(XlStyle.BorderIndex['EDGE_LEFT']).LineStyle = format_type.LEFT_BORDER_STYLE

        if format_type.RIGHT_BORDER_STYLE != None:
            expand_rng.api.Borders(XlStyle.BorderIndex['EDGE_RIGHT']).LineStyle = format_type.RIGHT_BORDER_STYLE

        if format_type.LEFT_BORDER_WEIGHT != None:
            expand_rng.api.Borders(XlStyle.BorderIndex['EDGE_LEFT']).Weight = format_type.LEFT_BORDER_WEIGHT

        if format_type.RIGHT_BORDER_WEIGHT != None:
            expand_rng.api.Borders(XlStyle.BorderIndex['EDGE_RIGHT']).Weight = format_type.RIGHT_BORDER_WEIGHT

        if format_type.FONT != 11:
            expand_rng.api.ShrinkToFit = format_type.FONT

        if format_type.FONT_SHRINK is True:
            expand_rng.api.ShrinkToFit = True

    def decorate_header(self, rng):
        if self.display_type.is_display_header == True:
            rng_expand_right = rng.resize(1, self.df_col_count)
            rng_expand_right.api.HorizontalAlignment = self.display_type.header_alignment
            rng_expand_right.row_height = self.display_type.header_height
            rng_expand_right.color = self.display_type.header_color

            rng_expand_right.api.Borders(
                XlStyle.BorderIndex['EDGE_TOP']).LineStyle = self.display_type.header_top_border_style
            rng_expand_right.api.Borders(
                XlStyle.BorderIndex['EDGE_BOTTOM']).LineStyle = self.display_type.header_bottom_border_style

            rng_expand_right.api.Borders(
                XlStyle.BorderIndex['EDGE_TOP']).Weight = self.display_type.header_top_border_weight
            if self.display_type.header_bottom_border_style != XlStyle.LineStyle['DOUBLE']:
                rng_expand_right.api.Borders(
                    XlStyle.BorderIndex['EDGE_BOTTOM']).Weight = self.display_type.header_bottom_border_weight

    def decorate_summary(self, rng):

        if self.display_type.summary == True:
            decorate_range = rng.offset(self.df_data_count+1,0).resize(1, self.df_col_count)
            decorate_range.color = self.display_type.summary_color

            decorate_range.api.Borders(
                XlStyle.BorderIndex['EDGE_TOP']).LineStyle = self.display_type.summary_top_border_style
            # print(self.display_type.summary_top_border_style)
            decorate_range.api.Borders(
                XlStyle.BorderIndex['EDGE_BOTTOM']).LineStyle = self.display_type.summary_bottom_border_style

            #decorate_range.api.Borders(
            #    XlStyle.BorderIndex['EDGE_TOP']).Weight = self.display_type.summary_top_border_weight
            decorate_range.api.Borders(
                XlStyle.BorderIndex['EDGE_BOTTOM']).Weight = self.display_type.summary_bottom_border_weight


            return 0
        else:
            return 0

    def display_dataframe(self, rng):
        #
        self.clear_table(rng)

        if self.display_type.display_columns == []:
            self.ls_display_column = self.df_data.columns
        else:
            self.ls_display_column = self.display_type.display_column

        #디스플레이할 DataFrame 세팅
        df_display = self.df_data

        #self.display_type.summary 가 True 이면 summary 행 맨 아래에 추가


        # 디스플레이할 데이터 프레임 value들 뿌려주기
        if self.display_type.is_display_header and self.display_type.is_display_index:
            rng.value = df_display

        elif self.display_type.is_display_header and not self.display_type.is_display_index:
            rng.value = [df_display.columns.tolist()] + df_display.values.tolist()

        elif not self.display_type.is_display_header and self.display_type.is_display_index:
            rng.value = [[idx] + list(row) for idx, row in zip(df_display.index, df_display.values)]

        else:
            rng.value = df_display.values

        #
        self.decorate_body(rng)
        for col_rng in rng.expand('right'):
            if col_rng.value in self.display_type.display_columns_format:
                format_type = self.display_type.display_columns_format[col_rng.value]
                #summary 인 경우 데이터 아래에 추가
                if self.display_type.summary == True:
                    value = self.calc_summary_value(col_rng.value, format_type.SUMMARY)
                    col_rng.offset(self.df_data_count+1,0).value = value
                #각 행 데이터 포멧 설정
                self.decorate_column_format(col_rng, format_type)

        self.decorate_header(rng)
        self.decorate_summary(rng)


class XlRangeDisplayer:
    """
    Range 영역을 데코하는 용도
    """

    def line_style(self, cell_range, style_nm, border_nm, border_weight=None):
        style_val = XlStyle.LineStyle[style_nm]
        border_val = XlStyle.BorderIndex[border_nm]
        border_weight = XlStyle.BorderWeight[border_weight]

        cell_range.api.Borders(border_val).LineStyle = style_val

        if border_weight is not None:
            cell_range.api.Borders(border_val).Weight = border_weight

    def range_border_normal(self, cell_range, border_weight='THIN'):

        """
        cell_range에 해당되는 영역 전체 테두리 얇게
        """

        self.line_style(cell_range, 'CONTINUOUS', 'ALL_LEFT', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'ALL_RIGHT', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'ALL_TOP', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'ALL_BOTTOM', border_weight)

    def range_border(self, cell_range, border_weight='THICK'):

        """
        cell_range에 해당되는 영역 외곽 테두리 두껍게
        """

        self.line_style(cell_range, 'CONTINUOUS', 'EDGE_LEFT', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'EDGE_RIGHT', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'EDGE_TOP', border_weight)
        self.line_style(cell_range, 'CONTINUOUS', 'EDGE_BOTTOM', border_weight)