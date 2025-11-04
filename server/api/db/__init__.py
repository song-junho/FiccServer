from fastapi import APIRouter
import datetime

from . import mfunction
from . import model
from typing import List

router = APIRouter(
    prefix="/db"
)

@router.get("/tsy_benchmark", response_model=List[model.TsyBenchmark])
def get_customer_list():
    return mfunction.fetch_tsy_benchmark()

@router.get("/mmkt_bl_bond_info", response_model=List[model.MmktBlBondInfo])
def get_mmkt_bl_bond_info(date: str):
    if date == '':
        date = datetime.datetime.today().date().strftime('%Y%m%d')
    return mfunction.fetch_foreign_bond(date)

@router.get("/reqeust_foreign_bond_info", response_model=List[model.MmktBlBondInfo])
def get_bl_bond_info(isin_codes: str):
    if isin_codes == '':
        return [{}]
    else:
        return mfunction.fetch_request_bond_info(isin_codes)

@router.post("/update_foreign_bond_info")
def update_foreign_bond_info(rows: List[model.MmktBlBondInfo]):
    mfunction.upsert_foreign_bond(rows)
    return {'status': 'success', 'rows_inserted': len(rows)}

@router.post("/delete_foreign_bond_info")
def delete_foreign_bond_info(rows: List[model.MmktBlBondInfo]):
    mfunction.delete_foreign_bond(rows)
    return {'status': 'success', 'rows_deleted': len(rows)}

@router.get("/bond_option_info", response_model=List[model.BondOptionInfo])
def get_bond_option_info(date: str, bond_name: str, bond_code: str, group_type: str, etc_type: str):
    if date == '':
        date = datetime.datetime.today().date().strftime('%Y%m%d')
    return mfunction.fetch_bond_list_for_option(date, bond_name, bond_code, group_type, etc_type)

@router.post("/insert_bond_option_schedule")
def insert_foreign_bond_info(rows: List[model.BondOptionInfo]):
    mfunction.insert_bond_option_schedule(rows)
    return {'status': 'success', 'rows_inserted': len(rows)}