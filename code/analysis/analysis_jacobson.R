library("dplyr")
library("readr")     # read_csv
library("tidyr")     # pivot_longer
library("ggplot2")
library("sandwich")  # robust standard errors
library("lmtest")    # coeftest
library("AER")   # ivreg

setwd("/Users/yipho/utexas/381_final/data/final")

#po_data <- readRDS("1980-2020_master.rds")
#View(po_data)
# one row per race, built in python (build_races). spending in $1,000s
# FOOTNOTE (special elections): districts where a candidate also ran in a special that cycle are
#   dropped -- fec totals mix special + general spending (e.g. maloof, NM-1 1998)
# FOOTNOTE (louisiana): open primary on election day, so several same-party candidates face the incumbent
races <- bind_rows(read.csv("00races.csv") %>% mutate(year = 2000),
                   read.csv("04races.csv") %>% mutate(year = 2004)) %>%
  filter(spec_district == 0)
# filter(state != "LA")

count(races, year)

races %>% group_by(year) %>%
  summarise(n         = n(),
            chal_mean = mean(chal_spend), inc_mean = mean(inc_spend),
            chal_med  = median(chal_spend), inc_med = median(inc_spend),
            gap = inc_mean - chal_mean, ratio = inc_mean / chal_mean) %>%
  as.data.frame() %>% round(2)
# View(races)

# --- inflation: put both years in 1978 dollars, like Jacobson (p. 340) -------
# fill in CPI-U annual averages from BLS
# CPI-U, U.S. city average, all items, annual avg (BLS series CUUR0000SA0)
cpi_tbl <- read.csv("/Users/yipho/utexas/381_final/data/inflation.csv")
cpi <- setNames(cpi_tbl$Annual, cpi_tbl$Year)

# reload races fresh, then deflate to 1978 dollars (jacobson p. 340)
races <- bind_rows(read.csv("00races.csv") %>% mutate(year = 2000),
                   read.csv("04races.csv") %>% mutate(year = 2004)) %>%
  filter(spec_district == 0, !is.na(inc_prev)) %>%
  mutate(defl       = cpi["1978"] / cpi[as.character(year)],
         defl_prev  = cpi["1978"] / cpi[as.character(year - 2)],
         chal_spend = chal_spend * defl,
         inc_spend  = inc_spend  * defl,
         inc_prev   = inc_prev   * defl_prev)

stopifnot(!anyNA(races$defl), !anyNA(races$defl_prev))   # catches a year missing from the CSV
distinct(races, year, defl, defl_prev)

redrawn <- data.frame(state = c("NC", "TX"), year = c(2000,2004))
# 2004 specials missing from the FEC flag, from the FEC "Special Elections" list
spec_2004 <- c("HI 2", "TX 19", "KY 6", "SD 0", "NC 1")
races_raw <- bind_rows(read.csv("00races.csv") %>% mutate(year = 2000),
                       read.csv("04races.csv") %>% mutate(year = 2004)) %>%
  mutate(sd = paste(state, district))

races <- races_raw %>%
  filter(!(spec_district == 1 & !(year == 2000 & sd == "PA 2"))) %>%  # FEC-flagged specials (keeps PA-2 2000, FEC coding error)
  filter(!(year == 2004 & sd %in% spec_2004)) %>%                     # 2004 specials, hand-flagged
  anti_join(redrawn, by = c("state", "year")) %>%                     # NC 2000, TX 2004 redistricting
  filter(!is.na(inc_prev)) %>%                                      # only needed for green & krasno's instrument
  filter(cps > 0, cps < 100) %>%                                      # no cps info: prior race uncontested (green & krasno 1988, 890)
  # filter(state != "LA") %>%                                         # louisiana open primary: decision pending
  mutate(defl       = cpi["1978"] / cpi[as.character(year)],
         defl_prev  = cpi["1978"] / cpi[as.character(year - 2)],
         chal_spend = chal_spend * defl,
         inc_spend  = inc_spend  * defl,
         inc_prev   = inc_prev   * defl_prev)

stopifnot(!anyNA(races$PO))   # every challenger coded for prior office

count(races, year)

races %>% group_by(year) %>%
  summarise(n         = n(),
            chal_mean = mean(chal_spend), inc_mean = mean(inc_spend),
            chal_med  = median(chal_spend), inc_med = median(inc_spend),
            gap = inc_mean - chal_mean, ratio = inc_mean / chal_mean) %>%
  as.data.frame() %>% round(2)

# bivariate models
cv_ce00 <- lm(chal_vote ~ chal_spend, data = filter(races, year == 2000))
cv_ce04 <- lm(chal_vote ~ chal_spend, data = filter(races, year == 2004))

cv_ie00 <- lm(chal_vote ~ inc_spend,  data = filter(races, year == 2000))
cv_ie04 <- lm(chal_vote ~ inc_spend,  data = filter(races, year == 2004))

