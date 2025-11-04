import xlwings as xw
from dataclasses import dataclass, field
from typing import Optional

class XlStyle:
    BorderIndex = {
        'ALL_LEFT': 1,
        'ALL_RIGHT': 2,
        'ALL_TOP': 3,
        'ALL_BOTTOM': 4,
        'DOWN': 5,
        'UP': 6,
        'EDGE_LEFT': 7,
        'EDGE_TOP': 8,
        'EDGE_BOTTOM': 9,
        'EDGE_RIGHT': 10,
        'INSIDE_VERTICAL': 11,
        'INSIDE_HORIZONTAL': 12
    }

    LineStyle = {
        'NULL': None,
        'CONTINUOUS': 1,  # 실선
        'DASH': -4115,
        'DASH_DOT': 4,
        'DASH_DAT_DAT': 5,
        'DOT': -4118,
        'DOUBLE': 9,
        'SLANT_DASH_DOT': 13
    }

    BorderWeight = {
        'HAIRLINE': 1,
        'THIN': 2,
        'MEDIUM': 3,
        'THICK': 4
    }

    HAlignment = {
        'GENERAL': xw.constants.HAlign.xlHAlignGeneral,
        'LEFT': xw.constants.HAlign.xlHAlignLeft,
        'CENTER': xw.constants.HAlign.xlHAlignCenter,
        'RIGHT': xw.constants.HAlign.xlHAlignRight,
        'FILL': xw.constants.HAlign.xlHAlignFill,
        'JUSTIFY': xw.constants.HAlign.xlHAlignJustify
    }

    VAlignment = {
        'TOP': -4160,
        'CENTER': -4108,
        'BOTTOM': -4107,
        'JUSTIFY': -4130
    }

    Color = {
        'NULL': None,
        'BLACK': (0, 0, 0),
        'WHITE': (255, 255, 255),
        'GRAY_0': (225, 225, 225),
        'GRAY_1': (190, 190, 190),
        'GRAY_2': (180, 180, 180)
    }

    XlFormat = {
        'NUMBER_ACCOUNT': '_ ₩* #,##0_ ;_ ₩* -#,##0_ ;_ ₩* "-"_ ;_ @_',
        'NUMBER_KRW': '\#,##0',
        'NUMBER_USD': '$#.##0.00',
        'NUMBER_BP': '[<0](#,##0.0);[=0]-;#,##0.0',  # BP
        'NUMBER_DUR': '[<0](#,##0.00);[=0]-;#,##0.00',  # DUR
        'NUMBER_PERCENT': '[<0](#,##0.000);[=0]  ;#,##0.000',  # Percent
        'NUMBER_NOTIONAL': '[<0](#,##0) ;[=0]  ; #,##0',  # Decimal
        'NUMBER_NOTIONAL_CHG': '[<0](#,##0) ;[=0]  ; #,##0',  # Decimal
        'DATE_FDATE10': 'yyyy-mm-dd'
    }

class SummaryType:
    AVG = "AVG"
    W_AVG = "WEIGHTED_AVG"
    SUMMATION = 'SUMMATION'
    MAX = "MAX"
    MIN = "MIN"

@dataclass
class ColumnsDisplayType:
    LABEL: Optional[str] = field(default="")
    STR_FORMAT: Optional[str] = field(default=None)
    WIDTH: Optional[int] = field(default=None)
    ALIGN: Optional[str] = field(default=None)
    TRANSFORM: Optional[int] = field(default=None)
    LEFT_BORDER_STYLE: Optional[str] = field(default=None)
    RIGHT_BORDER_STYLE: Optional[str] = field(default=None)
    LEFT_BORDER_WEIGHT: Optional[str] = field(default=None)
    RIGHT_BORDER_WEIGHT: Optional[str] = field(default=None)
    SUMMARY: Optional[dict] = field(default=None)
    FONT: Optional[int] = field(default=11)
    FONT_SHRINK: Optional[bool] = field(default=False)
    MAX_LEN: Optional[bool] = field(default=False)  # WIDTH에 str 길이를 제한한다.