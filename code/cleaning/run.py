# %%
import numpy as np
import pandas as pd
from utils import *
import re
# %%
#for 1998 lag year
# mdf98 = run_year(1998)

clean_fec("/users/yipho/utexas/381_final/data/raw/weball98.txt", "/users/yipho/utexas/381_final/data/intermediate/98fec.csv")
clean_fund("/users/yipho/utexas/381_final/data/raw/1976-2024-house.tab", "/users/yipho/utexas/381_final/data/intermediate/98fund.csv", 1998)
stand_fec("/users/yipho/utexas/381_final/data/intermediate/98fec.csv")
stand_fund("/users/yipho/utexas/381_final/data/intermediate/98fund.csv")


# Keep only GEN_ELECTION in W/L, which goes from 2,101 to 795 House rows in 1998.
# Drop territories (AS, DC, GU, PR, VI).
# Spending = TTL_DISB − TRANS_TO_AUTH. Fill missing transfers with 0 before subtracting.
#%%
#for 2000
mdf00 = run_year(2000)
# clean_fec("/users/yipho/utexas/381_final/data/raw/weball00.txt", "/users/yipho/utexas/381_final/data/intermediate/00fec.csv")
# clean_fund("/users/yipho/utexas/381_final/data/raw/1976-2024-house.tab", "/users/yipho/utexas/381_final/data/intermediate/00fund.csv", 2000)
# stand_fec("/users/yipho/utexas/381_final/data/intermediate/00fec.csv")
# stand_fund("/users/yipho/utexas/381_final/data/intermediate/00fund.csv")

# New York fusion candidates appear once per party line, for example Forbes four times. Group by candidate and sum candidatevotes.
# Drop write-in and “blank vote/scattering” rows.
# DFL in Minnesota counts as Democratic.
# At-large seats are district 0 in both files, so they line up. Convert districts to integers on both sides.
#%%
# checking po na or empty values
mdf00.loc[mdf00['PO'].isna(), ['state', 'district', 'candidate', 'PO']]
#%%
# for 2002
clean_fec("/users/yipho/utexas/381_final/data/raw/weball02.txt", "/users/yipho/utexas/381_final/data/intermediate/02fec.csv")
clean_fund("/users/yipho/utexas/381_final/data/raw/1976-2024-house.tab", "/users/yipho/utexas/381_final/data/intermediate/02fund.csv", 2002)
stand_fec("/users/yipho/utexas/381_final/data/intermediate/02fec.csv")
stand_fund("/users/yipho/utexas/381_final/data/intermediate/02fund.csv")
#%%
# for 2004
mdf04 = run_year(2004)

# %%
#mdf04 = pd.read_csv("/users/yipho/utexas/381_final/data/final/04races.csv")
mdf04.loc[mdf04['PO'].isna(), ['state', 'district', 'candidate', 'PO']]

# %%
