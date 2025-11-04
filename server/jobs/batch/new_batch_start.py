from server.jobs.batch.task import Task
import asyncio
import requests
from server.api.batch.config import *

class NewBatchStart(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.execute_task = {}

    def send_request(self, name):
        response = requests.get(f'http://localhost:8000/batch/{task_name_config[name]["API"]}/{self.close_date}')
        return response.text

    async def api_call(self, name):
        result = await asyncio.to_thread(self.send_request, name)
        return result

    async def run_task(self, name):
        if name in self.execute_task:
            return await self.execute_task[name]

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.execute_task[name] = future

        try:
            deps = task_dependencies.get(name, [])
            await asyncio.gather(*(self.run_task(dep) for dep in deps))

            result = await self.api_call(name)
            future.set_result(result)
            return result

        except Exception as e:
            future.set_exception(e)
            raise

    async def main(self):
        await asyncio.gather(*(self.run_task(key) for key in task_dependencies))

    async def run(self, **kwargs):

        super().run()
        try:
            await self.main()

        except Exception as e:
            self.fail(e)
        self.success()
