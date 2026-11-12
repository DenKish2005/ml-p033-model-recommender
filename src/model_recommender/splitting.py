"""Versioned partitions that keep identical predictors and board symmetries together."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold


def predictor_groups(X: pd.DataFrame) -> pd.Series:
    if len(X.columns) == 9 and all("square" in str(c) for c in X.columns):
        # D4 orbit: rotations and reflections of a 3x3 board, never target-dependent.
        values = X.astype(str).to_numpy().reshape(-1, 3, 3)
        keys = [
            min(
                tuple(b.ravel())
                for b in (
                    *[np.rot90(board, k) for k in range(4)],
                    *[np.rot90(np.fliplr(board), k) for k in range(4)],
                )
            )
            for board in values
        ]
        codes, _ = pd.factorize(pd.Series(keys))
        return pd.Series(codes, index=X.index)
    return pd.util.hash_pandas_object(X, index=False).rename("predictor_group")


def effective_groups(X: pd.DataFrame, entity_groups: pd.Series | None = None) -> pd.Series:
    """Keep connected entities and identical predictors together, without consulting labels."""
    signatures = predictor_groups(X)
    if entity_groups is None:
        return signatures
    if not X.index.equals(entity_groups.index) or entity_groups.isna().any():
        raise ValueError("Entity groups must be complete and aligned with predictors.")
    parents = list(range(len(X)))

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for values in (signatures, entity_groups):
        first = {}
        for i, key in enumerate(values):
            if key in first:
                parents[find(i)] = find(first[key])
            else:
                first[key] = i
    return pd.Series([find(i) for i in range(len(X))], index=X.index)


def checked_group_splits(X, y, groups, *, folds: int, seed: int):
    if not X.index.equals(y.index) or not X.index.equals(groups.index):
        raise ValueError("Predictors, labels and group identities must align.")
    if groups.isna().any() or groups.nunique() < folds:
        raise ValueError("Not enough complete independent groups for the registered split.")
    result = list(
        StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed).split(X, y, groups)
    )
    for train, test in result:
        if set(groups.iloc[train]) & set(groups.iloc[test]):
            raise ValueError("Group overlap in a registered partition.")
        if y.iloc[train].nunique() != 2 or y.iloc[test].nunique() != 2:
            raise ValueError("Every grouped training/scoring partition must contain both classes.")
    return result


def temporal_holdout(times: pd.Series, groups: pd.Series, *, test_fraction=0.25):
    """Forward holdout with a boundary purge for groups spanning train and test."""
    if len(times) < 2 or not 0 < test_fraction < 1:
        raise ValueError("Temporal splitting requires >=2 observations and 0<test_fraction<1.")
    if not times.index.equals(groups.index) or times.isna().any() or groups.isna().any():
        raise ValueError("Complete aligned observation timestamps and patient groups are required.")
    order = np.argsort(times.to_numpy(), kind="stable")
    boundary = times.iloc[order[max(1, int(len(times) * (1 - test_fraction)))]]
    train = np.flatnonzero((times < boundary).to_numpy())
    test = np.flatnonzero((times >= boundary).to_numpy())
    shared = set(groups.iloc[train]) & set(groups.iloc[test])
    train = np.array([i for i in train if groups.iloc[i] not in shared], dtype=int)
    if not len(train) or not len(test):
        raise ValueError("Temporal/group purge leaves an empty partition.")
    return train, test
