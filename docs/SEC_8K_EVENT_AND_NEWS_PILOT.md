# SEC 8-K event and historical news pilot

The [reviewed SEC sample](../data/samples/sentiment/sec_8k_event_pilot_v1.json)
contains eight filings across five stocks. It records four distinct
leadership events, one breach, two follow-ups linked to their initial
events, and one compensation-only control. This was a manually selected
sample for checking labels and dates.

| Ticker | What the review found | Source |
| --- | --- | --- |
| MSFT | January breach disclosure and March update belong to one incident. | [January 8-K](https://www.sec.gov/Archives/edgar/data/789019/000119312524011295/d708866d8k.htm), [March 8-K/A](https://www.sec.gov/Archives/edgar/data/789019/000119312524062997/d808756d8ka.htm) |
| INTC | The February severance policy is a control. The December CEO resignation is a leadership event. | [February 8-K](https://www.sec.gov/Archives/edgar/data/50863/000005086324000033/intc-20240215.htm), [December 8-K](https://www.sec.gov/Archives/edgar/data/50863/000005086324000173/intc-20241201.htm) |
| SBUX | The CEO departure, interim appointment and successor announcement belong to one leadership transition. | [August 8-K](https://www.sec.gov/Archives/edgar/data/829224/000119312524200724/d848513d8k.htm) |
| AAPL | The planned CFO succession and the later appointment confirmation belong to one transition. | [August 8-K](https://www.sec.gov/Archives/edgar/data/320193/000114036124038601/ny20033611x3_8k.htm), [January 8-K](https://www.sec.gov/Archives/edgar/data/320193/000114036125000228/ef20040370_8k.htm) |
| NKE | The outgoing CEO and incoming replacement were disclosed in one leadership transition. | [September 8-K](https://www.sec.gov/Archives/edgar/data/320187/000032018724000053/nke-20240919.htm) |

Item 5.02 covers several kinds of disclosure, including some compensation
changes. Item 1.05 covers material cybersecurity incidents. The saved
2020–2025 SEC index inventory found 785 original 8-K records tagged 5.02
and one tagged 1.05 across the 50-stock universe. Those are counts of
item tags on original filings. The dataset gives news a role in finding
events outside what these two items capture.
[SEC Form 8-K guidance](https://www.sec.gov/rules-regulations/staff-guidance/corporation-finance-interpretations-cfis/exchange-act-form-8-k)

Keep the accession, source URL, official filing date and UTC acceptance
timestamp. For daily features in this pilot, a filing becomes eligible
from the next New York calendar date after its official filing date. Use
the first market session on or after that date. A follow-up keeps its own
eligibility date and shares the initial event ID, so an update can contribute
new information without retroactively changing the original record. Event
labels also stay separate from any later estimate of positive or negative tone.

## Free historical news

Use the **GDELT Project Article List** for a historical news pilot. Its
public file archive begins on January 1, 2020 and can be downloaded
without an account or API key. It contains headline metadata, publisher
links, descriptions where available, and a date derived from the
publisher or GDELT's observation. GDELT also provides a BigQuery table for
larger queries subject to Google Cloud quotas and pricing. Attribute the
metadata to the GDELT Project and link back to it. Keep links to the
original publishers.
[GDELT Article List documentation](https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/)
[GDELT terms](https://www.gdeltproject.org/about.html)

The **August 13, 2024, 13:02 UTC** archive batch contained 4,659 article
records, including coverage of the Starbucks CEO change by CNBC, NBC
News, and Business Insider. The next available minute checked contained
more coverage as well as unrelated Starbucks product coverage. These
news batches predate the August 14 SEC filing and show why each source
needs its own timestamp. A July 2025 batch also downloaded successfully.
Several other minute URLs returned 404. Overall 50-stock coverage remains
unmeasured.
[August 13 13:02 UTC archive](https://data.gdeltproject.org/gdeltv3/gal/20240813130200.gal.json.gz)
[August 13 13:03 UTC archive](https://data.gdeltproject.org/gdeltv3/gal/20240813130300.gal.json.gz)

For a daily news feature, save the archive batch time and the timestamp
reported by GDELT separately. Require at least the batch time before
using the article in a historical feature. If the reported date is later
than the batch, defer the article until the later date and flag it. Apply
the next New York calendar day rule before joining it to market data.
Filter for articles where the company is the subject of the relevant
event, remove duplicate URLs, and group repeated reporting on the same
event. Record unavailable archive batches separately from batches with
zero relevant results.

The pilot supplies reviewed event evidence and a verified news source.
Measuring news coverage and generating daily sentiment features are
separate steps before evaluating either source in the prediction models.
