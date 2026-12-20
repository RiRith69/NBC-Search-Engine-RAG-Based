# 12 · Delivery and source register

## What the sample includes

The four short passages in [excerpts.json](../sample/excerpts.json) are historical examples for testing keyword search. Text was checked against the linked documents with whitespace normalized. They are incomplete and may have been superseded. The source PDFs remain on NBC's servers.

| Topic | Original document and location |
| --- | --- |
| Liquidity | [Liquidity risk management framework, page 3](https://web.nbc.gov.kh/download_files/legislation/prakas_eng/2017-Prakas-on-Liquidity-Risk-Management-Framework-for-BFIs.pdf#page=3) |
| Capital | [Capital buffer, page 2](https://www.nbc.gov.kh/download_files/legislation/prakas_eng/2025_B37_025_536_Proko_Prakas_on_Capital_Buffer_in_Deposit_Taking.pdf#page=2) |
| Loans | [Asset classification and provisioning, page 3](https://www.nbc.gov.kh/download_files/legislation/prakas_eng/43.pdf#page=3) |
| Reserves | [Maintenance of minimum reserve requirement, page 2](https://www.nbc.gov.kh/download_files/legislation/prakas_eng/44.pdf#page=2). The Prakas number comes from [Appendix 1](https://www.nbc.gov.kh/download_files/legislation/prakas_eng/44.pdf#page=8). |

The liquidity title follows the NBC filename. The number mentioned inside its excerpt refers to another document, so it is not used as that card's Prakas number. No internal chunk or document ID was assigned to a public excerpt. Links require internet access and their future availability depends on NBC.

## What remains private

The original notebook and prompt files are in `originals`. The package omits local credentials, database files, volumes, embeddings, virtual environments and downloaded dependencies. No existing PostgreSQL record was accessed or changed during this build.

## To complete the existing hybrid integration

The missing materials are the current repository or the relevant files below.

- NBC project README, dependency specifications and a sanitized Compose file showing the port mapping
- Hybrid evaluation notebook and the functions it imports for query embeddings, dense retrieval, BM25 and RRF
- Read-only schema description, column types, source metadata mapping and an approved set of baseline results

Keep passwords, connection strings, API keys and Docker volumes private. Inspect these materials before deciding how the adapter should map the original results. The sample's ranking is not evidence of the original hybrid system's accuracy.
