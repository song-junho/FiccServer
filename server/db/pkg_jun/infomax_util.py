import pandas as pd
import os
import numpy as np
from xlsx2csv import Xlsx2csv
import tempfile

# 테너 변환 함수 (최적화 버전)
def infomax_tenor_conversion(tenor_series):
    # 패턴 정의
    pattern = r"(\d+\.?\d*)(?:월|개월|년)"

    # 벡터화된 추출
    extracted = tenor_series.str.extract(pattern, expand=False).astype(float)

    # 월/개월과 년을 동시에 추출하여 벡터화된 방식으로 처리
    months_mask = tenor_series.str.contains(r"월|개월", na=False)
    years_mask = tenor_series.str.contains(r"년", na=False)

    # np.select()를 사용하여 월/년을 한 번에 처리
    return np.select([years_mask, months_mask], [extracted, extracted / 12], default=np.nan)

# 채권 종류 추출 함수 (최적화 버전)
def infomax_extract_type(type_series):
    # 기본 결과는 원본 값으로 시작
    result = type_series.copy()

    # 패턴과 변환 규칙을 리스트로 정의
    pattern_rules = [
        # (정규식, 추출할 그룹 또는 대체 문자열, 추출 여부)
        (r"시가평가 3사평균\s+(.+)", None, True),     # 그룹 1 추출
        (r"원화 IRS 종합코드", "KRWIRS", False),      # 치환
        (r"시가평가 4사평균\s+(.+)", None, True),
    ]

    # 순차적으로 적용
    for pattern, replacement, is_extract in pattern_rules:
        if is_extract:
            extracted = result.str.extract(pattern, expand=False)
            result = result.where(extracted.isna(), extracted)
        else:
            match_mask = result.str.contains(pattern, na=False)
            result = result.where(~match_mask, replacement)

    return pd.Series(result, index=type_series.index)

# 데이터 구간 식별 함수
def infomax_identify_sections(df):
    bond_sections = []
    start_col = 0
    for col in range(df.shape[1]):
        if pd.notna(df.iloc[0, col]) and col > start_col:
            bond_sections.append((start_col, col - 1))
            start_col = col
    bond_sections.append((start_col, df.shape[1] - 1))
    return bond_sections

# 데이터 처리 함수
def infomax_process_section(df, start_col, end_col, numeric, item_col=1):

    item = df.iloc[item_col, start_col]
    sub_item = df.iloc[3, start_col + 1:end_col + 1]

    # 데이터 추출
    data = df.iloc[4:, start_col:end_col + 1].copy()
    data.columns = ['date'] + list(sub_item.values)

    # 날짜가 유효한 데이터만 남김
    data = data.dropna(subset=['date'])
    data['date'] = pd.to_datetime(data['date'], errors='coerce')

    # melt 함수로 데이터 변환
    data_melted = pd.melt(data, id_vars=['date'], var_name='sub_item', value_name='value')
    data_melted['item'] = item

    data_melted = data_melted.dropna(subset=['sub_item'])

    if numeric:
        data_melted['value'] = pd.to_numeric(data_melted['value'], errors='coerce')

    # 열 순서 및 타입 변환
    data_melted = data_melted[['date', 'item', 'sub_item', 'value']]

    return data_melted

# 메인 데이터 처리 함수
def load_infomax(file_name, directory="", file_format=0, item_col=1, value='value', numeric=True, start_row=2, main_row=5):
    file_path = os.path.join(directory, file_name)
    read_params1 = {'encoding': 'euc-kr', 'header': None, 'skiprows': start_row-1, 'dtype': str, 'low_memory': False, 'nrows': main_row - start_row}
    read_params2 = {'encoding': 'euc-kr', 'header': None, 'skiprows': main_row-1, 'dtype': str, 'low_memory': False}

    # xlsx 파일을 csv로 변환
    if file_path.endswith('.xlsx'):
        temp_csv = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
        Xlsx2csv(file_path, outputencoding='euc-kr', dateformat='%Y-%m-%d').convert(temp_csv.name)
        file_path = temp_csv.name

    # 파일 읽기
    if file_path.endswith('.csv'):
        df_0 = pd.read_csv(file_path, **read_params1)
        df_1 = pd.read_csv(file_path, **read_params2)
        df=pd.concat([df_0, df_1]).reset_index()
    else:
        raise ValueError('지원하지 않는 파일 형식입니다. CSV 또는 XLSX 파일만 지원됩니다.')

    # 불필요한 열 제거 및 메모리 절약
    df = df.dropna(axis=1, subset=[3])
    df.dropna(how='all', inplace=True)

    # 데이터 섹션 식별
    sections = infomax_identify_sections(df)

    # 데이터 병합 최적화
    data_frames = [infomax_process_section(df, start_col, end_col, numeric, item_col=item_col) for start_col, end_col in sections]
    final_data = pd.concat(data_frames, axis=0, ignore_index=True)

    if file_format == 1:
        final_data['type'] = infomax_extract_type(final_data['item'])
        final_data['tenor'] = infomax_tenor_conversion(final_data['sub_item'])
        # ID 생성 및 데이터 타입 변환
        final_data['id'] = final_data['type'] + '_' + final_data['tenor'].astype(str)
        final_data.rename(columns={'value': value}, inplace=True)

        final_data = final_data[['date', 'id', 'type', 'tenor', value]]
    elif file_format == 2:
        final_data['type'] = infomax_extract_type(final_data['item'])
        final_data['tenor'] = infomax_tenor_conversion(final_data['item'])
        final_data['id'] = final_data['type'] + '_' + final_data['tenor'].astype(str)
        final_data.rename(columns={'value': value}, inplace=True)

        final_data = final_data[['date', 'id', 'type', 'tenor', value]]

    return final_data


def load_infomax_trading(file_name, directory="", item_col=0, start_row=7, main_row=8):
    file_path = os.path.join(directory, file_name)
    read_params1 = {'encoding': 'euc-kr', 'header': None, 'skiprows': start_row-1, 'dtype': str, 'low_memory': False, 'nrows': main_row - start_row}
    read_params2 = {'encoding': 'euc-kr', 'header': None, 'skiprows': main_row-1, 'dtype': str, 'low_memory': False}

    # xlsx 파일을 csv로 변환
    if file_path.endswith('.xlsx'):
        temp_csv = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
        Xlsx2csv(file_path, outputencoding='euc-kr', dateformat='%Y-%m-%d', timeformat='%H:%M:%S').convert(temp_csv.name)
        file_path = temp_csv.name

    # 파일 읽기
    if file_path.endswith('.csv'):
        df_0 = pd.read_csv(file_path, **read_params1)
        df_1 = pd.read_csv(file_path, **read_params2)
        df=pd.concat([df_0, df_1]).reset_index(drop=True)
    else:
        raise ValueError('지원하지 않는 파일 형식입니다. CSV 또는 XLSX 파일만 지원됩니다.')

    # 불필요한 열 제거 및 메모리 절약
    df = df.dropna(axis=1, subset=[3])
    df.dropna(how='all', inplace=True)

    # 데이터 섹션 식별
    sections = infomax_identify_sections(df)

    def add_section_name(start_col, end_col):
        df_temp = df.iloc[2:, start_col:end_col + 1]
        df_temp.columns = df.iloc[1, start_col:end_col + 1]
        df_temp['section_name'] = df.iloc[item_col, start_col]
        return df_temp

    # 데이터 병합 최적화
    data_frames = [add_section_name(start_col, end_col) for start_col, end_col in sections]
    final_data = pd.concat(data_frames, axis=0, ignore_index=True)

    return final_data