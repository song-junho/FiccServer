from pydantic import BaseModel, Field

class discount_factor_convention(BaseModel):
    endadjust: int = Field(default=0 ) # 0: unadjusted, 1: adjusted 출처: 상동

discount_factor_convention_dict = {fileinput}