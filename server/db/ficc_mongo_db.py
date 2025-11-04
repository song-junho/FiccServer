from pymongo import MongoClient
import config

class FiccMongoDB:

    def __init__(self):
        db_admin = "DEV"
        self.ip = config.MONGO_DB_INFO[db_admin]["IP"]
        self.port = config.MONGO_DB_INFO[db_admin]["PORT"]

        self.id = config.MONGO_DB_INFO[db_admin]["USER"]
        self.pw = config.MONGO_DB_INFO[db_admin]["PW"]

        server_url = f"mongodb://{self.id}:{self.pw}@{self.ip}:{self.port}/admin"
        self.client = MongoClient(server_url)

        self.db = None
        self.coll = None

    def set_db(self, db_name):
        if self.client:
            self.db = self.client[db_name]
        else:
            raise RuntimeError('Not connected to MongoDB')

    def set_collection(self, coll_name):
        if self.db is not None:
            self.coll = self.db[coll_name]
        else:
            raise RuntimeError('Database is not selected')

    def find(self, dict_find):
        if self.coll is not None:
            return list(self.coll.find(dict_find))
        else:
            raise RuntimeError('Collection is not selected')

    def find_one(self, dict_find):
        if self.coll is not None:
            return self.coll.find_one(dict_find)
        else:
            raise RuntimeError('Collection is not selected')

    def insert_many(self, docs: list):
        if self.coll is not None:
            self.coll.insert_many(docs)
        else:
            raise RuntimeError('Collection is not seleted')

    def delete_many(self, query: dict):
        if self.coll is not None:
            self.coll.delete_many(query)
        else:
            raise RuntimeError('Collection is not seleted')

    def close(self):
        self.client.close()

    def db_list(self):
        if self.client:
            list = self.client.list_database_names()
            return list
        else:
            raise RuntimeError('Not connected to MongoDB')

    def coll_list(self):
        if self.db is not None:
            list = self.db.list_collection_names()
            return list
        else:
            raise RuntimeError('Database is not seleted')