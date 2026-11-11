"""Aether on Elysium (chain 99901). Addresses from aetherliquid.xyz/docs, 2026-11-06."""
from common.chain import Project

P = Project("aether", "ELYSIUM_RPC_URL", {
    "Treasury": "0xb3c8555a99409851eEe175E87266df9A5fA92D9C",
    "ShapeManager": "0x857500c84f422ad5c9cc5d7d658bdbfc35da7c7b",
    "ShapeManagerV4": "0x75334356d4642932f36084a31dd52de3acc78b18",
    "Owner": "0x39e295B10337C8eFdB4d428174472eb5b6b472fD",
    "AETHER": "0xf31BceD2eA8F160052D54c8a3fD03381FEDD8E0D",
    "Staking": "0x7bC0adb963A271f6a2998dAb3844070eA149B53B",
})

API = "https://aether-indexer.onrender.com/v1/"
WHYPE = {"0xba876237b0f021a6c6d852d6c26e107997cc5e81", "0x0269031ace34a7821e9d9980d087c35ce7c19eef"}
SWAP_SRC = "0x6131b5fae19ea4f9d964eac0408e4408b66337b5"  # contract paying native HYPE into treasury; assumed swap fee
ROUTER = "0x8f10b468b06c6fd214b65f87778827f7d113f996"  # router the treasury sells non-HYPE fee tokens into
V4_PMS = {"Uniswap": "0x73a3098520404f4ea174788bab5f0e04810e6460",
          "ElysPump": "0x1f9b957071228a3190280e062cc62a3f66b6a13a"}