ie_ce00 <- lm(inc_spend ~ chal_spend, data = filter(races, year == 2000))  # jacobson fn. 11
ie_ce04 <- lm(inc_spend ~ chal_spend, data = filter(races, year == 2004))  # for every 1k inc spends this is how high x goes to

summary(cv_ce00); summary(cv_ce04)
summary(cv_ie00); summary(cv_ie04)
summary(ie_ce00); summary(ie_ce04)

#dot plot check
# every candidate's spending, incumbent vs challenger, log scale with jacobson's $5,000 floor
# "candidates are assumed to have spent a minimum of $5,000" (jacobson 1990, table 2 note, p. 339)
spend_long <- races %>%
  pivot_longer(c(inc_spend, chal_spend), names_to = "who", values_to = "spend") %>%
  mutate(who = factor(if_else(who == "inc_spend", "Incumbent", "Challenger"),
                      levels = c("Challenger", "Incumbent")))

spend_long %>%
  ggplot(aes(x = who, y = spend, color = who)) +
  geom_jitter(width = 0.25, height = 0, alpha = 0.4, size = 1.2) +
  stat_summary(fun = median, geom = "crossbar", width = 0.6, color = "black") +
  stat_summary(fun = mean,   geom = "point", shape = 23, size = 3,
               fill = "white", color = "black") +
  scale_y_continuous(labels = scales::label_dollar(suffix = "K")) +
  scale_color_manual(values = c("Incumbent" = "#257de0", "Challenger" = "#f47230")) +
  facet_wrap(~ year) +
  labs(x = NULL, y = "Spending (thousands of 1978 dollars)",
       subtitle = "Bar = median; diamond = mean") +
  theme_minimal() + theme(legend.position = "none")

top_spenders <- function(var, n = 8) {
  races %>%
    mutate(nominal = .data[[var]] / defl) %>%     # back to nominal $1,000s
    group_by(year) %>%
    slice_max(.data[[var]], n = n) %>%
    select(year, state, district, candidate_inc, candidate, P,
           spend_1978 = all_of(var), nominal, chal_vote) %>%
    arrange(year, desc(spend_1978))
}

top_spenders("chal_spend")   # top challengers
top_spenders("inc_spend")    # top incumbents

# log scale, $5,000 floor (1978 dollars) -- jacobson 1990, table 2 note, p. 339
spend_long %>%
  mutate(spend = pmax(spend, 5)) %>%
  ggplot(aes(x = who, y = spend, color = who)) +
  geom_jitter(width = 0.25, height = 0, alpha = 0.4, size = 1.2) +
  stat_summary(fun = median, geom = "crossbar", width = 0.6, color = "black") +
  stat_summary(fun = mean,   geom = "point", shape = 23, size = 3,
               fill = "white", color = "black") +
  geom_hline(yintercept = 5, linetype = "dashed", color = "grey60") +
  scale_y_log10(labels = scales::label_dollar(suffix = "K")) +
  scale_color_manual(values = c("Incumbent" = "#257de0", "Challenger" = "#f47230")) +
  facet_wrap(~ year) +
  labs(x = NULL, y = "Spending (thousands of 1978 dollars, log scale)",
       subtitle = "Bar = median; diamond = mean; dashed line = $5,000 floor") +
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
cv00 <- lm(chal_vote ~ cps + chal_spend + inc_spend + P + PO, data = filter(races, year == 2000))
cv04 <- lm(chal_vote ~ cps + chal_spend + inc_spend + P + PO, data = filter(races, year == 2004))
robust(cv00)
robust(cv04)

# ie = instrumental variable equation (table 1, col 1.3)
#
#   IncSpend_i = g0 + g1*IncSpendPrev_i + g2*CPS_i + g3*ChalSpend_i + g4*P_i + u_i
#
#   IncSpendPrev = incumbent's spending in the previous election ($1,000s), the instrument
#   (jacobson also has + g5*PO_i, omitted -- see footnote)
#   fitted values from this equation replace IncSpend in the cv equation for TSLS (col 1.2)
ie00 <- lm(inc_spend ~ inc_prev + cps + chal_spend + P + PO, data = filter(races, year == 2000))
ie04 <- lm(inc_spend ~ inc_prev + cps + chal_spend + P + PO, data = filter(races, year == 2004))
robust(ie00)
robust(ie04)
# ==========================================================================================
# need 2sls
# Green and Krasno
# Jacobson

# linear, table 1 col 1.2 / table A1: inc_prev instruments inc_spend, PO stays in the vote equation
# "The only departure from their model is that a simple dummy variable--whether or not the
#  challenger has held elective office--is used to measure the challenger's quality" (jacobson 1990, p. 340)
tsls00 <- ivreg(chal_vote ~ cps + chal_spend + inc_spend + P + PO |
                  cps + chal_spend + inc_prev  + P + PO, data = filter(races, year == 2000))
