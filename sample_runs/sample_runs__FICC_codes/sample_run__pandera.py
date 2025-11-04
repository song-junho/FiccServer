import pandas as pd
import pandera as pa
from pandera.typing import Series, DataFrame
from pandera.api.pandas.model import DataFrameModel  # 최신 규칙

class EmployeeSchema(DataFrameModel):
    emp_id:   Series[int]   = pa.Field(ge=1)
    emp_name: Series[str]
    dept:     Series[str]
    salary:   Series[float]  = pa.Field(ge=0)

    class Config:
        coerce = True  # dtype 강제 변환

#사용 예시
df = pd.DataFrame({
    "emp_id": [1, 2],
    "emp_name": ["Alice", "Bob"],
    "dept": ["HR", "ENG"],
    "salary": [100.0, 200.5],
})

validated_df = EmployeeSchema.validate(df)
print(validated_df)