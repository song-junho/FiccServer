import pandas as pd

class BondCpnDataFrame(pd.DataFrame):

    _fixed_columns = ['fixing_date', 'start_date', 'end_date', 'pay_date',
                      'fixing_rate', 'add_margin',
                      'pay_len', 'cpncvg', 'cpn_freq']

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

