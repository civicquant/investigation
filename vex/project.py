"""Vex Inference on Robinhood Chain (chain 4663). Addresses from user + projectvex.ai/docs/inference, 2026-11-11.
Docs: users deposit VEX to Deposits; price incl. 15% share = 6% burn, 3% cashback, 3% treasury, ~3% VEX->USDG + compute fee."""
from common.chain import Project

P = Project("vex", "ROBINHOOD_RPC_URL", {
    "Deposits": "0xf36aed1c11A3140594609969DC6646c9F8a981C5",
    "Treasury": "0xe341f3da256C38356bce4Afd456d7fa36E356E94",
    "VEX": "0x8Ff92566f2e81BDd68EDfAa8cde73942A723796b",
})
TOKENS = ["VEX"]
