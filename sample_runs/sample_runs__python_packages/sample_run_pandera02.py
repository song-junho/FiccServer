import pandas as pd
import pandera as pa
from pandera import DataFrameSchema, Column

# 검사하고 싶은 컬럼 이름만 정의
expected_columns = ["id", "name", "age", "email", "country", "is_active"]

schema = DataFrameSchema(
    {col: Column(nullable=True, required=True) for col in expected_columns},
    strict=True  # 예상 외 컬럼이 있으면 오류
)

# 테스트용 DF
df = pd.DataFrame({
    "id": [1, 2],
    "name": ["Alice", "Bob"],
    "age": [30, 40],
    "email": ["a@a.com", "b@b.com"],
    "country": ["US", "UK"],
    "is_active": [True, False],
    "dummy": [1,1]
})

try:
    schema.validate(df)
    print("✅ Column names match exactly!")
except pa.errors.SchemaError as e:
    print("❌ Column mismatch!")
    print(e.failure_cases)
