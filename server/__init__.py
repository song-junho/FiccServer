import redis
from server.util import LoggingServer
import cx_Oracle
from server.lib.sub_module import easily_used
from .api import *
import psutil
import config

# redis 생성
redis_client = redis.StrictRedis(host="10.20.6.63", port=6379, charset="utf-8", db=0, max_connections=4)

# db connection 정의
PATH = 'C:\Program Files\instantclient_21_9'
os.environ["PATH"] = PATH + ";" + os.environ["PATH"]

db_type = "OP"
dsn = cx_Oracle.makedsn(config.DB_INFO[db_type]["IP"], config.DB_INFO[db_type]["PORT"], service_name=config.DB_INFO[db_type]["SERVICE_NAME"])  # 운영 DB
conn = cx_Oracle.connect(user='SPT', password='SPT', dsn=dsn, encoding='UTF-8')
conn.callTimeout = 600 * 1000  # milliseconds
conn.cursor()

# Test 세팅
IS_TEST = False

# 로거 정의
logger = LoggingServer()

# 평가일 일자 세팅
close_date = datetime.today().strftime("%Y%m%d")