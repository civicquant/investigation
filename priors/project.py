"""Priors (priors.trade): on-chain credit pool for ERC-8004 agents on Robinhood Chain (4663).
Addresses: github.com/priors-agents/priors deployments/4663.v2.json, read 2026-11-24."""
from common.chain import Project

P = Project("priors", "ROBINHOOD_RPC_URL", {
    "Pool": "0x281210097f0de7A8FB6F87310AF0f089c9C8DE21",
    "USDG": "0x5fc5360D0400a0Fd4f2af552ADD042D716F1d168",
    "PRIORS": "0xeDBf91223639800BCd5756815CAf908Df3b890bE",
    "RevenueRouter": "0xb2E217C5841a968C48Eee41DCbF7D2a03cCA4F43",
    "BuyAndBack": "0xEe40675aBEC90E52211526845433C10c80fD569E",
    "PriorsLiquidity": "0xbEC159832D05749557F3f972c4823979C8dC8451",
    "PoolSteward": "0x6D9D4135417E0AB2aafc69Fc842525Af279a5Da8",
    "Timelock": "0x5d984C274035F81BB327d532897a902C5125F87c",
    "Safe": "0x20c6816B2419616238772591965E6E9AbE493fD5",
    "TreasuryV4": "0x0c5091235A25bBFD3F5a009cBe04120D0CBAD573",
    "TreasuryV5": "0xFe8fdf43c4b0443aCF8E8CD8facD62F1B770e267",
    "SeatVaultV3": "0x59D155C42A9263fA7596867b992bB3e84dF680a9",
    "SeatVaultV2": "0x6D934C07a33E7285cE691A9B258cdB53F18e6B5F",
    "SeatVaultV4": "0xb1c3a04496238D62E3c93118C297163855e22192",
    "SeatVaultV5": "0xC999014C6218EC41f0aE412d49AE8f2aA4c539fD",
    "StockVault": "0xbEcd07EC689988e16b870C121756C4c2C8cb02B6",
    "AutoRepay": "0x72B510AF4e66e5960aB9b975e0BdCf80239e83A0",
})
TOKENS = ["PRIORS"]
EXTERNAL = {"USDG"}  # not Priors' contract: left off the trust card
MULTICALL3 ="0xcA11bde05977b3631167028862bE2a173976CA11"
# Backer (sponsor) agent ids that the deployments file names as protocol contracts. Any other id is shown as "not named".
NAMED_BACKERS = {6228: "TreasurySponsorV4", 8793: "TreasurySponsorV5", 6234: "SeatVaultV3", 6229: "SeatVaultV2",
                 6466: "SeatVaultV4", 8762: "SeatVaultV5", 8641: "SeatVaultV5 (replaced)", 6424: "StockVault"}
