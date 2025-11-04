import pandas as pd

class SwapSchedule(pd.DataFrame):

    _fixed_columns = ['SEQ', 'CCY', 'IN/OUT', 'NOTIONAL', 'FIXING DATE', 'START DATE', 'END DATE', 'PAY DATE', 'CVG', 'COUNT', 'INDEX', 'FIXING RATE', 'SPREAD', 'TYPE']

    def __init__(self, data=None, *args, **kwargs):
        if data is None:
            data = {col: [] for col in self._fixed_columns}

        super().__init__(data, *args, **kwargs)

        self._validate_columns()

    def _validate_columns(self):
        for col in self._fixed_columns:
            if col not in self.columns:
                self[col] = None

        reindexed_df = self.reindex(columns=self._fixed_columns)
        self.__dict__.update(reindexed_df.__dict__)

class FXSchedule(pd.DataFrame):

    _fixed_columns = ['TYPE', 'BUY/SELL', 'NOTIONAL', 'CCY', 'SETTLE DATE', 'DISCOUNT CURVE']

    def __init__(self, data=None, *args, **kwargs):
        if data is None:
            data = {col: [] for col in self._fixed_columns}

        super().__init__(data, *args, **kwargs)

        self._validate_columns()

    def _validate_columns(self):
        for col in self._fixed_columns:
            if col not in self.columns:
                self[col] = None

        reindexed_df = self.reindex(columns=self._fixed_columns)
        self.__dict__.update(reindexed_df.__dict__)

class SwapInstrument(pd.DataFrame):

    _fixed_columns = ['TYPE', 'CURVE_ID', 'TENOR', 'RATE']

    def __init__(self, data=None, *args, **kwargs):
        if data is None:
            data = {col: [] for col in self._fixed_columns}

        super().__init__(data, *args, **kwargs)

        self._validate_columns()

    def _validate_columns(self):
        for col in self._fixed_columns:
            if col not in self.columns:
                self[col] = None

        reindexed_df = self.reindex(columns=self._fixed_columns)
        self.__dict__.update(reindexed_df.__dict__)

class SwapInstrumentCFwd(pd.DataFrame):

    _fixed_columns = ['TYPE', 'CURVE_ID', 'TENOR', 'START DATE', 'END DATE', 'CVG', 'RATE', 'CFWD', 'DCF']

    def __init__(self, data=None, *args, **kwargs):
        if data is None:
            data = {col: [] for col in self._fixed_columns}

        super().__init__(data, *args, **kwargs)

        self._validate_columns()

    def _validate_columns(self):
        for col in self._fixed_columns:
            if col not in self.columns:
                self[col] = None

        reindexed_df = self.reindex(columns=self._fixed_columns)
        self.__dict__.update(reindexed_df.__dict__)
