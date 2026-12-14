"""Sensor rows a judge uploads may use other column names, upper case, spaces or extra columns."""
import io

import pandas as pd
import pytest

from src.config import SENSORS
from src.predictor import clean_new_rows

CSV = """ Machine_ID ,TIMESTAMP,Voltage,RPM,PRESSURE,Vib,Operator,notes
24,2016-01-01 07:00,171.2,452,99.5,48.1,Ali,first shift
24,2016-01-01 08:00,170.9,449,100.2,55.7,Ali,
"""


def test_upper_case_aliases_and_extra_columns_are_accepted():
    df = clean_new_rows(pd.read_csv(io.StringIO(CSV)))
    assert list(df.columns) == ["datetime", "machineID"] + SENSORS        # extra columns dropped
    assert df["machineID"].tolist() == [24, 24]
    assert df["vibration"].tolist() == [48.1, 55.7]
    assert df["rotate"].dtype == float
    assert df["datetime"].iloc[1] == pd.Timestamp("2016-01-01 08:00")


def test_rows_without_time_get_an_empty_time():
    df = clean_new_rows(pd.DataFrame({"MACHINE": ["7"], "volt": ["170"], "rotation": [450],
                                      "Pressure": [100], "vibration": [40]}))
    assert df["machineID"].iloc[0] == 7 and df["volt"].iloc[0] == 170.0
    assert pd.isna(df["datetime"].iloc[0])


def test_a_word_in_a_number_column_is_an_error():
    with pytest.raises(ValueError):
        clean_new_rows(pd.DataFrame({"machineID": [1], "volt": ["abc"], "rotate": [450],
                                     "pressure": [100], "vibration": [40]}))
