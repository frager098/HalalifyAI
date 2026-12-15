# Alternative providers for the 28 open screening cases

## Muslim Xchange

Muslim Xchange is the closest alternative found for a three-stock trial. It advertises historical Shariah compliance data and reports under multiple rulebooks, including FTSE. Its published API lists `ImpureSeg` for identified business activities, `ImpureSegPct` for their share of revenue, `InterestPct` for interest income as a share of revenue, and `TotalImpurePct` for the combined share. Its methodology describes a full data record for institutional clients. These public materials do not establish that the documented API delivers a historical export with exact USD amounts and issuer-level references for the 31 December 2025 cutoff. [Historical data service](https://muslimxchange.com/data-service/) · [API fields](https://muslimxchange.com/api-access/) · [Screening methodology](https://muslimxchange.com/shariah-screening-methodology/)

The documented ticker endpoint returned **HTTP 401** for MSFT, V and PEP without credentials. The API documentation specifies authentication. Placeholder examples, ratios and public verdicts do not supply the missing historic USD figures. Coverage and licensing for the original 28 tickers remain to be confirmed. No vendor records were imported for this run.

## Alternatives for business revenue

- **S&P Global Business Involvement Screens** documents actual revenue where available, estimates and proxy observations, plus analyst explanations and source references. It can help with particular activities, but the availability date, the activity coverage and the use of estimates need checking. It does not establish standalone gross interest for the three priority companies. [Product](https://www.spglobal.com/sustainable1/en/solutions/business-involvement-screens) · [Data methodology](https://portal.s1.spglobal.com/survey/documents/SP_Global_Business_Involvement_Screens_Methodology.pdf)
- **FactSet RBICS with Revenue** maps reported segment revenue to granular industries and offers historical US coverage. It can support segment classification where the issuer reports the relevant activity. Industry mappings cannot establish an amount when a company reports only a broader segment. [FactSet coverage](https://insight.factset.com/resources/factset-revere-business-industry-classifications-datafeed)

## Sample acceptance

Request the historical export from Muslim Xchange for the same fiscal periods and filings listed in the [28-stock evidence request](screening_provider_request_20261210.md). Start with MSFT (year ended 30 June 2025), V (year ended 30 September 2025) and PEP (year ended 28 December 2024). The sample needs gross interest earned and prohibited revenue by activity in USD, the total revenue used, any other non-permitted income, and source page references with information available by 31 December 2025. Use provider ratios as supporting evidence. Keep amounts derived from rounded ratios, combined interest and dividend lines, or vendor estimates labeled separately. Apply the project's existing rules only after source and scope review.

## Rerun

The same registered historical evidence was rerun because no suitable provider file was available. The result was **22 initial-filter failures, 28 needing review, and zero confirmed passes**. All 50 decisions matched V12. [Rerun table](../reports/screening/ftse_yasaar_2025_alternative_source/results.csv) · [Rerun verification](../reports/screening/ftse_yasaar_2025_alternative_source/result_checks.json)
