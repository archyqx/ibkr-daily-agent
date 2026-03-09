# tools/canonicalization_regression.py
from __future__ import annotations

import sys

# ✅ 你只需要把这里的 import 改成你项目真实的 canonicalize 函数路径/函数名
# 例如：from libs.data_services_domain.canonicalize import canonicalize_url
from libs.data_services_domain.canonicalize import canonicalize_url  # type: ignore


def assert_eq(a: str, b: str, msg: str) -> None:
    if a != b:
        raise AssertionError(f"{msg}\nA: {a}\nB: {b}")


def main() -> None:
    # 1) trailing slash variants should canonicalize to same
    base = "https://ir.acme.com/news/releases/q4-earnings"
    variants = [
        base,
        base + "/",
        base + "/?utm_source=x",
        base + "?utm_source=x&utm_medium=y",
        base + "#section",
    ]

    canon = [canonicalize_url(u) for u in variants]
    for i in range(1, len(canon)):
        assert_eq(canon[0], canon[i], f"[P1-1] trailing slash/query/fragment not normalized for variant {i}")

    # 2) default ports
    assert_eq(
        canonicalize_url("https://example.com:443/a"),
        canonicalize_url("https://example.com/a"),
        "[P1] default https port not stripped",
    )
    assert_eq(
        canonicalize_url("http://example.com:80/a"),
        canonicalize_url("http://example.com/a"),
        "[P1] default http port not stripped",
    )

    # 3) host normalization (case)
    assert_eq(
        canonicalize_url("https://IR.ACME.com/news/releases/q4-earnings"),
        canonicalize_url("https://ir.acme.com/news/releases/q4-earnings"),
        "[P1] host not lowercased",
    )

    # 4) invalid URLs should not crash and should return ""
    bad = ["", "not a url", "http:///broken", "https://"]
    for u in bad:
        out = canonicalize_url(u)
        if out != "":
            raise AssertionError(f"[P1] invalid url should return empty string. input={u!r} output={out!r}")

    print("OK: canonicalization regression checks passed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"FAILED: {e}")
        sys.exit(1)
