"""Glue between storage and the risk score: score listings and persist the result.

The score is transparent rules only: the red-flag phrases ([risk.text_fallback] and [[risk.red_flags]] in
rules.toml) and the listing signals ([risk.signals]). The small trained text model (app/ml/models.py
RiskModel) is no longer used: it changed the band of 1 of 813 listings, was trained on mostly hand-written
scam examples with no expert labels, and could penalise unusual writing without saying why (December 2026)."""

import sqlite3

from . import db
from .ml.features import duplicate_texts, market_stats, risk_signals
from .ml.models import combine, fallback_text_probability

RISK_VERSION = "rules-v1 (red-flag phrases and listing signals)"


def assess(listings: list[dict], market: dict, context: list[dict] | None = None) -> tuple[list[dict], str]:
    """Risk assessment for each listing. `context` (default: the listings themselves) is used
    to find duplicated texts across the whole database."""
    text_probabilities, version = [fallback_text_probability(l) for l in listings], RISK_VERSION
    duplicates = duplicate_texts(context if context is not None else listings)
    results = [
        combine(probability, listing, risk_signals(listing, market, duplicates))
        for listing, probability in zip(listings, text_probabilities)
    ]
    return results, version


def rescore_all(conn: sqlite3.Connection) -> int:
    listings = db.all_listings(conn)
    results, version = assess(listings, market_stats(listings))
    for listing, result in zip(listings, results):
        db.save_risk(conn, listing["id"], result, version)
    return len(listings)
