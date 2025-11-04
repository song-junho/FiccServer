from .m_date_handler import MDateHandler
from datetime import datetime
import pandas as pd

def get_book_start(t_date):

    t_date = pd.to_datetime(t_date)
    if t_date < datetime(t_date.year, 4, 1):
        book_start = MDateHandler().get_good_day(datetime(t_date.year-1, 3, 31), 3)
    else:
        book_start = MDateHandler().get_good_day(datetime(t_date.year, 3, 31), 3)
    return book_start