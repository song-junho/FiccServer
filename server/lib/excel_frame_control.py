import xlwings as xw


class ExcelFrameControl:
    """
    Excel Layout 생성 클래스

    """

    def __init__(self, file_path, sheet_name):
        self.wb = xw.Book(file_path)
        self.ws = self.wb.sheets[sheet_name]

        self.format_style = {
            'account': '[<0](#,##0);[=0] '';#,##0'
        }

        self.color_style = {
            'white': (255, 255, 255)
            , 'gray_0': (181, 181, 181)
            , 'gray_1': (211, 211, 211)
        }

        self.line_convention = {

            "line_style": {
                "실선": 1
                , "점선": 2
                , "두줄테두리": 9
            }, "line_border": {

                "all_left": 1
                , "all_right": 2
                , "all_top": 3
                , "all_bottom": 4
                , "diagonal_down": 5
                , "diagonal_up": 6

                , "left": 7
                , "top": 8
                , "bottom": 9
                , "right": 10

                , "vertical": 11
                , "horizontal": 12
            }

        }

    def line_style(self, cell_range, style_nm, border_nm, weight=None):
        style_val = self.line_convention["line_style"][style_nm]
        border_val = self.line_convention["line_border"][border_nm]

        self.ws.range(cell_range).api.Borders(border_val).LineStyle = style_val

        if weight is not None:
            self.ws.range(cell_range).api.Borders(border_val).Weight = weight

    def range_border(self, cell_range, weight=3):
        """
        cell_range에 해당되는 영역 외곽 테두리 두껍게 (약간 이해 안됨)
        """

        self.line_style(cell_range, '실선', 'left', weight)
        self.line_style(cell_range, '실선', 'right', weight)
        self.line_style(cell_range, '실선', 'top', weight)
        self.line_style(cell_range, '실선', 'bottom', weight)

    def range_border_normal(self, cell_range, weight=2):
        """
        cell_range에 해당되는 영역 전체 테두리 얇게
        """

        self.line_style(cell_range, '실선', 'all_left', weight)
        self.line_style(cell_range, '실선', 'all_right', weight)
        self.line_style(cell_range, '실선', 'all_top', weight)
        self.line_style(cell_range, '실선', 'all_bottom', weight)

    def range_number_format(self, cell_range, style='account'):
        """
        cell_range에 해당되는 영역 숫자 format 정의
        """

        self.ws.range(cell_range).number_format = self.format_style[style]

    def range_background_color(self, cell_range, color='white'):
        """
        cell_range에 해당되는 영역 background 색상 정의
        """

        self.ws.range(cell_range).color = self.color_style[color]