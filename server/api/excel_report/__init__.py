
from fastapi import APIRouter
from server.jobs.batch import *
from server.jobs.excel_report import *


router = APIRouter(
    prefix="/excel_report"
)

@router.get("/create_report/{start_date}/{end_date}/{report_type}")
def create_report(start_date:str, end_date:str, report_type: str):
    '''
    마켓 데이터 update

    :return:
    '''

    if report_type == "ALL":
        print(start_date, end_date, "전부다 실행")
    elif report_type == "Market":
        print("Market 실행")
    elif report_type == "Book":
        print("Book 실행")
    elif report_type == "Summary":
        print("Summary 실행")
