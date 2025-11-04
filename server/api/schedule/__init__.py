from fastapi import APIRouter
from .method import *

router = APIRouter(
    prefix="/schedule"
)

@router.get("/bond/{isin_code}")
def api_get_bond_schedule(isin_code: str):
    '''
    마켓 데이터 update

    :return:
    '''
    return get_bond_schedule(isin_code)

@router.get("/bond/info/{isin_code}")
def api_get_bond_info(isin_code: str):
    '''
    마켓 데이터 update

    :return:
    '''
    return get_bond_info(isin_code)

@router.get("/swap/{code}")
def api_get_swap_schedule(code: str):
    '''
    마켓 데이터 update

    :return:
    '''
    return get_swap_schedule(code)

@router.get("/swap/info/{code}")
def api_get_swap_info(code: str):
    '''
    마켓 데이터 update

    :return:
    '''
    return get_swap_info(code)