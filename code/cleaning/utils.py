import pandas as pd
import numpy as np
import re
import os
from difflib import SequenceMatcher

def clean_fec(filename, filepath):
    cols = [
        "CAND_ID", "CAND_NAME", "CAND_ICI", "PTY_CD", "CAND_PTY_AFFILIATION",
        "TTL_RECEIPTS", "TRANS_FROM_AUTH", "TTL_DISB", "TRANS_TO_AUTH",
        "COH_BOP", "COH_COP", "CAND_CONTRIB", "CAND_LOANS", "OTHER_LOANS",
        "CAND_LOAN_REPAY", "OTHER_LOAN_REPAY", "DEBTS_OWED_BY", "TTL_INDIV_CONTRIB",
        "CAND_OFFICE_ST", "CAND_OFFICE_DISTRICT", "SPEC_ELECTION", "PRIM_ELECTION",
        "RUN_ELECTION", "GEN_ELECTION", "GEN_ELECTION_PRECENT",
        "OTHER_POL_CMTE_CONTRIB", "POL_PTY_CONTRIB", "CVG_END_DT",
        "INDIV_REFUNDS", "CMTE_REFUNDS",
    ]
    df = pd.read_csv(filename, sep="|", names=cols, encoding="latin-1")
    df = df.to_csv(filepath, index=False)

def clean_fund(filename, filepath, year):
    df = pd.read_csv(filename, sep=",")
    df = df[df['year'] == year]
    df = df.to_csv(filepath, index=False)

#need a function to standardize the names
def stand_fec(csv_file):
    df = pd.read_csv(csv_file)
    df = df[df['CAND_ID'].str.startswith('H')]
    for i in range(len(df)):
        name = str(df.loc[i, 'CAND_NAME']).strip().split(", ")
        if len(name) >= 2:
            df.loc[i, 'CAND_NAME'] = name[1] + " " + name[0]
        else:
            df.loc[i, 'CAND_NAME'] = " ".join(name)
    df = df.to_csv(csv_file, index=False)

def stand_fund(csv_file):
    df = pd.read_csv(csv_file)
    for i in range(len(df)):
        if '\"' in df.loc[i, 'candidate']:
            name = re.sub(r'\\', '', df.loc[i, 'candidate'])
        else:
            name = df.loc[i, 'candidate']
        df.loc[i, 'candidate'] = name
    df = df.to_csv(csv_file, index=False)

# just an fyi, the fec data has around 2600 rows while the fund data from Congress MEDSL has around 1300 rows
def merger_ff(fec, fund):
    df1 = pd.read_csv(fec)
    df2 = pd.read_csv(fund)

    df1['state'] = df1['CAND_OFFICE_ST']
    df1['district'] = df1['CAND_OFFICE_DISTRICT']
    df2 = df2.drop(columns=['state']).rename(columns={'state_po': 'state'})

    # DEM / DEMOCRAT / DEMOCRATIC-FARMER-LABOR -> D, REP / REPUBLICAN -> R, everything else -> O
    df1['party'] = df1['CAND_PTY_AFFILIATION'].astype(str).str[:3].map({'DEM': 'D', 'DFL': 'D', 'REP': 'R'}).fillna('O')
    df2['party'] = df2['party'].astype(str).str[:3].map({'DEM': 'D', 'REP': 'R'}).fillna('O')

    # last name: drop nicknames ("JACK"), punctuation (O'BRIEN), hyphens (JACKSON-LEE), suffixes (JR)
    for df, col in [(df1, 'CAND_NAME'), (df2, 'candidate')]:
        name = df[col].astype(str).str.upper().str.replace(r'"[^"]*"|\([^)]*\)', ' ', regex=True)
        name = name.str.replace(r"['.\\]", '', regex=True).str.replace('-', ' ')
        name = name.str.replace(r'\b(JR|SR|II|III|IV|MR|MRS|MS|DR)\b', ' ', regex=True)
        df['last'] = name.str.split().str[-1]

    # if two fec people share a last name (AL-4 1998: Tom and Don Bevill) keep the bigger spender
    df1 = df1.sort_values('TTL_DISB', ascending=False).drop_duplicates(['state', 'district', 'party', 'last'])
    merged_df = pd.merge(df2, df1, on=['state', 'district', 'party', 'last'], how='left')
    return merged_df

# runs the whole cleaning + merge for one election year, e.g. run_year(1998)
def run_year(year):
    yy = str(year)[2:]  # 1998 -> "98", 2000 -> "00"
    raw = "/users/yipho/utexas/381_final/data/raw/"
    inter = "/users/yipho/utexas/381_final/data/intermediate/"

    clean_fec(raw + f"weball{yy}.txt", inter + f"{yy}fec.csv")
    clean_fund(raw + "1976-2024-house.tab", inter + f"{yy}fund.csv", year)
    stand_fec(inter + f"{yy}fec.csv")
    stand_fund(inter + f"{yy}fund.csv")
    merged_df = merger_ff(inter + f"{yy}fec.csv", inter + f"{yy}fund.csv")
    merged_df.to_csv(inter + f"{yy}merged.csv", index=False)
    return merged_df

#add this after we merge the data...
# def cps_col(old_data, new_data):
    # challenger party strength approx % vote won by challengers party in the last election for the seat

# i am actulaly going to do this in R...
# check if dem = 1 and rep = 0, if not hot code to P
# PO challenger prior office or not... damn this is going to be some work
# def ols_ie(data, x_col, y_col):

# def ols_cv():