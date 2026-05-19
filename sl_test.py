"""
IETF Token Status List inspection script
https://www.ietf.org/archive/id/draft-ietf-oauth-status-list-06.txt

Fetches a status list JWT and prints compact ranges of actual status values.
"""

import requests
import base64
import zlib
import json
import sys

# ── Configuration ─────────────────────────────────────────────────────────────

ENDPOINT_URL = "http://status-list:9288/lists/1"  # your Spring endpoint

# ── JWT Decoding ───────────────────────────────────────────────────────────────

def base64url_decode(s: str) -> bytes:
    """Decode base64url without padding."""
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)


def decode_lst_bytes(lst: str) -> bytes:
    """Decode the status list bytes from either base64url or hex text."""
    if len(lst) % 2 == 0:
        try:
            return bytes.fromhex(lst)
        except ValueError:
            pass

    return base64url_decode(lst)


def decode_jwt_payload(token: str) -> dict:
    """Decode JWT payload without verifying signature."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError(f"Expected 3 JWT parts, got {len(parts)}")
    return json.loads(base64url_decode(parts[1]))


# ── Status List Decoding ───────────────────────────────────────────────────────

def decode_status_list(payload: dict) -> tuple[bytes, int]:
    """
    Extract and decompress the status list from the JWT payload.
    Returns (raw_bytes, bits_per_status).
    """
    status_list = payload.get("status_list")
    if not status_list:
        raise ValueError("No 'status_list' claim found in JWT payload")

    bits = status_list.get("bits")
    lst  = status_list.get("lst")

    if bits not in (1, 2, 4, 8):
        raise ValueError(f"Invalid bits value: {bits}")
    if not lst:
        raise ValueError("No 'lst' field in status_list claim")

    compressed = decode_lst_bytes(lst)
    for wbits in (-15, zlib.MAX_WBITS, zlib.MAX_WBITS | 16):
        try:
            raw = zlib.decompress(compressed, wbits)
            break
        except zlib.error:
            continue
    else:
        raise ValueError("Unable to decompress status list; unsupported compression format")

    return raw, bits


def get_status(raw: bytes, bits_per_status: int, index: int) -> int:
    """Read the status value at the given index."""
    statuses_per_byte = 8 // bits_per_status
    byte_index  = index // statuses_per_byte
    bit_offset  = (index % statuses_per_byte) * bits_per_status
    mask        = (1 << bits_per_status) - 1

    if byte_index >= len(raw):
        raise IndexError(f"Index {index} out of range (list has {len(raw) * statuses_per_byte} entries)")

    return (raw[byte_index] >> bit_offset) & mask


STATUS_NAMES = {
    1: {0: "VALID", 1: "INVALID"},
    2: {0: "VALID", 1: "INVALID", 2: "SUSPENDED", 3: "APPLICATION_SPECIFIC"},
}

def status_name(bits: int, value: int) -> str:
    return STATUS_NAMES.get(bits, {}).get(value, f"UNKNOWN({value})")


def iter_status_ranges(raw: bytes, bits_per_status: int):
    """Yield contiguous status ranges as (start, end_exclusive, value)."""
    total_entries = (len(raw) * 8) // bits_per_status
    if total_entries == 0:
        return

    start = 0
    current = get_status(raw, bits_per_status, 0)

    for index in range(1, total_entries):
        value = get_status(raw, bits_per_status, index)
        if value != current:
            yield start, index, current
            start = index
            current = value

    yield start, total_entries, current


def format_index_range(start: int, end_exclusive: int) -> str:
    """Format an inclusive index range, collapsing single-entry ranges."""
    end_inclusive = end_exclusive - 1
    if start == end_inclusive:
        return str(start)
    return f"{start}-{end_inclusive}"


def get_endpoint_url() -> str:
    """Return the endpoint URL from argv when provided, else the default."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    return ENDPOINT_URL


# ── Test Runner ────────────────────────────────────────────────────────────────

def run_tests():
    endpoint_url = get_endpoint_url()

    print(f"Fetching status list from {endpoint_url} ...\n")

    resp = requests.get(endpoint_url, headers={"Accept": "application/statuslist+jwt"}, timeout=5)
    resp.raise_for_status()

    token = resp.text.strip()
    payload = decode_jwt_payload(token)
    raw, bits = decode_status_list(payload)

    total_entries = (len(raw) * 8) // bits
    print(f"  bits_per_status : {bits}")
    print(f"  compressed size : {len(decode_lst_bytes(payload['status_list']['lst']))} bytes")
    print(f"  decompressed    : {len(raw)} bytes")
    print(f"  total entries   : {total_entries}")
    print()

    ranges = list(iter_status_ranges(raw, bits))
    range_width = max(len("Index range"), *(len(format_index_range(start, end)) for start, end, _ in ranges))
    status_width = max(len("Status"), *(len(status_name(bits, value)) for _, _, value in ranges))

    print("Status ranges")
    print("=" * (range_width + status_width + 3))
    print(f"{'Index range':<{range_width}} | {'Status':<{status_width}}")
    print(f"{'-' * range_width}-+-{'-' * status_width}")

    for start, end, value in ranges:
        print(f"{format_index_range(start, end):<{range_width}} | {status_name(bits, value):<{status_width}}")


if __name__ == "__main__":
    run_tests()
