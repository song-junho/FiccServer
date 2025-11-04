from ftplib import FTP
from pymongo import MongoClient
from server.db.ficc_mongo_db import FiccMongoDB

from .parsers.ebond_parser import EBondParser
from .parsers.bond_parser import BondParser

class FTPToMongoLoader:
    def __init__(self, ftp_config, mongo_config):
        # FTP 설정
        self.ftp_host = ftp_config['host']
        self.ftp_user = ftp_config['user']
        self.ftp_pass = ftp_config['password']
        self.ftp_dir = ftp_config['dir']

        # Mongo 설정
        self.mongo_client = FiccMongoDB()
        self.mongo_client.set_db('FiccReport')

        # 파서 매핑: 키워드 -> (파서 클래스, Mongo 컬렉션 이름)
        self.parser_map = {
            'kbp_bond43': (BondParser, 'kap_bond_data'),
            'kbp_ebondprice': (EBondParser, 'kap_foreign_bond_data')
        }

    def get_parser_and_collection(self, filename):
        """
        파일명에서 키워드 찾아서 파서와 컬렉션 반환
        """
        for keyword, (parser_cls, collection_name) in self.parser_map.items():
            if keyword.lower() in filename.lower():
                return parser_cls(), collection_name
        return None, None

    def process_file(self, ftp, filename):
        """
        FTP 상의 파일을 읽고, 파싱해서 MongoDB에 저장
        """
        lines = []
        try:
            ftp.retrlines(f'RETR {filename}', callback=lines.append)
            parser, collection_name = self.get_parser_and_collection(filename)
            date = parser.extract_date_from_filename(filename)

            if parser and collection_name:
                docs = parser.parse(filename, lines)
                if docs:
                    self.mongo_client.set_collection(collection_name)
                    self.mongo_client.delete_many({'date': date})
                    self.mongo_client.insert_many(docs)
                    print(f"[INFO] {filename} -> {collection_name} ({len(docs)} records)")
                else:
                    print(f"[WARN] No records parsed from {filename}")
            else:
                print(f"[SKIP] No parser for {filename}")

        except Exception as e:
            print(f"[ERROR] Failed to process {filename}: {e}")

    def run(self):
        """
        전체 로딩 절차: FTP 연결 -> 파일 목록 순회 -> 각 파일 처리
        """
        try:
            with FTP(self.ftp_host) as ftp:
                ftp.login(self.ftp_user, self.ftp_pass)
                ftp.cwd(self.ftp_dir)
                ftp.set_pasv(False)
                print(f"[INFO] Connected to FTP")

                file_list = ftp.nlst()
                for filename in file_list:
                    if filename.endswith(f'20250624.TXT'): #특정 일자에 대해선만 받게 조정 예정
                        self.process_file(ftp, filename)

        finally:
            self.mongo_client.close()
            print("[INFO] MongoDB connection closed.")
