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

#add this after we merge the data...
# challenger party strength = "percentage share of the two-party vote won by challenger's party's
# candidate in the previous election" (jacobson 1990, table A1 note, p. 359)
# old_data = last election's medsl csv (e.g. 98fund.csv), new_data = this year's df with state, district, party
# works on any party column, so pass party_col='party_chal' on a race-level df
def cps_col(old_data, new_data, party_col='party'):
    old = pd.read_csv(old_data)
    old = old.drop(columns=['state']).rename(columns={'state_po': 'state'})
    old['party'] = old['party'].astype(str).str[:3].map({'DEM': 'D', 'DFL': 'D', 'REP': 'R'})
    # drop write-ins unless they're D or R (keeps Dougherty, PA-3 1998 -- see footnote)
    old = old[~((old['writein'] == True) & (old['party'].isna()))]
    # NY/CT fusion: a candidate's votes on every line count for their major party (see footnote)
    old['candidatevotes'] = old.groupby(['state', 'district', 'candidate'])['candidatevotes'].transform('sum')
    votes = old[old['party'].notna()].groupby(['state', 'district', 'party'])['candidatevotes'].sum().unstack(fill_value=0)
    votes['D_share'] = 100 * votes['D'] / (votes['D'] + votes['R'])
    votes = votes[['D_share']].reset_index()

    new_data = pd.merge(new_data, votes, on=['state', 'district'], how='left')
    new_data['cps'] = np.where(new_data[party_col] == 'D', new_data['D_share'], 100 - new_data['D_share'])
    new_data = new_data.drop(columns='D_share')
    print(f"cps missing for {new_data['cps'].isna().sum()} rows (no D or R vote for the seat last election)")
    print(f"cps = 0 for {(new_data['cps'] == 0).sum()} rows (challenger's party didn't run last time)")
    return new_data

# party: "1 if challenger is a Democrat, 0 otherwise" (table A1 note, p. 359)
def p_col(data, party_col='party'):
    other = data[~data[party_col].isin(['D', 'R'])]
    print(f"dropped {len(other)} rows that aren't D or R")
    data = data[data[party_col].isin(['D', 'R'])].copy()
    data['P'] = (data[party_col] == 'D').astype(int)
    return data

# prior office: "elective office = 1 if challenger has held elective office, 0 otherwise" (table A1 note, p. 359)
# neither fec nor medsl has this, so it has to come from a hand-coded csv with state, district, PO.
# PO only describes the challenger and races are one row per race, so incumbents don't get coded.
# the sheet is built from the races df (one D/R challenger per race), not the raw fec file (~2,600 filers,
# mostly primary losers who never made the general).

# writes the sheet to hand-code. never overwrites: if the sheet exists, only races missing from it get appended,
# so rerunning the pipeline can't erase coding you've already done
def make_po_sheet(races, po_file):
    keys = ['state', 'district']
    sheet = races[keys + ['candidate', 'party', 'CAND_ID', 'chal_vote', 'chal_spend']].copy()
    sheet['PO'] = pd.NA  # blank, not 0, so an uncoded challenger can't slip into the model as "no prior office"
    sheet['po_source'] = ''
    sheet['office_held'] = ''

    if os.path.exists(po_file):
        old = pd.read_csv(po_file)
        new = sheet.merge(old[keys], on=keys, how='left', indicator=True)
        new = new[new['_merge'] == 'left_only'].drop(columns='_merge')
        gone = old.merge(sheet[keys], on=keys, how='left', indicator=True)
        gone = gone[gone['_merge'] == 'left_only']
        if len(gone):
            print(f"{len(gone)} rows in {po_file} aren't races anymore (left in the sheet, ignored in the merge):")
            print(gone[keys + ['candidate']].to_string(index=False))
        if len(new) == 0:
            return
        sheet = pd.concat([old, new], ignore_index=True)
        print(f"added {len(new)} new races to {po_file}")

    # biggest spenders first: that's where the officeholders are
    sheet = sheet.sort_values('chal_spend', ascending=False)
    sheet.to_csv(po_file, index=False)
    print(f"{po_file}: {sheet['PO'].isna().sum()} of {len(sheet)} challengers still to code")


# merges the hand-coded PO onto the races. runs fine while coding is unfinished (uncoded races get PO = NaN,
# which R drops), but tells you what's left
def po_col(races, po_file):
    keys = ['state', 'district']
    po = pd.read_csv(po_file)
    bad = po['PO'].notna() & ~po['PO'].isin([0, 1])
    if bad.any():
        raise ValueError(f"PO must be 0 or 1. fix these rows in {po_file}:\n{po.loc[bad, keys + ['candidate', 'PO']]}")

    races = pd.merge(races, po[keys + ['candidate', 'PO']].rename(columns={'candidate': 'candidate_po'}),
                     on=keys, how='left', validate='one_to_one')
    # same district, different person = the race changed after you coded it (e.g. a cleaning fix changed
    # the top vote-getter). recode those rows
    changed = races['candidate_po'].notna() & (races['candidate_po'] != races['candidate'])
    if changed.any():
        print(f"challenger changed since coding in {changed.sum()} races, PO set to NaN, recode these:")
        print(races.loc[changed, keys + ['candidate', 'candidate_po']].to_string(index=False))
        races.loc[changed, 'PO'] = np.nan
    races = races.drop(columns='candidate_po')
    print(f"PO coded for {races['PO'].notna().sum()} of {len(races)} races, PO = 1 for {int(races['PO'].sum())}")
    return races

