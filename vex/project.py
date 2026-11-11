"""Vex. Chain and addresses not yet confirmed: set the RPC env var and fill the addresses from Vex's docs before running."""
from common.chain import Project

P = Project("vex", "ELYSIUM_RPC_URL", {
    # "Treasury": "0x...",
})
