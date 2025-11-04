from datetime import datetime
import logging
import server
from server.db.ficc_sql import execute
from server.lib import easily_used

class LoggingServer:

    def __init__(self):

        date_today = datetime.today().strftime("%Y%m%d")

        LOG_PATH = ".\\log_file\\batch_" + date_today + ".log"

        logger = logging.getLogger("logger")
        logger.setLevel(logging.DEBUG)
        file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
        logger.addHandler(file_handler)

        self.logger = logger

    def logging_info(self, log_text):
        print(log_text)
        self.logger.info("[INFO]|" + datetime.today().strftime("%Y-%m-%d %H:%M:%S") + "|" + str(log_text))

    def logging_error(self, log_text):
        print(log_text)
        self.logger.error("[ERROR]|" + datetime.today().strftime("%Y-%m-%d %H:%M:%S") + "|" + str(log_text))

    def insert_db(self, module_nm, start_time, end_time, log_text, success):

        conn = easily_used.create_connection()

        query = \
        f'''
        insert into fic_server_log (module_nm, start_time, end_time, log_text, success, close_date)
        values ('{module_nm}', '{start_time}', '{end_time}', '{str(log_text[:200]).replace("'", '')}', '{success}', '{server.close_date}')
        '''
        try:
            execute(query, conn.cursor())
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            raise e
        finally:
            if conn:
                conn.close()