tsls04 <- ivreg(chal_vote ~ cps + chal_spend + inc_spend + P + PO |
                  cps + chal_spend + inc_prev  + P + PO, data = filter(races, year == 2004))
robust(tsls00)
robust(tsls04)
summary(tsls00, diagnostics = TRUE)   # weak instruments F, wu-hausman
summary(tsls04, diagnostics = TRUE)

# jacobson's critique of the instrument (p. 337): "the instrumental variable for incumbent spending is
# highly correlated (R = .83) with the other independent variables in equation 1.2", and fn. 2:
# "TSLS prediction = -.297 + 1.009 OLS prediction ... R2 = .91"
crit <- function(fs, ols, tsls, d) {
  R <- sqrt(summary(lm(fitted(fs) ~ cps + chal_spend + P + PO, data = d))$r.squared)
  pred <- lm(fitted(tsls) ~ fitted(ols))
  list(R_instrument = R, tsls_on_ols = coef(pred), r2 = summary(pred)$r.squared)
}
crit(ie00, cv00, tsls00, filter(races, year == 2000))
crit(ie04, cv04, tsls04, filter(races, year == 2004))


# ==========================================================================================
# box cox


bc <- function(x, lam) (x^lam - 1) / lam   # lam in (0,1]


find_floor <- function(d, floors = seq(0.5, 40, by = 0.5)) {
  # step 2: lambda for challenger spending (incumbent spending linear, as in jacobson p. 338)
  lams <- seq(0.01, 1, by = 0.01)
  rss  <- sapply(lams, function(l)
    deviance(lm(chal_vote ~ cps + bc(chal_spend, l) + inc_spend + P + PO, data = d)))
  lam_hat <- lams[which.min(rss)]
  fit_bc  <- fitted(lm(chal_vote ~ cps + bc(chal_spend, lam_hat) + inc_spend + P + PO, data = d))
  
  # step 3: which floor makes log(max(spend, floor)) reproduce the box-cox fit?
  # "the predicted values ... from the two models are correlated at .993" (jacobson 1990, p. 338)
  r <- sapply(floors, function(f)
    cor(fitted(lm(chal_vote ~ cps + log(pmax(chal_spend, f)) + inc_spend + P + PO, data = d)),
        fit_bc))
  
  list(lambda = lam_hat,
       floor  = floors[which.max(r)],
       r      = max(r),
       curve  = data.frame(floor = floors, r = r))
}

# floors <- c(1, 5, 10, 20)  # in $1,000s, 1978 dollars
# bc_pred <- fitted(lm(cv ~ cps + bc(pmax(ce, f0), lam_hat) + log(pmax(ie, f0)) + party, data = d))
# sapply(floors, function(f) {
#   cor(bc_pred, fitted(lm(cv ~ cps + log(pmax(ce, f)) + log(pmax(ie, f)) + party, data = d)))
# })


ff00 <- find_floor(filter(races, year == 2000))
ff04 <- find_floor(filter(races, year == 2004))
ff00[c("lambda", "floor", "r")]
ff04[c("lambda", "floor", "r")]
ff00$curve %>% filter(floor %in% c(1, 5, 10, 20))
ff04$curve %>% filter(floor %in% c(1, 5, 10, 20))

# how flat is it? report the range of floors where r is close to the best value
bind_rows(mutate(ff00$curve, year = 2000), mutate(ff04$curve, year = 2004)) %>%
  ggplot(aes(floor, r)) + geom_line() + facet_wrap(~ year) +
  labs(x = "Floor ($1,000s)", y = "cor(log-model fit, Box-Cox fit)") + theme_minimal()


# semilog, table 2 / table A2: $5,000 floor in 1978 dollars
# "candidates are assumed to have spent a minimum of $5,000" (jacobson 1990, table 2 note, p. 339)
races <- races %>%
  mutate(lce      = log(pmax(chal_spend, 5)),
         lie      = log(pmax(inc_spend,  5)),
         lie_prev = log(pmax(inc_prev,   5)))

cv_log00 <- lm(chal_vote ~ cps + lce + lie + P + PO, data = filter(races, year == 2000))   # col 2.1
cv_log04 <- lm(chal_vote ~ cps + lce + lie + P + PO, data = filter(races, year == 2004))
robust(cv_log00)
robust(cv_log04)

tsls_log00 <- ivreg(chal_vote ~ cps + lce + lie      + P + PO |
                      cps + lce + lie_prev + P + PO, data = filter(races, year == 2000))   # col 2.2
tsls_log04 <- ivreg(chal_vote ~ cps + lce + lie      + P + PO |
                      cps + lce + lie_prev + P + PO, data = filter(races, year == 2004))
robust(tsls_log00)
robust(tsls_log04)
summary(tsls_log00, diagnostics = TRUE)
summary(tsls_log04, diagnostics = TRUE)

