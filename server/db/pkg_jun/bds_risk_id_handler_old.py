import re
import pandas as pd
from ficcserver_connect import *


class RiskIdHandler:
    def __init__(self):
        self.sector_id_dict = {'KRW': self.import_sector_id()}
        self.swap_id_dict = {
            'KRW': {'KRWQ3L': '000'},
            'USD': {'USDASFR': '000'},
        }
        self.tsy_id_dict = {
            'KRW': {'KRWTSY': '000'},
            'USD': {'USDTSY': '000'},
        }
        self.ccs_id_dict = {
            'USD': {'KRWUSD3LSFR': '000'}
        }
        self.TENOR_RE = re.compile(r'^(.*?)(?:_)?(\d+[YM])$')  # curve + optional '_' + tenor (e.g., 1Y, 6M)

    def import_sector_id(self):
        # 섹터 커브 id
        query = \
            f'''    
        SELECT
            MIN(TDATE) AS TDATE, CURVE_ID AS SECTOR_NAME
        FROM 
            MMKT_CURVE_MEMBER
        WHERE CCY = 'KRW' AND CCY2 = 'KRW'
            AND RATE_TYPE = 'BOND'
        GROUP BY CURVE_ID
        ORDER BY TDATE, CURVE_ID
        '''
        df = easily_used.request_query(query)
        df['sector_id'] = (df.index + 1).astype(str).str.zfill(3)
        return dict(zip(df['sector_name'], df['sector_id']))  # {'FINA+': '001', ...}

    def split_rate(self, rate_id: str):
        m = self.TENOR_RE.match(rate_id)
        if not m:
            # 파싱 실패 시, 전체를 curve로 치고 tenor는 빈 값
            return rate_id, ''
        curve_id, tenor_name = m.group(1), m.group(2)
        return curve_id, tenor_name

    def first_value_for_ccy(self, d: dict, ccy: str):
        """
        tsy_id_dict[risk_ccy]나 swap_id_dict[risk_ccy]에서
        '0번째 value'를 유연히 꺼냄:
          - '_default' 키가 있으면 그 값을 사용
          - dict이면 임의의 첫 value(순서 의존성 주의)
          - list/tuple이면 [0]
        없거나 비정상이면 None
        """
        inner = d.get(ccy)
        if inner is None:
            return None
        if isinstance(inner, dict):
            if '_default' in inner:
                return inner['_default']
            try:
                return next(iter(inner.values()))
            except StopIteration:
                return None
        if isinstance(inner, (list, tuple)) and inner:
            return inner[0]
        return None

    def get_mapping(self, d: dict, ccy: str):
        """없어도 빈 dict 반환 (키 조회 편의)."""
        inner = d.get(ccy)
        return inner if isinstance(inner, dict) else {}

    # === 메인 변환 ===
    def expand_rows(self, row):
        risk_ccy = row['risk_ccy']
        rate_id = row['rate_id']
        curve_id, tenor_name = self.split_rate(rate_id)

        sector_map = self.get_mapping(self.sector_id_dict, risk_ccy)
        tsy_map = self.get_mapping(self.tsy_id_dict, risk_ccy)
        swap_map = self.get_mapping(self.swap_id_dict, risk_ccy)
        ccs_map = self.get_mapping(self.ccs_id_dict, risk_ccy)

        rows = []

        def clone_with(risk_id):
            new_row = row.copy()
            new_row['risk_id'] = risk_id
            return new_row

        # 규칙 적용
        if curve_id in sector_map:
            # 메인
            rows.append(clone_with(f"{risk_ccy}CS{sector_map[curve_id]}M{tenor_name}"))
            # 추가 1: BS (tsy 기본값)
            bs_default = self.first_value_for_ccy(self.tsy_id_dict, risk_ccy)
            if bs_default:
                rows.append(clone_with(f"{risk_ccy}BS{bs_default}M{tenor_name}"))
            else:
                rows.append(clone_with("ERROR"))
            # 추가 2: SW (swap 기본값)
            sw_default = self.first_value_for_ccy(self.swap_id_dict, risk_ccy)
            if sw_default:
                rows.append(clone_with(f"{risk_ccy}SW{sw_default}M{tenor_name}"))
            else:
                rows.append(clone_with("ERROR"))

        elif curve_id in tsy_map:
            # 메인
            rows.append(clone_with(f"{risk_ccy}BS{tsy_map[curve_id]}M{tenor_name}"))
            # 추가: SW (swap 기본값)
            sw_default = self.first_value_for_ccy(self.swap_id_dict, risk_ccy)
            if sw_default:
                rows.append(clone_with(f"{risk_ccy}SW{sw_default}M{tenor_name}"))
            else:
                rows.append(clone_with("ERROR"))

        elif curve_id in swap_map:
            # 규칙상: BS + (tsy_id_dict[risk_ccy][curve_id])
            if curve_id in tsy_map:
                rows.append(clone_with(f"{risk_ccy}BS{tsy_map[curve_id]}M{tenor_name}"))
            else:
                rows.append(clone_with("ERROR"))

        elif curve_id in ccs_map:
            rows.append(clone_with(f"{risk_ccy}CC{ccs_map[curve_id]}M{tenor_name}"))

        else:
            rows.append(clone_with("ERROR"))

        return rows

    def rate_to_risk(self, df):
        # 각 row -> 여러 row (list) 로 변환 후 평탄화
        expanded = [out for _, r in df.iterrows() for out in self.expand_rows(r)]

        return pd.DataFrame(expanded)
