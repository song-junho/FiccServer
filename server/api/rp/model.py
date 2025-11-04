from pydantic import BaseModel

class Customer(BaseModel):
    tdate: str
    cust_name: str
    iscd: str
    crcd: str
    byov_date: str
    mtrt_date: str
    stpl_intrt: float
    itgt_inrt: float
    remn_amt: float
    dept_name: str
    mang_empl_name: str

class CustomerRpHist(BaseModel):
    tdate: str
    total_amt: float
    usd: float
    eur: float
    jpy: float
    cnh: float
    eur_to_usd: float
    jpy_to_usd: float
    cnh_to_usd: float