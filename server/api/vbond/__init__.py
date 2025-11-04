from fastapi import APIRouter

from . import mfunction
from . import model
from typing import List

router = APIRouter(
    prefix="/vbond"
)

@router.get("/list", response_model=List[model.Vbond])
def list(date: str):
    return mfunction.fetch_vbond_list(date)

@router.get("/inout", response_model=List[model.VbondAmount])
def get_customer_list(start_date: str, end_date: str, in_out: str):
    return mfunction.fetch_vbond_inout(start_date, end_date, in_out)

@router.get("/schedule", response_model=List[model.VbondSchedule])
def get_customer_list(date: str):
    return mfunction.fetch_vbond_call_schedule(date)

@router.get("/underlying", response_model=List[model.UnderlyingPrice])
def get_customer_list(date: str):
    return mfunction.fatch_get_underlying_price(date)
