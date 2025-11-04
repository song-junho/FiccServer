import multiprocessing as mp
from functools import partial
from concurrent.futures import ThreadPoolExecutor

def wrapper(args, func):
    return func(*args)

def run_parallel(params, workers, func, process_type='THREAD'):

    if process_type == 'PROCESS':
        with mp.Pool(processes=workers) as pool:
            wrapped = partial(wrapper, func=func)
            res = list(pool.map(wrapped, params))

    elif process_type == 'THREAD':
        with ThreadPoolExecutor(max_workers=workers) as pool:
            wrapped = partial(wrapper, func=func)
            res = list(pool.map(wrapped, params))
        return res

    return res