import pandas as pd
import numpy as np
import re
from ficcserver_connect import *
import bds_import
from typing import Union, Iterable
from dataset import Dataset


# class RiskIdHandler2(Dataset):
#     def __init__(self):
#         self.ids = {'ccy_id', 'ctype_id', 'rtype_id', 'tenor_id', 'curve_code'}
#         self.upload({
#             'ref_curve': pd.DataFrame(columns=['ccy_id', 'ctype_id', 'curve_code', 'curve_id']),
#             # KRW, CREDIT, 001, KRWTSY
#             'ref_ccy': pd.DataFrame(columns=['ccy_id', 'ccy_code']),
#             # KRW, 100
#             'ref_ctype' : pd.DataFrame(columns=['ctype_id', 'ctype_code']),
#             # CREDIT, 02
#             'ref_rtype': pd.DataFrame(columns=['rtype_id', 'rtype_code']),
#             # CS, 22
#             'ref_tenor': pd.DataFrame(columns=['tenor_id', 'tenor_code']),
#             # 03Y, 036
#             # 'ref_risk': pd.DataFrame(columns=['ccy_id', 'rtype_id', 'tenor_id', 'risk_id', 'risk_code'])
#             # KRW, CS, KRWCS001M01Y, 100220011012
#         })
#         self.ccy_dict = {
#             'KRW': 100,
#             'USD': 101,
#             'EUR': 102,
#             'GBP': 103,
#             'CHF': 104,
#             'JPY': 105,
#             'CNH': 106,
#             'HKD': 107,
#             'AUD': 108,
#         }
#         self.ctype_dict = {
#             'SWAP': 20,
#             'TSY': 21,
#             'CREDIT': 22,
#             'CCBASIS': 30,
#             'FUTPRC': 31,
#             'EQPRC': 40,
#             'FXRATE': 50,
#             'NEWDEAL': 60,
#             'RESIDUAL': 70
#         }
#         self.ctor_matrix = np.eye(len(self.ctype_dict))
#
#         self.rtype_dict = {
#             'CR': 10,
#             'RL': 11,
#             'SW': 20,
#             'BS': 21,
#             'CS': 22,
#             'CC': 30,
#             'FT': 31,
#             'EQ': 40,
#             'FX': 50,
#             'ND': 60,
#             'RE': 70,
#         }
#         df = pd.DataFrame(list(self.ccy_dict.items()), columns=['ccy_id', 'ccy_code'])
#         self.update.ref_ccy(df)
#         df = pd.DataFrame(list(self.rtype_dict.items()), columns=['rtype_id', 'rtype_code'])
#         self.update.ref_rtype(df)
#         self.update_ref_curve()
#
#     def update_ref_curve(self):
#         df = bds_import.fut_id('KRW', to_dict=False)
#         df['ccy_id'] = 'KRW'
#         df['ctype_id'] = 'FUTPRC'
#         self.ref_curve.update(df)
#         df = bds_import.fut_id('USD', to_dict=False)
#         df['ccy_id'] = 'USD'
#         df['ctype_id'] = 'FUTPRC'
#         self.ref_curve.update(df)
#         df = bds_import.sector_id('KRW', to_dict=False)
#         df['ccy_id'] = 'KRW'
#         df['ctype_id'] = 'CREDIT'
#         self.ref_curve.update(df)
#         df = pd.DataFrame([{
#             'ccy_id': 'USD',
#             'ctype_id': 'CREDIT',
#             'curve_id': 'RPAA-',
#             'curve_code': '999'
#         }])
#         self.ref_curve.update(df)
#         df = pd.DataFrame([{
#             'ccy_id': ['KRW', 'KRW', 'USD'],
#             'ctype_id': ['SWAP', 'SWAP', 'SWAP'],
#             'curve_id': ['KRWQ3L', 'KRWCD', 'USDASFR'],
#             'curve_code': ['000', '000', '000']
#         }])
#         self.ref_curve.update(df)
#         df = pd.DataFrame([{
#             'ccy_id': ['KRW', 'USD'],
#             'ctype_id': ['TSY', 'TSY'],
#             'curve_id': ['KRWTSYM', 'USDTSY'],
#             'curve_code': ['000', '000']
#         }])
#         self.ref_curve.update(df)
#         df = pd.DataFrame([{
#             'ccy_id': ['USD'],
#             'ctype_id': ['CCBASIS'],
#             'curve_id': ['KRWUSD3LSFR'],
#             'curve_code': ['000']
#         }])
#         self.ref_curve.update(df)


