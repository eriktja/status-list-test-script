Copilot Instructions
Project Overview
This repository contains a Python test script that validates the bit encoding of an IETF Token Status List endpoint implemented in a separate Java Spring application.
The script fetches an application/statuslist+jwt JWT from a REST endpoint, decodes and decompresses the status list payload, and prints compact ranges of the actual status values.
Relevant spec: draft-ietf-oauth-status-list

Project Structure
sl_test.py   # Main inspection script

Key Concepts
Status List encoding (per IETF spec)

The JWT payload contains a status_list claim with two fields:

bits — number of bits per status entry (1, 2, 4, or 8)
lst — encoded compressed bytes for the packed status values; decode the text form before zlib decompression


Status values are packed LSB-first within each byte
Reading index i: byte = i // (8 / bits), offset = (i % (8 / bits)) * bits

Supported status values
Value1-bit meaning2-bit meaning0VALIDVALID1INVALIDINVALID2—SUSPENDED3—APPLICATION_SPECIFIC

How to Add Tests
Print out a truncated version of the status list in the following format

Status ranges
=======================
Index range   | Status
--------------+---------------------
0-7           | VALID
8-15          | INVALID
16-23         | SUSPENDED
24-31         | APPLICATION_SPECIFIC
32            | INVALID
33-115000     | VALID
115001        | SUSPENDED
115002-200000 | VALID

Conventions for New Test Code

1. Code structure: keep helper functions pure, place them above run_tests(), and preserve the current script behavior unless the user asks to change it.
2. Bit reading: use get_status(raw, bits, index) for all bit reads instead of duplicating the bit arithmetic.
3. Dependencies: avoid third-party libraries beyond requests; use the standard library for decoding.


Running the Script
pip install requests
python sl_test.py -url http://your-endpoint/lists/1
If no URL is provided, it defaults to ENDPOINT_URL at the top of the file.
Configure the endpoint by editing ENDPOINT_URL at the top of the file before running; do not assume CLI or fixture-based configuration unless the user asks for it.


What Copilot Should Help With

Improving the compact ASCII table output for edge cases or large lists
Extending the script to test multiple endpoints or multiple bits configurations in one run
Writing a pytest-compatible version of the test runner if the project moves to a proper test framework
Diagnosing bit arithmetic issues — always reference the LSB-first packing from the spec above

What Copilot Should Avoid

Adding JWT signature verification (out of scope for this script)
Introducing new dependencies beyond requests
Refactoring the script into a class-based test structure unless explicitly asked