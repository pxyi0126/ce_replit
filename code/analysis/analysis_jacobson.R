library("dplyr")
library("readr")     # read_csv
library("tidyr")     # pivot_longer
library("ggplot2")
library("sandwich")  # robust standard errors
library("lmtest")    # coeftest

setwd("/Users/yipho/utexas/381_final/data/final")

# one row per race, built in python (build_races). spending in $1,000s
# FOOTNOTE (special elections): districts where a candidate also ran in a special that cycle are
#   dropped -- fec totals mix special + general spending (e.g. maloof, NM-1 1998)
# FOOTNOTE (louisiana): open primary on election day, so several same-party candidates face the incumbent
races <- bind_rows(read.csv("00races.csv") %>% mutate(year = 2000),
                   read.csv("04races.csv") %>% mutate(year = 2004)) %>%
  filter(spec_district == 0)
# filter(state != "LA")

count(races, year)
View(races)


#dot plot check
# every candidate's spending, incumbent vs challenger, log scale with jacobson's $5,000 floor
# "candidates are assumed to have spent a minimum of $5,000" (jacobson 1990, table 2 note, p. 339)
races %>%
  pivot_longer(c(inc_spend, chal_spend), names_to = "who", values_to = "spend") %>%
  mutate(who = if_else(who == "inc_spend", "Incumbent", "Challenger"),
         spend = pmax(spend, 5)) %>%
  ggplot(aes(x = who, y = spend, color = who)) +
  geom_jitter(width = 0.25, height = 0, alpha = 0.5) +
  stat_summary(fun = median, geom = "crossbar", width = 0.6, color = "black") +
  geom_hline(yintercept = 5, linetype = "dashed", color = "grey60") +
  scale_y_log10() +
  scale_color_manual(values = c("Incumbent" = "#257de0", "Challenger" = "#f47230")) +
  facet_wrap(~ year) +
  labs(x = NULL, y = "Spending ($1,000s, log scale)",
       subtitle = "Black bar = median; dashed line = $5,000 floor (non-filers)") +
  theme_minimal() + theme(legend.position = "none")


# robust se's: "I estimated robust standard errors for this and all subsequent analyses
# reported here in recognition of potential heteroscedasticity (White 1982)" (jacobson 1990, p. 339)
robust <- function(model) coeftest(model, vcov = vcovHC(model, type = "HC0"))

# FOOTNOTE (inflation): spending is in nominal dollars. jacobson adjusts to 1978 dollars
#   ("spending data have been adjusted for inflation (1978 = 1.00)", p. 340), so the 2000 and
#   2004 spending coefficients are not directly comparable until one year is CPI-adjusted
# FOOTNOTE (prior office): jacobson's models include "elective office = 1 if challenger has held
#   elective office, 0 otherwise" (table A1 note, p. 359). PO is omitted here, so the challenger
#   spending coefficient likely absorbs some of the challenger-quality effect (an upper bound)


# cv = challenger's vote, OLS (table 1, col 1.1)
#
#   ChalVote_i = b0 + b1*CPS_i + b2*ChalSpend_i + b3*IncSpend_i + b4*P_i + b5*PO_i+ e_i
#
#   ChalVote  = challenger's % of the two-party vote
#   CPS       = challenger's party strength: challenger's party's % of the two-party vote last election
#   ChalSpend = challenger's spending ($1,000s)
#   IncSpend  = incumbent's spending ($1,000s)
#   P         = 1 if challenger is a democrat, 0 otherwise
#   PO        = 1 if challenger has held elective office, 0 otherwise
#               ("elective office = 1 if challenger has held elective office, 0 otherwise",
#               jacobson 1990, table A1 note, p. 359)
#   (jacobson also has + b5*PO_i, omitted because I am currently too lazy to make it)
cv00 <- lm(chal_vote ~ cps + chal_spend + inc_spend + P, data = filter(races, year == 2000))
cv04 <- lm(chal_vote ~ cps + chal_spend + inc_spend + P, data = filter(races, year == 2004))
robust(cv00)
robust(cv04)

# ie = instrumental variable equation (table 1, col 1.3)
#
#   IncSpend_i = g0 + g1*IncSpendPrev_i + g2*CPS_i + g3*ChalSpend_i + g4*P_i + u_i
#
#   IncSpendPrev = incumbent's spending in the previous election ($1,000s), the instrument
#   (jacobson also has + g5*PO_i, omitted -- see footnote)
#   fitted values from this equation replace IncSpend in the cv equation for TSLS (col 1.2)
ie00 <- lm(inc_spend ~ inc_prev + cps + chal_spend + P, data = filter(races, year == 2000))
ie04 <- lm(inc_spend ~ inc_prev + cps + chal_spend + P, data = filter(races, year == 2004))
robust(ie00)
robust(ie04)


# need 2sls 
# Green and Krasno 
# Jacobson 