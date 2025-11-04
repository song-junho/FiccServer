import os
import json

PATH_TASK_LIST = os.path.abspath(__file__).split('\\__init__.py')[0] + '/batch_task.json'
PATH_DB_INFO = os.path.abspath(__file__).split('\\__init__.py')[0] + '/db_info.json'
PATH_MONGO_DB_INFO = os.path.abspath(__file__).split('\\__init__.py')[0] + '/mongo_db_info.json'
PATH_FTP_KAP_INFO = os.path.abspath(__file__).split('\\__init__.py')[0] + '/ftp_kap_info.json'

with open(PATH_TASK_LIST, 'r', encoding='utf-8') as fp:
    TASK_LIST = json.load(fp)

with open(PATH_DB_INFO, 'r', encoding='utf-8') as fp:
    DB_INFO = json.load(fp)

with open(PATH_MONGO_DB_INFO, 'r', encoding='utf-8') as fp:
    MONGO_DB_INFO = json.load(fp)

with open(PATH_FTP_KAP_INFO, 'r', encoding='utf-8') as fp:
    FTP_KAP_INFO = json.load(fp)