class RiskIdHandler:
    def __init__(self):
        self.fut_id_dict = {
            'KRW': bds_import.fut_id('KRW'),
            'USD': bds_import.fut_id('USD'),
        }
        self.eq_id_dict = {
            'KRW': bds_import.eq_id('KRW')
        }
        self.sector_id_dict = {
            'KRW': bds_import.sector_id('KRW'),
            'USD': bds_import.sector_id('USD'),
        }
        self.sector_id_dict['KRW']['FINAAA'] = '999'
        self.sector_id_dict['USD']['RPAA-'] = '999'
        self.swap_id_dict = {
            'KRW': {'KRWQ3L': '000', 'KRWCD': '000'},
            'USD': {'USDASFR': '000'},
        }
        # KRWTSYM : 국통 혼합
        self.tsy_id_dict = {
            'KRW': {'KRWTSYM': '000'},
            'USD': {'USDTSY': '000'},
        }
        self.ccs_id_dict = {
            'USD': {'KRWUSD3LSFR': '000'}
        }
        self.risk_ccy_dict = {
            'KRW': 100,
            'USD': 101,
            'EUR': 102,
            'GBP': 103,
            'CHF': 104,
            'JPY': 105,
            'CNH': 106,
            'HKD': 107,
            'AUD': 108,
        }
        self.risk_type_dict = {
            'CR': 10,
            'RL': 11,
            'SW': 20,
            'BS': 21,
            'CS': 22,
            'CC': 30,
            'FT': 31,
            'EQ': 40,
            'FX': 50,
            'ND': 60,
            'RE': 70,
        }
        self.risk_ccy_dict2 = self.rev_dict(self.risk_ccy_dict)
        self.risk_type_dict2 = self.rev_dict(self.risk_type_dict)

    def rev_dict(self, d, n=1):
        if n == 1:
            return {v: k for k, v in d.items()}
        elif n == 2:
            return {outer_k: {v: k for k, v in inner.items()} for outer_k, inner in d.items()}

    def dict_to_df(self, d, colname):
        """중첩 dict → DataFrame(curve_id, risk_ccy, code) 변환"""
        rows = []
        for ccy, mapping in d.items():
            for curve, code in mapping.items():
                rows.append((ccy, curve, code))
        return pd.DataFrame(rows, columns=['risk_ccy', 'curve_id', colname])

    def first_value_for_ccy(self, d, out_col):
        """dict에서 각 risk_ccy의 첫 value 추출"""
        rows = []
        for ccy, mapping in d.items():
            if '_default' in mapping:
                rows.append((ccy, mapping['_default']))
            else:
                rows.append((ccy, next(iter(mapping.values()))))
        return pd.DataFrame(rows, columns=['risk_ccy', out_col])

    def first_key_for_ccy(self, d, out_col):
        rows = []
        for ccy, mapping in d.items():
            if isinstance(mapping, dict) and mapping:
                rows.append((ccy, next(iter(mapping.keys()))))
        return pd.DataFrame(rows, columns=['risk_ccy', out_col])

    def transform_risk(self, df: pd.DataFrame):
        df = df.copy()

        # 1. rate_id 파싱
        df[['curve_id', 'tenor']] = df['rate_id'].str.extract(r'^(.*?)(?:_)?(\d+[YM])$')

        # 2. 매핑용 DF 준비
        sector_df = self.dict_to_df(self.sector_id_dict, 'sector_code')
        tsy_df = self.dict_to_df(self.tsy_id_dict, 'tsy_code')
        swap_df = self.dict_to_df(self.swap_id_dict, 'swap_code')
        ccs_df = self.dict_to_df(self.ccs_id_dict, 'ccs_code')

        bs_default_df = self.first_value_for_ccy(self.tsy_id_dict, 'bs_default')
        sw_default_df = self.first_value_for_ccy(self.swap_id_dict, 'sw_default')

        # 3. join으로 코드 매핑
        df = df.merge(sector_df, on=['risk_ccy', 'curve_id'], how='left')
        df = df.merge(tsy_df, on=['risk_ccy', 'curve_id'], how='left')
        df = df.merge(swap_df, on=['risk_ccy', 'curve_id'], how='left')
        df = df.merge(ccs_df, on=['risk_ccy', 'curve_id'], how='left')
        df = df.merge(bs_default_df, on='risk_ccy', how='left')
        df = df.merge(sw_default_df, on='risk_ccy', how='left')

        # 4. 조건별 risk_id 생성
        dfs_out = []

        # CASE 1: sector
        mask = df['sector_code'].notna()
        if mask.any():
            base = df[mask]
            dfs_out.append(base.assign(risk_id=base['risk_ccy'] + 'CS' + base['sector_code'] + 'M' + base['tenor']))
            dfs_out.append(base.assign(risk_id=np.where(base['bs_default'].notna(),
                                                        base['risk_ccy'] + 'BS' + base['bs_default'] + 'M' + base[
                                                            'tenor'],
                                                        'ERROR')))
            dfs_out.append(base.assign(risk_id=np.where(base['sw_default'].notna(),
                                                        base['risk_ccy'] + 'SW' + base['sw_default'] + 'M' + base[
                                                            'tenor'],
                                                        'ERROR')))

        # CASE 2: tsy only
        mask = df['sector_code'].isna() & df['tsy_code'].notna()
        if mask.any():
            base = df[mask]
            dfs_out.append(base.assign(risk_id=base['risk_ccy'] + 'BS' + base['tsy_code'] + 'M' + base['tenor']))
            dfs_out.append(base.assign(risk_id=np.where(base['sw_default'].notna(),
                                                        base['risk_ccy'] + 'SW' + base['sw_default'] + 'M' + base[
                                                            'tenor'],
                                                        'ERROR')))

        # CASE 3: swap only
        mask = df['sector_code'].isna() & df['tsy_code'].isna() & df['swap_code'].notna()
        if mask.any():
            base = df[mask]
            dfs_out.append(base.assign(risk_id=base['risk_ccy'] + 'SW' + base['swap_code'] + 'M' + base['tenor']))

        # CASE 4: ccs only
        mask = df['sector_code'].isna() & df['tsy_code'].isna() & df['swap_code'].isna() & df['ccs_code'].notna()
        if mask.any():
            base = df[mask]
            dfs_out.append(base.assign(risk_id=base['risk_ccy'] + 'CC' + base['ccs_code'] + 'M' + base['tenor']))

        # CASE 5: ERROR
        mask = df['sector_code'].isna() & df['tsy_code'].isna() & df['swap_code'].isna() & df['ccs_code'].isna()
        if mask.any():
            dfs_out.append(df[mask].assign(risk_id='ERROR'))

        # 5. 결과 결합
        return pd.concat(dfs_out, ignore_index=True)

    def transform_mkt(self, df: pd.DataFrame):
        df = df.copy()

        # 1. rate_id 파싱
        df[['curve_id', 'tenor']] = df['rate_id'].str.extract(r'^(.*?)(?:_)?(\d+[YM])$')

        # 2. 매핑용 DF 준비
        sector_df = self.dict_to_df(self.sector_id_dict, 'sector_code')
        tsy_df = self.dict_to_df(self.tsy_id_dict, 'tsy_code')
        swap_df = self.dict_to_df(self.swap_id_dict, 'swap_code')
        ccs_df = self.dict_to_df(self.ccs_id_dict, 'ccs_code')

        tsy_default_df = self.first_key_for_ccy(self.tsy_id_dict, 'tsy_default')
        swap_default_df = self.first_key_for_ccy(self.swap_id_dict, 'swap_default')

        # 3. join으로 코드 매핑
        work = df.merge(sector_df, on=['risk_ccy', 'curve_id'], how='left') \
            .merge(tsy_df, on=['risk_ccy', 'curve_id'], how='left') \
            .merge(swap_df, on=['risk_ccy', 'curve_id'], how='left') \
            .merge(ccs_df, on=['risk_ccy', 'curve_id'], how='left') \
            .merge(tsy_default_df, on='risk_ccy', how='left') \
            .merge(swap_default_df, on='risk_ccy', how='left')

        # 4. 베이스라인 mkt_value 계산용 (동일 date,risk_ccy,tenor에서 디폴트커브의 값)
        base_ref = df[['date', 'risk_ccy', 'tenor', 'curve_id', 'mkt_value']]

        # (a) sector 케이스에서 뺄 값: default_tsy_curve 행의 mkt_value
        base_tsy = work[['date', 'risk_ccy', 'tenor', 'tsy_default']].drop_duplicates()
        base_tsy = base_tsy.merge(
            base_ref.rename(columns={'curve_id': 'curve_id_ref', 'mkt_value': 'base_tsy_value'}),
            left_on=['date', 'risk_ccy', 'tenor', 'tsy_default'],
            right_on=['date', 'risk_ccy', 'tenor', 'curve_id_ref'],
            how='left'
        )[['date', 'risk_ccy', 'tenor', 'base_tsy_value']]

        work = work.merge(base_tsy, on=['date', 'risk_ccy', 'tenor'], how='left')

        # (b) tsy 케이스에서 뺄 값: default_swap_curve 행의 mkt_value
        base_swap = work[['date', 'risk_ccy', 'tenor', 'swap_default']].drop_duplicates()
        base_swap = base_swap.merge(
            base_ref.rename(columns={'curve_id': 'curve_id_ref', 'mkt_value': 'base_swap_value'}),
            left_on=['date', 'risk_ccy', 'tenor', 'swap_default'],
            right_on=['date', 'risk_ccy', 'tenor', 'curve_id_ref'],
            how='left'
        )[['date', 'risk_ccy', 'tenor', 'base_swap_value']]

        work = work.merge(base_swap, on=['date', 'risk_ccy', 'tenor'], how='left')

        dfs_out = []

        # sector
        mask = work['sector_code'].notna()
        if mask.any():
            base = work[mask]
            dfs_out.append(
                base.assign(
                    risk_id=base['risk_ccy'] + 'CS' + base['sector_code'] + 'M' + base['tenor'],
                    mkt_value=base['mkt_value'] - base['base_tsy_value']
                )
            )

        # tsy
        mask = work['tsy_code'].notna()
        if mask.any():
            base = work[mask]
            dfs_out.append(
                base.assign(
                    risk_id=base['risk_ccy'] + 'BS' + base['tsy_code'] + 'M' + base['tenor'],
                    mkt_value=base['mkt_value'] - base['base_swap_value']
                )
            )

        # swap
        mask = work['swap_code'].notna()
        if mask.any():
            base = work[mask]
            dfs_out.append(
                base.assign(
                    risk_id=base['risk_ccy'] + 'SW' + base['swap_code'] + 'M' + base['tenor']
                    # mkt_value 원값 유지
                )
            )

        # ccs
        mask = work['ccs_code'].notna()
        if mask.any():
            base = work[mask]
            dfs_out.append(
                base.assign(
                    risk_id=base['risk_ccy'] + 'CC' + base['ccs_code'] + 'M' + base['tenor']
                    # mkt_value 원값 유지
                )
            )

        # 최종 합치기
        return pd.concat(dfs_out, ignore_index=True)

    def fut_to_risk_id(self, x):
        # 코드명 -> (통화, 코드) 역맵 생성
        rev = {name: (ccy, code) for ccy, m in self.fut_id_dict.items() for name, code in m.items()}

        def one(v):
            if v in rev:
                ccy, code = rev[v]
                return f"{ccy}FT{code}M0Y"
            else:
                print(f"[경고] 코드명 '{v}'을(를) 찾을 수 없습니다. → NaN으로 처리합니다.")
                return np.nan

        if isinstance(x, pd.Series):
            return x.map(one)
        if isinstance(x, (list, tuple)):
            return [one(v) for v in x]
        return one(x)

    def eq_to_risk_id(self, x):
        # 코드명 -> (통화, 코드) 역맵 생성
        rev = {name: (ccy, code) for ccy, m in self.eq_id_dict.items() for name, code in m.items()}

        def one(v):
            if v in rev:
                ccy, code = rev[v]
                return f"{ccy}EQ{code}M0Y"
            else:
                print(f"[경고] 코드명 '{v}'을(를) 찾을 수 없습니다. → NaN으로 처리합니다.")
                return np.nan

        if isinstance(x, pd.Series):
            return x.map(one)
        if isinstance(x, (list, tuple)):
            return [one(v) for v in x]
        return one(x)

    def risk_id_to_n(self, risk_ids: Union[str, Iterable, "pd.Series"]) -> Union[int, list, "pd.Series"]:
        """
        risk_id -> 12자리 정수 risk_id_n 변환
        규칙:
          1) 앞 3자리는 통화코드 -> self.risk_ccy_dict (예: KRW -> 100)  -> 3자리
          2) 다음 2자리는 리스크 타입 -> self.risk_type_dict (예: CS -> 22) -> 2자리
          3) 다음 3자리는 risk_id 내 숫자 3자리 그대로(보통 위치 5~7)           -> 3자리
          4) 다음 1자리는 '1' 고정                                      -> 1자리
          5) 마지막 3자리는 만기(끝의 \\d{2}[MY])를 개월로 환산, 3자리 zero-pad -> 3자리
        출력은 12자리 정수(int). 시퀀스/Series 입력 시 동일한 형태로 반환.
        """
        # 지연 import: pandas가 없을 수도 있으니
        try:
            import pandas as pd  # type: ignore
            has_pd = True
        except Exception:
            pd = None
            has_pd = False

        def _one(risk_id: str) -> int:
            if not isinstance(risk_id, str):
                raise TypeError(f"risk_id는 문자열이어야 합니다: {risk_id}")

            # 1) 통화코드 3자리
            ccy = risk_id[:3]
            if ccy not in self.risk_ccy_dict:
                raise ValueError(f"알 수 없는 통화코드(앞 3자리): {ccy} in {risk_id}")
            ccy_num = self.risk_ccy_dict[ccy]  # 3자리 기대(100~)

            # 2) 리스크 타입 2자리
            rtype = risk_id[3:5]
            if rtype not in self.risk_type_dict:
                raise ValueError(f"알 수 없는 리스크 타입(다음 2자리): {rtype} in {risk_id}")
            rtype_num = self.risk_type_dict[rtype]  # 2자리

            # 3) 타입 뒤 첫 번째로 등장하는 숫자 3자리
            m_code3 = re.search(r'^[A-Z]{5}(\d{3})', risk_id)
            if m_code3:
                code3 = m_code3.group(1)
            else:
                # 혹시 포맷 변형 대비: 타입 다음 위치부터 \d{3}을 탐색
                m_code3 = re.search(r'\d{3}', risk_id[5:])
                if not m_code3:
                    raise ValueError(f"3자리 숫자 코드(예: 013)를 찾지 못했습니다: {risk_id}")
                code3 = m_code3.group(0)

            # 4) 고정값 '1'
            fixed1 = '1'

            # 5) 끝의 만기: (\d+)[MY] 형태 캡처 -> 개월수(3자리)
            m_tenor = re.search(r'(\d+)([MY])$', risk_id)
            if not m_tenor:
                raise ValueError(f"만기 표기(끝의 00M/00Y)를 찾지 못했습니다: {risk_id}")
            n = int(m_tenor.group(1))
            unit = m_tenor.group(2)
            months = n if unit == 'M' else n * 12
            if months > 999:
                raise ValueError(f"개월(년) 수가 3자리를 초과합니다 {months} (from {risk_id})")
            months_str = f"{months:03d}"

            # 포맷 조립: 3 + 2 + 3 + 1 + 3 = 12자리
            risk_id_n_str = f"{ccy_num:03d}{rtype_num:02d}{code3}{fixed1}{months_str}"

            # 정수 반환
            return int(risk_id_n_str)

        # 단일 문자열
        if isinstance(risk_ids, str):
            return _one(risk_ids)

        # pandas Series
        if has_pd and isinstance(risk_ids, pd.Series):
            return risk_ids.apply(_one)

        # 리스트/튜플/기타 이터러블
        if isinstance(risk_ids, Iterable):
            return [_one(x) for x in risk_ids]

        # 그 외 타입은 에러
        raise TypeError("risk_ids는 문자열, 시퀀스(리스트/튜플 등), 혹은 pandas Series여야 합니다.")

    def risk_n_to_id(self, risk_n_ids: Union[str, Iterable, "pd.Series"]) -> Union[int, list, "pd.Series"]:
        """
        risk_id_n 12자리 정수 -> risk_id 변환
        규칙:
          1) 앞 3자리는 통화코드 -> self.risk_ccy_dict (예: KRW -> 100)  -> 3자리
          2) 다음 2자리는 리스크 타입 -> self.risk_type_dict (예: CS -> 22) -> 2자리
          3) 다음 3자리는 risk_id 내 숫자 3자리 그대로(보통 위치 5~7)           -> 3자리
          4) 다음 1자리는 '1' 고정                                      -> 1자리
          5) 마지막 3자리는 만기(끝의 \\d{2}[MY])를 개월로 환산, 3자리 zero-pad -> 3자리
        출력은 12자리 정수(int). 시퀀스/Series 입력 시 동일한 형태로 반환.
        """
        # 지연 import: pandas가 없을 수도 있으니
        try:
            import pandas as pd  # type: ignore
            has_pd = True
        except Exception:
            pd = None
            has_pd = False

        def _one(risk_id_n: int) -> str:
            if not isinstance(risk_id_n, int):
                try:
                    risk_id_n = int(risk_id_n)
                except Exception:
                    raise TypeError(f"risk_id는 12자리 정수 형태야 합니다: {risk_id_n}")

            # 1) 통화코드 3자리
            ccy_n = risk_id_n // 10 ** 9
            if ccy_n not in self.risk_ccy_dict2:
                raise ValueError(f"알 수 없는 통화코드(앞 3자리): {ccy_n} in {risk_id_n}")
            ccy = self.risk_ccy_dict2[ccy_n]  # 3자리 기대(100~)

            # 2) 리스크 타입 2자리
            rtype_n = (risk_id_n // 10 ** 7) % 100
            if rtype_n not in self.risk_type_dict2:
                raise ValueError(f"알 수 없는 리스크 타입(다음 2자리): {rtype_n} in {risk_id_n}")
            rtype = self.risk_type_dict2[rtype_n]  # 2자리

            # 3) 타입 뒤 첫 번째로 등장하는 숫자 3자리
            m_code3 = str((risk_id_n // 10 ** 4) % 1000).zfill(3)

            if rtype in ['CR', 'RL']:
                tme = 'T'
            elif rtype in ['ND', 'RE']:
                tme = 'E'
            else:
                tme = 'M'

            tenor_n = risk_id_n % 1000

            if tenor_n % 12 == 0:
                tenor = str(tenor_n // 12) + 'Y'
            else:
                tenor = str(tenor_n) + 'M'

            return ccy + rtype + m_code3 + tme + tenor

        # 단일 문자열
        if not isinstance(risk_n_ids, Iterable):
            return _one(risk_n_ids)

        # pandas Series
        if has_pd and isinstance(risk_n_ids, pd.Series):
            return risk_n_ids.apply(_one)

        # 리스트/튜플/기타 이터러블
        if isinstance(risk_n_ids, Iterable):
            return [_one(x) for x in risk_n_ids]

        # 그 외 타입은 에러
        raise TypeError("risk_n_ids는 숫자, 시퀀스(리스트/튜플 등), 혹은 pandas Series여야 합니다.")

