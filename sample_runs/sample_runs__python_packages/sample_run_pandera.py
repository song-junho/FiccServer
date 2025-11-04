import pandas as pd
import pandera as pa
from pandera import Column, DataFrameSchema, Check
import numpy as np
# -----------------------------
# 1️⃣ 스키마 정의
# -----------------------------
schema = DataFrameSchema({
    "id": Column(pa.Int64, nullable=True, checks=Check.greater_than(0)),
    "name": Column(pa.String, nullable=True, checks=Check.str_length(min_value=1, max_value=50)),
    "age": Column(pa.Int64, nullable=True  ),
    "email": Column(pa.String, nullable=True, checks=Check.str_matches(r"^[\w\.-]+@[\w\.-]+\.\w+$")),
    "country": Column(pa.String, nullable=True, checks=Check.isin(["US", "UK", "KR", "JP", "CN"])),
    "is_active": Column(pa.Bool, nullable=True),
})

# -----------------------------
# 2️⃣ 테스트용 DataFrame 생성
# -----------------------------
df = pd.DataFrame([
    {"id": 1, "name": "Alice", "email": "alice@example.com", "country": "US", "is_active": True},
    {"id": 2, "name": "Bob",  "age": 5, "email": "bob@example.com", "country": "UK", "is_active": False},
    {"id": 3, "name": "Eve", "age": 150,  "country": "KR", "is_active": False },
])

# -----------------------------
# 3️⃣ 검증 실행
# -----------------------------
try:
    validated_df = schema.validate(df, lazy=True)  # lazy=True -> 모든 에러 수집
    print("✅ Validation passed!\n")
except pa.errors.SchemaErrors as err:
    print("❌ Schema validation failed!")
    print(err.failure_cases)  # 어떤 컬럼에서 어떤 값이 문제인지 보기 좋게 출력

# -----------------------------
# 4️⃣ 출력 결과 예시
# -----------------------------
"""
❌ Schema validation failed!
   schema_context column check     failure_case
0  Column          age    in_range    999
1  Column          email  str_matches  eve[at]example.com
"""