# one row per race (jacobson's unit): each challenger + their incumbent's spending and votes
# prev_fec = last cycle's fec csv, for the incumbent's spending last election (the instrument in ie)
def build_races(merged_df, prev_fec):
    inc = merged_df[merged_df['CAND_ICI'] == 'I']
    inc = inc[['state', 'district', 'CAND_ID', 'candidate', 'TTL_DISB', 'candidatevotes', 'SPEC_ELECTION']]
    inc = inc.rename(columns={'CAND_ID': 'CAND_ID_inc', 'candidate': 'candidate_inc', 'TTL_DISB': 'TTL_DISB_inc',
                              'candidatevotes': 'inc_votes', 'SPEC_ELECTION': 'SPEC_ELECTION_inc'})

    # everyone else in a district with an incumbent is the challenger
    chal = merged_df[merged_df['CAND_ICI'] != 'I']
    races = pd.merge(chal, inc, on=['state', 'district'])
    # if there's more than one D/R challenger (MD-8 2000: a 77-vote democrat, LA's open primary), keep the top vote-getter
    races = races.sort_values('candidatevotes', ascending=False)
    extra = races[races.duplicated(['state', 'district'])]
    print(f"dropped {len(extra)} extra challengers (kept the top vote-getter in their district):")
    print(extra[['state', 'district', 'candidate', 'party', 'candidatevotes']].to_string(index=False))
    races = races.drop_duplicates(['state', 'district'])

    # spending in $1,000s like jacobson. no fec match = didn't file, spent ~0
    races['chal_spend'] = races['TTL_DISB'].fillna(0) / 1000
    races['inc_spend'] = races['TTL_DISB_inc'] / 1000
    races['chal_vote'] = 100 * races['candidatevotes'] / (races['candidatevotes'] + races['inc_votes'])

    # flag districts where either candidate ran in a special this cycle (footnote) -- filter in R
    races['spec_district'] = (races['SPEC_ELECTION'].notna() | races['SPEC_ELECTION_inc'].notna()).astype(int)
    print(f"{races['spec_district'].sum()} races flagged as special-election districts")

    # incumbent's spending in the last election, matched on fec id
    prev = pd.read_csv(prev_fec)[['CAND_ID', 'TTL_DISB']]
    prev = prev.rename(columns={'CAND_ID': 'CAND_ID_inc', 'TTL_DISB': 'inc_prev'})
    races = pd.merge(races, prev, on='CAND_ID_inc', how='left')
    races['inc_prev'] = races['inc_prev'] / 1000
    print(f"inc_prev missing for {races['inc_prev'].isna().sum()} races (mostly freshmen)")

    races = races[['state', 'district', 'candidate', 'CAND_ID', 'party', 'candidate_inc', 'CAND_ID_inc',
                   'chal_vote', 'chal_spend', 'inc_spend', 'inc_prev', 'P', 'cps', 'spec_district']]
    return races


def run_year(year):
    yy = str(year)[2:]  # 1998 -> "98", 2000 -> "00"
    prev = str(year - 2)[2:]  # last election, for cps
    raw = "/users/yipho/utexas/381_final/data/raw/"
    inter = "/users/yipho/utexas/381_final/data/intermediate/"
    merged = "/users/yipho/utexas/381_final/data/merged/"
    final = "/users/yipho/utexas/381_final/data/final/"
    os.makedirs(final, exist_ok=True)

    clean_fec(raw + f"weball{yy}.txt", inter + f"{yy}fec.csv")
    clean_fund(raw + "1976-2024-house.tab", inter + f"{yy}fund.csv", year)
    clean_fund(raw + "1976-2024-house.tab", inter + f"{prev}fund.csv", year - 2)  # last election, for cps
    stand_fec(inter + f"{yy}fec.csv")
    stand_fund(inter + f"{yy}fund.csv")

    # 2. merge
    merged_df = merger_ff(inter + f"{yy}fec.csv", inter + f"{yy}fund.csv")

    # 3. after merge
    merged_df = p_col(merged_df)                                # drops non D/R, adds P
    merged_df = cps_col(inter + f"{prev}fund.csv", merged_df)   # adds cps from last election

    merged_df.to_csv(merged + f"{yy}merged.csv", index=False)

    races = build_races(merged_df, inter + f"{prev}fec.csv")

    # 4. prior office: make/update the sheet to hand-code, then merge whatever is coded so far
    po_dir = "/users/yipho/utexas/381_final/data/po_add/"
    os.makedirs(po_dir, exist_ok=True)
    make_po_sheet(races, po_dir + f"{yy}po.csv")
    races = po_col(races, po_dir + f"{yy}po.csv")

    races.to_csv(final + f"{yy}races.csv", index=False)

    return races