"""Shared Elysium connection + Aether addresses (from aetherliquid.xyz/docs, 2026-11-06)."""
import os
from pathlib import Path
from web3 import Web3

for line in (Path(__file__).parent / ".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

w3 = Web3(Web3.HTTPProvider(os.environ["ELYSIUM_RPC_URL"]))

A = {k: Web3.to_checksum_address(v) for k, v in {
    "ShapeManager": "0x857500c84f422ad5c9cc5d7d658bdbfc35da7c7b",
    "ShapeManagerV4": "0x75334356d4642932f36084a31dd52de3acc78b18",
    "Treasury": "0xb3c8555a99409851eEe175E87266df9A5fA92D9C",
    "Owner": "0x39e295B10337C8eFdB4d428174472eb5b6b472fD",
    "AETHER": "0xf31BceD2eA8F160052D54c8a3fD03381FEDD8E0D",
    "Staking": "0x7bC0adb963A271f6a2998dAb3844070eA149B53B",
}.items()}


def sel(sig):
    return Web3.keccak(text=sig)[:4].hex()


def selectors(addr):
    """4-byte selectors found as PUSH4 operands in runtime bytecode (no ABI needed)."""
    code = bytes(w3.eth.get_code(addr))
    out, i = set(), 0
    while i < len(code):
        op = code[i]
        if op == 0x63:
            out.add(code[i + 1:i + 5].hex())
        i += 1 + (op - 0x5F if 0x60 <= op <= 0x7F else 0)
    return out


def call(addr, sig, *types_args):
    """Call a no-arg (or simple) view; returns raw bytes or None on revert."""
    try:
        return bytes(w3.eth.call({"to": addr, "data": "0x" + sel(sig)}))
    except Exception:
        return None
