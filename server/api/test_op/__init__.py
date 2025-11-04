
from fastapi import APIRouter
from server.jobs.test_op import create_test_table, create_copy_table, update_real_by_copy
import server
from server.db.connection import check_db_conn

router = APIRouter(
    prefix="/test_op"
)

@router.get("/set_test_table/{close_date}")
def set_test_table(close_date: str):
    '''
    테스트용 테이블 복제(생성)

    '''
    server.close_date = close_date
    check_db_conn()
    create_test_table(close_date)

@router.get("/set_copy_table/{close_date}/{batch_type}")
def set_copy_table(close_date: str, batch_type: str):
    '''
    복제용 테이블 복제(생성)

    '''
    server.close_date = close_date
    check_db_conn()
    create_copy_table(close_date, batch_type)

@router.get("/update_real_table/{close_date}/{batch_type}")
def update_real_table(close_date: str, batch_type: str):
    '''
    (복제 -> 원본) 테이블 업데이트

    '''
    server.close_date = close_date
    check_db_conn()
    update_real_by_copy(close_date, batch_type)
