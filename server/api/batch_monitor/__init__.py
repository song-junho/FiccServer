from fastapi import APIRouter
from server.lib import easily_used
from . import mfunction
from . import model
import requests
from server.api.batch.config import task_name_config

from typing import List

router = APIRouter(
    prefix="/batch_monitor"
)

@router.get("/task_list", response_model=List[model.TaskList])
def get_customer_list(tdate: str, batch_type: str):
    return mfunction.fetch_task_list(tdate, batch_type)

@router.get("/check_batch", response_model=List[model.CheckBatch])
def get_customer_list(tdate: str, module_nm: str):
    if tdate == 'prev_date':
        tdate = easily_used.get_prev_date()
    elif tdate == 'today':
        tdate = easily_used.get_today()
    return mfunction.fetch_check_batch(tdate, module_nm)

@router.get("/batch_list", response_model=List[model.ServerLog])
def get_customer_list(tdate: str):
    return mfunction.fetch_batch_monitor(tdate)

@router.get("/run_indiv_run_task")
def get_bl_bond_info(task_names: str, tdate: str):
    task_name_list = task_names.split(',')

    if len(task_name_list) == 0:
        return [{'is_done': True}]
    elif len(task_name_list) == 1 and task_name_list[0] == '':
        return [{'is_done': True}]

    for task_name in task_name_list:
        res = requests.get(f'http://localhost:8000/batch/{task_name_config[task_name]["API"]}/{tdate}')
    return [{'is_done': True}]

@router.get("/error_msg", response_model=List[model.BatchError])
def get_error_msg(tdate: str):
    return mfunction.fetch_error_msg(tdate)

@router.get("/market_check", response_model=List[model.CheckMarketData])
def get_market_check(tdate: str):
    return mfunction.fetch_market_check(tdate)

@router.get("/risk_check", response_model=List[model.CheckRiskData])
def get_market_check(tdate: str):
    return mfunction.fetch_risk_check(tdate)