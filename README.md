### TL;DR

- A web data contract checks candidate records before another job treats them as trusted input.
- The example uses a deterministic HTML adapter followed by a real JSON Schema validator with explicit format checking.
- Accepted records retain provenance, while rejected records retain their original values and validation errors.
- The local fixture contains four fictional laboratory records: two pass and two require review.

## Put a contract between collection and consumption

A web data contract makes the expected record shape executable at the boundary of a pipeline. A page can load successfully while its extracted records contain an unexpected category, a missing title, or a quantity that changed from a number to explanatory prose. HTTP success cannot answer those questions.

The scenario in this repository is a fictional shared laboratory directory. A downstream booking tool expects a room identifier, title, category, capacity, and retirement date. The adapter understands one small HTML layout, and the contract defines which resulting values the booking tool may consume. Neither stage books a room or updates another system.

The pipeline is: accepted HTML observation → explicit adapter → candidate envelope → schema validation → accepted and rejected files. Each boundary leaves an inspectable artifact. The committed [example report](examples/demo/report.md) comes from original local fixtures, rather than an authenticated service collection.

## Define required values before selecting elements

The record schema specifies required properties, allowed values, and whether null is meaningful. Open `record.schema.json` before changing the parser. Its `required` list includes `retired_at`, whose type allows a date string or null. An absent property therefore means something different from an explicit null.

The [JSON Schema object reference](https://json-schema.org/understanding-json-schema/reference/object) explains required properties and additional properties. This example sets `additionalProperties` to false, constrains identifiers to a laboratory pattern, restricts categories to `optics` and `robotics`, and requires integer capacities within the configured range. A new field needs an intentional contract decision.

Date strings also pass through an explicit `FormatChecker`. The [jsonschema validation interface](https://python-jsonschema.readthedocs.io/en/stable/validate/) documents that format checking needs that extra checker. A date such as an impossible day in February is rejected in the supplied tests. Adding a format name does not establish support for every possible format or optional checker dependency.

External schema references are disabled so validation stays offline. The validator does not fill defaults, turn numeric strings into integers, or erase unexpected fields. Rejected values remain available for diagnosis. A syntactically valid record can still describe an inaccurate room; this contract cannot establish real-world truth.

## Prepare an environment with reproducible inputs

The prerequisites are Python 3.10 or newer, a terminal, and permission to read the pages you choose. The offline demonstration needs no API key. Optional collection requires a valid `NSTDATA_API_KEY`, service access, and an authorized public HTTPS URL. Authenticated collection was not run for this publication package.

Run these commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The requirements pin the collection SDK, HTML parser, selector engine, and JSON Schema validator. The tests exercise the real installed SDK through a fictional loopback HTTP service, including referenced result reads. Those tests check the adapter contract; they do not establish cloud availability or the behavior of a particular public page.

## Convert a small HTML layout into candidates

The HTML adapter reads `article.record` elements and their `data-field` descendants. The fixture represents rooms as separate articles, which avoids depending on generated CSS class names. Missing elements remain missing properties instead of becoming empty placeholders.

Capacity has one documented adapter rule: ASCII decimal text becomes an integer. Text such as `many` stays a string and fails the integer constraint. A `retired_at` element with `data-null="true"` becomes null. These rules belong to this repository; they are not native AI extraction features of the collector.

Each candidate envelope contains a `record` plus `provenance`. The adapter records the source URL, row position, adapter name, and HTML SHA-256. The JSON Schema validates the record object. The envelope is a separate local structure, and the current provenance check only requires an object. Strengthen that check if your application needs signed observations or mandatory provenance fields.

```bash
python contracts.py demo --out runs/demo
```

The command prints the generated fixture counts:

```text
{"accepted": 2, "candidates": 4, "rejected": 2}
```

The demo command exits successfully when the fixture workflow completes. Its report still says `review`, because the fixture deliberately contains invalid rows. Read `report.json`, `accepted.json`, and `rejected.json` together; the summary alone cannot explain a failed field.

## Treat rejected rows as a separate output

Rejected rows contain a JSON pointer style path, the failing validator name, and a human-readable message. The unknown laboratory category fails `enum`; the malformed room also has missing, type, and date issues. Keeping multiple errors helps distinguish a changed layout from a single editorial mistake.

Use the normal validation command when the exit status should gate another local job:

```bash
python contracts.py validate --manifest fixtures/manifest.json --out runs/review
```

The supplied manifest produces exit code 2 because review is required. A fully accepted run returns 0. Output directories must be new, so repeating a command requires another destination. The tool never overwrites an existing report to make a later run look clean.

Inputs are bounded to ten pages per manifest, one hundred candidate records across the entire validation run, and two MiB per file. Failed, incomplete, unknown, and explicitly truncated observations are withheld. Their page-level reasons appear separately from schema errors. An empty candidate set is also a review outcome.

## Add collection only after the local contract works

Optional collection supplies HTML to the same local adapter. The [Nstdata Python SDK overview](https://docs.nstdata.io/docs/sdks/python/overview?utm_source=github-post&utm_content=web-data-contracts) describes the client integration, and the [SDK usage guide](https://github.com/nstdata-ai/crawl-py/blob/main/docs/guide.md) documents inline and referenced result getters. This repository requests HTML with `onlyMainContent` disabled, stores the returned content, and records the request settings before validation.

The following command requires your own valid key and an authorized target; authenticated service collection remains unrun. Set the environment variable locally without adding its value to files or commits.

```bash
python contracts.py collect --url https://example.com/ --out captures/labs
```

The collector creates `capture.json` and `manifest.json`. After checking that the observation is accepted and that the target actually matches the laboratory adapter, run the normal validation command with `captures/labs/manifest.json` and a new output directory. A generic homepage will not acquire laboratory records merely because collection succeeded.

Collection submits one task and performs required reference reads. A failed read remains review material; the tool does not automatically submit another paid task. Preserve the task identifier and investigate before deciding whether another observation is appropriate.

## Keep contract changes visible

Contract changes need a fixture that demonstrates the intended consumer behavior. A newly supported category should have an accepted example, while a typo should remain rejected. Compare the accepted output before connecting it to production storage.

```bash
python -m unittest discover -s tests -v
```

The tests cover required values, nullability, integer handling, enums, extra properties, format checks, immutable inputs, size limits, and real SDK request serialization. Collect only permitted directory content and retain the minimum evidence needed to explain a rejection. Private operational pages should remain outside a public example repository.

## FAQ

**Q: Does the collector extract records using an AI schema?**

No. The collector retrieves HTML, the local adapter creates records, and jsonschema checks their structure.

**Q: Can a null retirement date replace a missing date field?**

No. The schema requires the property and separately allows null as its value. Missing and null have different results.

**Q: Why does the sample validation command return 2?**

Exit code 2 means review is required. The fictional input deliberately includes two rejected records; inspect their retained errors.

**Q: What happens when the page layout changes?**

The adapter may produce missing fields or withhold the page. Update selectors against an authorized saved page and add a regression fixture before accepting the new output.

**Q: Can this run without Nstdata credentials?**

Yes. The fixtures, validator, reports, and local tests run without service credentials. Only the optional collection command needs a valid key.
