#!/usr/bin/env python3
"""Gör om fel från xcodebuild till GitHub-anteckningar (syns på körningens sida och via GitHubs API)."""
import os
import re
import sys

root = os.environ.get("GITHUB_WORKSPACE", "") + "/"
seen = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.match(r"^(/[^:]+):(\d+):(?:(\d+):)? (?:fatal )?error: (.*)$", line.strip())
    if m:
        path, ln, col, msg = m.groups()
        key = (path, ln, msg)
        if key in seen:
            continue
        seen.append(key)
        rel = path.replace(root, "")
        print(f"::error file={rel},line={ln},col={col or 1}::{msg}")
    elif re.search(r"(error:|\*\* (BUILD|TEST) FAILED|Test Case .* failed|XCTAssert)", line) and len(seen) < 40:
        msg = line.strip()[:300]
        if msg not in [s[2] for s in seen]:
            seen.append(("", "", msg))
            print(f"::error::{msg}")
    if len(seen) >= 40:
        break
