"""Download monthly employment from the SCB API and clean it."""

from typing import Any

import polars as pl
from pyscbwrapper import SCB

from scb.config import DEGREE_OF_ATTACHMENT, EXCLUDED_CODES, TableSpec


def find_key(variables: dict[str, Any], needle: str) -> str:
    """Return the first SCB variable name containing ``needle``, ignoring case."""
    for name in variables:
        if needle.lower() in name.lower():
            return name
    msg = f"No SCB variable contains '{needle}'. Variables: {list(variables)}"
    raise KeyError(msg)


def clean_table(
    rows: list[dict[str, list[str]]],
    occupations: dict[str, str],
    sexes: dict[str, str],
) -> pl.DataFrame:
    """
    Turn SCB's response into one row per occupation, sex and month.

    The sexes are men, women and SCB's own total of both.

    Parameters
    ----------
    rows : list[dict[str, list[str]]]
        SCB data rows. ``key`` holds degree of attachment, occupation code, sex
        and month, in that order; ``values`` holds employment in thousands.
    occupations : dict[str, str]
        Occupation name for each occupation code.
    sexes : dict[str, str]
        Label for each SCB sex code.

    Returns
    -------
    pl.DataFrame
        Columns ``code_1``, ``sex``, ``month`` (such as 2015-Jan), ``value`` and
        ``occupation``. ``value`` is SCB's text, ".." where it is suppressed.

    """
    key = pl.col("key").list
    date = key.get(3).str.to_date("%YM%m")
    return (
        pl.from_dicts(rows)
        .select(
            code_1=key.get(1),
            sex=key.get(2).replace_strict(sexes),
            month=date.dt.strftime("%Y-%b"),
            value=pl.col("values").list.get(0),
            occupation=key.get(1).replace_strict(occupations),
            date=date,
        )
        .filter(~pl.col("code_1").is_in(EXCLUDED_CODES))
        # SCB's row order can change. By date, because month names sort wrongly.
        .sort("code_1", "sex", "date")
        .drop("date")
    )


def fetch_table(spec: TableSpec) -> pl.DataFrame:
    """
    Download employment for all occupations and months, by sex and in total.

    Parameters
    ----------
    spec : TableSpec
        Language and folder path of the table in SCB's database.

    Returns
    -------
    pl.DataFrame
        The cleaned table, see ``clean_table``.

    Raises
    ------
    ValueError
        If SCB no longer has the degree of attachment this dataset uses.

    """
    scb = SCB(*spec)
    variables = scb.get_variables()
    attachment, occupation, month, observations, sex = (
        find_key(variables, name)
        for name in ("degree", "occupation", "month", "observations", "sex")
    )
    if DEGREE_OF_ATTACHMENT not in variables[attachment]:
        msg = f"'{DEGREE_OF_ATTACHMENT}' is not in {variables[attachment]}"
        raise ValueError(msg)

    scb.set_query(
        **{
            # pyscbwrapper expects variable names without spaces.
            attachment.replace(" ", ""): [DEGREE_OF_ATTACHMENT],
            occupation: variables[occupation],
            month: variables[month],
            # The second one is the margin of error.
            observations: variables[observations][0],
            # Men, women and their total, which SCB also publishes in months when
            # one of the two is too uncertain to publish.
            sex: variables[sex],
        },
    )

    # The query lists codes in the same order as the labels they were set with.
    codes = {
        part["code"]: part["selection"]["values"] for part in scb.get_query()["query"]
    }
    return clean_table(
        scb.get_data()["data"],
        occupations=dict(zip(codes["Yrke"], variables[occupation], strict=True)),
        sexes=dict(zip(codes["Kon"], variables[sex], strict=True)),
    )
