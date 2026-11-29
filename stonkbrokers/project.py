"""StonkBrokers (stonkbrokers.io, by Clutch Markets) on Robinhood Chain (4663).
Addresses: stonkbrokers.io/docs "Contract addresses" + hook "Fee recipients and ownership" table, read 2026-11-28 (cache/docs.html).
Docs: Anvil desk fee 9.99% of curve value = 66% desk / 25% Intern Clock In / 9% treasury; intern mint $20 ETH (25% Intern Clock In,
rest treasury) + 999+ STONKBROKER (treasury); broker activation 66,666-1,666,666 STONKBROKER (docs: 50% burned, 50% protocol by default);
Interns royalties 9.99% -> Intern Clock In. Fixed supply, no team allocation (whitepaper summary)."""
from common.chain import Project

P = Project("stonkbrokers", "ROBINHOOD_RPC_URL", {
    "STONKBROKER": "0xe934e36a439c94017b64a3fece66af12099abf50",
    "Treasury": "0xb668382cF44038a3E8140E789060F6A809787CDa",  # "Protocol recipient (StonkBrokers treasury)"
    "OpsDeployer": "0xD4aF10Bc56b08f8fc2990a3ADeeD4b757ae6A26C",  # "Owner (StonkBrokers ops deployer)"
    "CompanySafe": "0x6D6981459be6EB09C778d98527bCCc1a235bbb26",  # "Pending owner, company Safe (2 of 3)"
    "Brokers": "0x539cdd042c2f3d93ebc5be7dfff0c79f3b4fabf0",  # NFT collection, 4,444
    "ActivationManager": "0xacd5ae3c060c1137fe2ee86b0ab2ef697456f664",
    "BrokerClockIn3": "0xf4129019d8838f2555bdc8ecb3024a02145dbc58",
    "InternClockIn3": "0xf90a384936af8e6fd1c6c0f9ca804da5395bc059",
    "ClockIn21": "0x1f12fe622c11947f93f53d63f68f7f46b6d081c9",  # retired
    "StockBooster": "0x038a7f4e4e89448ad74e044337c9ac25c11e726b",  # Clock In v1, retired
    "OvertimeBooster": "0xf9ca5f6d8622c82758914681a12674e2d489259a",  # retired
    "AMMVault": "0xe302733accf4800146e55fc45b46b4e4ffc032d2",
    "LoanVault": "0xa7b9ac696b252b79568a5a01b2fd02177ef23664",
    "Escrow": "0x799ae26fa515cef145e8bc8636f7fff87b05cf62",
    "Interns": "0xfc4b0c4f464dc3037cf013934648a8a726d565a5",  # 8,888, ERC-721C
    "InternActivationManager": "0x668ea9e44e0ceb5b203067873e0b9bcdf2214b37",
    "InternClockIn3Gen1": "0xb6573Dd536F6268A9d028adeC00F08918830F55d",  # retired, swept
    "PayrollEscrow": "0x97Ad779D5e9Be49541F6aBEb5391F17cca21a491",
    "InternExchange": "0xDea32D8AEE85B41A0f320Ff823e4625AAB01f518",  # Anvil desks factory/registry/router
    "SafetyDepositClockIn": "0x55642a3f10f1af5145d3d59021b1d6b03bb8692c",  # locker fee router
    "LauncherFactory": "0x80a77001456bc986083678F9a112B1EC2Aa07281",
    "LaunchFeeRouter": "0x74F161cfd4035Be8F1606e6604a34548c89447a5",
    "LauncherClockInPot": "0x2098270d97c0cD0cdEC27296343ce76d7285Ebbe",
    "IcoBonusKickstarter": "0x2B937fF27D117bDDB409B6da4Ee222F65102f270",
    "WETH": "0x0bd7d308f8e1639fab988df18a8011f41eacad73",
})
TOKENS = ["STONKBROKER"]
EXTERNAL = {"WETH"}  # not StonkBrokers' contract: left off the trust card
DEAD = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
