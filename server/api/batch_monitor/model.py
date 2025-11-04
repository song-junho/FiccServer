from pydantic import BaseModel
from typing import Optional

class TaskList(BaseModel):
    num: str
    task_name: str
    class_name: str
    api_name: str
    description: str
    final_start_time: str
    final_end_time: str
    final_run_time: str
    final_status: str

class ServerLog(BaseModel):
    module_nm: str
    start_time: str
    end_time: str
    log_text: str
    success: str
    close_date: str

class CheckBatch(BaseModel):
    is_done: str

class BatchError(BaseModel):
    msg: str

class CheckMarketData(BaseModel):
    dts: str
    bb: str
    infomax: str
    basic: str
    etc: str

class CheckRiskData(BaseModel):
    bond_delta: str
    swap_delta: str
    bond_theta: str
    swap_theta: str
    analytics: str
