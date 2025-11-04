from fastapi import APIRouter

from . import mfunction
from . import model
from typing import List

router = APIRouter(
    prefix="/rp"
)

@router.get("/customer", response_model=List[model.Customer])
def get_customer_list(date: str):
    return mfunction.fetch_customer_list(date)