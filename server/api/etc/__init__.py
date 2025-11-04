
from fastapi import APIRouter
from server.lib.kp_trade import KpTradeReport
import server
from server.db.connection import check_db_conn
from typing import Dict

router = APIRouter(
    prefix="/etc"
)

@router.post("/get_kp_trade_txt")
def get_kp_trade_txt(payload: Dict):
    '''
    오전 KP 호가 정규화 텍스트 반환
    '''

    server.close_date = payload['close_date']
    check_db_conn()
    res = KpTradeReport(payload).get_kp_trade_txt()

    return res
