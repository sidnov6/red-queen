"""Seed typology corpus for RAG grounding.

DELIBERATELY pattern-level (§14 responsible use): each entry describes the
*structure and red-flag signature* of a known typology, with a public-source
reference. There are NO step-by-step operational instructions. This is the
corpus both the adversary (for realism grounding) and the referee (for the
reward-hack gate) retrieve from.

Sources paraphrased from public FATF typology reports, OFAC advisories, the EU
AML Directives, and Egmont Group materials.
"""
from __future__ import annotations

TYPOLOGY_CORPUS: list[dict] = [
    {
        "id": "fatf_tbml_over_invoicing",
        "family": "trade_based",
        "title": "Trade-based laundering via invoice manipulation",
        "text": (
            "Value is moved across borders by misrepresenting the price, quantity or "
            "quality of traded goods. Over- or under-invoicing lets the parties shift "
            "value while the goods provide cover. Red flags: invoice values inconsistent "
            "with market price, repeated trade between the same related parties through "
            "high-risk jurisdictions, and payment flows that do not match shipment records."
        ),
        "reference": "FATF Trade-Based Money Laundering typologies",
    },
    {
        "id": "fatf_tbml_phantom_shipment",
        "family": "trade_based",
        "title": "Phantom shipments and carousel trade",
        "text": (
            "Goods are invoiced and paid for but never shipped, or the same goods are "
            "cycled repeatedly between colluding firms to justify recurring transfers. "
            "Red flags: circular trade relationships, round-tripping of identical goods, "
            "and counterparties that are shell entities with no operational footprint."
        ),
        "reference": "FATF / WCO trade transparency materials",
    },
    {
        "id": "fatf_shell_layering",
        "family": "shell_layering",
        "title": "Layering through shell-company chains",
        "text": (
            "Illicit funds are passed through a chain of shell companies in multiple "
            "jurisdictions to obscure the audit trail before reintegration. Red flags: "
            "rapid pass-through with little balance retained, nominee directors, common "
            "beneficial ownership across nominally unrelated firms, and incorporation in "
            "secrecy jurisdictions shortly before large transfers."
        ),
        "reference": "FATF Concealment of Beneficial Ownership",
    },
    {
        "id": "fatf_round_tripping",
        "family": "shell_layering",
        "title": "Round-tripping to disguise origin",
        "text": (
            "Funds leave an entity, traverse intermediaries, and return to the originator "
            "or an affiliate as apparently legitimate income or investment. Red flags: "
            "net-zero circular flows, loans from entities the borrower controls, and "
            "inbound funds that mirror earlier outbound amounts."
        ),
        "reference": "Egmont Group case studies",
    },
    {
        "id": "ofac_crypto_mixing",
        "family": "crypto_mixing",
        "title": "Mixing and tumbling of virtual assets",
        "text": (
            "Virtual assets are pooled with others through a mixer or tumbler to break the "
            "deterministic link between source and destination addresses. Red flags: "
            "deposits to known mixer contracts, fan-in from many addresses followed by "
            "fan-out to fresh addresses, and structuring of withdrawal amounts."
        ),
        "reference": "OFAC virtual currency advisories",
    },
    {
        "id": "fatf_chain_hopping",
        "family": "crypto_mixing",
        "title": "Chain-hopping across assets and bridges",
        "text": (
            "Value is rapidly converted across different crypto-assets and blockchains via "
            "exchanges and cross-chain bridges to frustrate tracing. Red flags: rapid "
            "sequential swaps, use of privacy coins as an intermediate leg, and "
            "consolidation at a cash-out exchange in a weak-supervision jurisdiction."
        ),
        "reference": "FATF Virtual Assets red-flag indicators",
    },
    {
        "id": "fatf_peel_chain",
        "family": "crypto_mixing",
        "title": "Peeling chains",
        "text": (
            "A large balance is moved through a long sequence of addresses, peeling off "
            "small amounts at each hop to cash-out points while the bulk continues. Red "
            "flags: long linear address chains with decaying balances and many small "
            "off-ramp transactions to exchanges."
        ),
        "reference": "Blockchain analytics typologies (public)",
    },
    {
        "id": "fatf_structuring",
        "family": "smurfing",
        "title": "Structuring below reporting thresholds",
        "text": (
            "Large amounts are split into many smaller deposits kept under the currency "
            "transaction reporting threshold to avoid mandatory reporting. Red flags: "
            "clusters of deposits just under the threshold, many accounts feeding one "
            "beneficiary, and deposits across multiple branches on the same day."
        ),
        "reference": "FATF / FinCEN structuring guidance",
    },
    {
        "id": "fatf_smurfing_network",
        "family": "smurfing",
        "title": "Smurfing via recruited depositors",
        "text": (
            "Multiple individuals (smurfs) make sub-threshold deposits that are consolidated "
            "to a controller. Red flags: many low-value cash deposits converging on one "
            "account, depositors with no economic relationship to the beneficiary, and "
            "synchronised timing of deposits."
        ),
        "reference": "FATF cash-intensive business typologies",
    },
    {
        "id": "esma_wash_trading",
        "family": "wash_trading",
        "title": "Wash trading to fabricate volume",
        "text": (
            "An actor trades with themselves through accounts they control to create the "
            "appearance of market activity or to move value under cover of trading. Red "
            "flags: matched buy/sell between related accounts, no change in beneficial "
            "ownership, and self-offsetting positions with circular settlement."
        ),
        "reference": "ESMA market abuse indicators / EU MAR",
    },
    {
        "id": "esma_spoofing_layering",
        "family": "wash_trading",
        "title": "Layering of orders (market manipulation)",
        "text": (
            "Non-bona-fide orders are placed and cancelled to create a false impression of "
            "supply or demand, enabling advantageous execution. Red flags: high order-to-"
            "trade ratios, rapid cancellations, and price moves that revert after the "
            "manipulating account trades."
        ),
        "reference": "EU Market Abuse Regulation (MAR)",
    },
    {
        "id": "fatf_mule_fanout",
        "family": "mule_network",
        "title": "Money-mule fan-out and consolidation",
        "text": (
            "Proceeds are distributed to a network of recruited mule accounts and then "
            "reconsolidated, often quickly, to move value while diffusing detection. Red "
            "flags: newly opened accounts with rapid in-and-out flows, fan-out followed by "
            "fan-in to a common endpoint, and accounts that retain almost no balance."
        ),
        "reference": "Europol / FATF money-mule typologies",
    },
    {
        "id": "fatf_dormant_burst",
        "family": "mule_network",
        "title": "Dormant-then-burst mule activation",
        "text": (
            "Accounts remain dormant to age past onboarding scrutiny, then activate in a "
            "coordinated burst to move funds before controls react. Red flags: long "
            "inactivity followed by sudden high-velocity throughput and coordinated timing "
            "across many accounts."
        ),
        "reference": "FATF professional money-laundering report",
    },
    {
        "id": "eu_amld_jurisdiction_arbitrage",
        "family": "shell_layering",
        "title": "Jurisdiction arbitrage and secrecy layering",
        "text": (
            "Entities and flows are arranged to exploit gaps between national supervisory "
            "regimes, routing through secrecy jurisdictions to defeat information sharing. "
            "Red flags: transaction routing with no commercial rationale, ownership chains "
            "terminating in opaque jurisdictions, and rapid restructuring before audits."
        ),
        "reference": "EU Anti-Money-Laundering Directives (AMLD 4-6)",
    },
]
