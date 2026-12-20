"""Split the data by time, so that a model never learns from the future.

A label looks 90 days ahead. The label for 31 May 2011 is only known on
29 August 2011. So a model tested on a date may only train on cutoffs at
least 90 days earlier.
"""

import pandas as pd

from ml.features import FEATURES_FILE

LABEL_DAYS = 90
VALIDATION_CUTOFFS = ["2010-11-30", "2011-02-28", "2011-05-31"]

# Use this date once only, in week 4, after every modelling choice is made.
FINAL_TEST_CUTOFF = "2011-08-31"


def last_training_cutoff(evaluation_cutoff) -> pd.Timestamp:
    """The latest cutoff whose label is known by the evaluation date."""
    return pd.Timestamp(evaluation_cutoff) - pd.Timedelta(days=LABEL_DAYS)


def split(data: pd.DataFrame, evaluation_cutoff) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the training rows and the evaluation rows for one date."""
    cutoff = pd.Timestamp(evaluation_cutoff)
    train = data[data["cutoff_date"] <= last_training_cutoff(cutoff)]
    evaluate = data[data["cutoff_date"] == cutoff]
    return train, evaluate


def load_development_data() -> pd.DataFrame:
    """Every row we may look at now. The final test period is left out."""
    if not FEATURES_FILE.exists():
        raise SystemExit("Features not found. Run: python -m ml.features")
    data = pd.read_parquet(FEATURES_FILE)
    return data[data["cutoff_date"] <= last_training_cutoff(FINAL_TEST_CUTOFF)]


def load_final_test_data() -> pd.DataFrame:
    """The final test period. Only look at it once every choice is made."""
    if not FEATURES_FILE.exists():
        raise SystemExit("Features not found. Run: python -m ml.features")
    data = pd.read_parquet(FEATURES_FILE)
    return data[data["cutoff_date"] == FINAL_TEST_CUTOFF].reset_index(drop=True)
