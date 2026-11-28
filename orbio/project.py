"""Orbio CREDIT protocol on Robinhood Chain (4663).
Addresses: orbio.so/protocol/agents "Contracts" section, read 2026-11-24. DEX contracts identified from bytecode (see README)."""
from common.chain import Project

P = Project("orbio", "ROBINHOOD_RPC_URL", {
    "CREDIT": "0xe33322da1380e61e5ae5dfb21e7f62924c73004c",
    "Staking": "0xe0710011278bfb63e57c5f227e5980984b1eddca",
    "Exchange": "0x6951ffd32630b05e06f50062aea801625a58ebc0",
    "Payout": "0x4cbbbf652b11ed1294df0ac49d8322394310cfc5",
    "AgentVault": "0x0e1651aec67b2a049a4fa6aeb6c1c305aabfc35b",
    "EthBridge": "0x08c5b6daf7363ee75789d68d7ee522de7d94b396",
    "SolBridge": "0x8ff55f695ea3ca21a819c5411ffe907c4cd6c3c3",
    "ORBIO": "0xaa07a0e9209e16ac99708c3ec70159c6ef3128a3",
    "USDG": "0x5fc5360d0400a0fd4f2af552add042d716f1d168",
    "NVDA": "0xd0601CE157Db5bdC3162BbaC2a2C8aF5320D9EEC",
    # not on Orbio's page: identified by bytecode / view calls
    "UniV4PoolManager": "0x8366a39cc670b4001a1121b8f6a443a643e40951",  # has unlock() + protocolFeeController()
    "UniV3 USDG/CREDIT 1%": "0x8c850b76e519fe8dd947ea72d2834577ca5a63c3",  # token0=USDG token1=CREDIT fee=10000
    "ExchangeFeeRecipient": "0xbcab7ed9e912f88200c1572428a7bfcc463201dd",  # Exchange.feeRecipient()
})
DEX = {"UniV4PoolManager", "UniV3 USDG/CREDIT 1%"}
TOKENS = ["CREDIT", "ORBIO"]
EXTERNAL = DEX | {"USDG", "NVDA"}  # not Orbio's contracts: left off the trust card
MULTICALL3 = "0xcA11bde05977b3631167028862bE2a173976CA11"
