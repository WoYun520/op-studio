# Web Studio

A static site builder, a browser audit and six commercial landing page blueprints.
The working template implements `saas-flagship-launch`. The other five entries in
[blueprints.json](blueprints.json) are design recipes. Each describes the offer,
required evidence, sections, interaction states, mobile layout, palette and type.

| Blueprint | Intended decision |
| --- | --- |
| saas-flagship-launch | Inspect a sample handoff and draft a request |
| b2b-enterprise-solution | Review evidence and hosting responsibilities |
| agency-commercial-redesign | Compare changes and request a scope review |
| ai-workspace-pricing-hub | Compare seats and billing terms |
| single-product-commerce | Inspect a product variant and order terms |
| local-premium-booking | Select a service and check availability |

## Build and check locally

Use Python 3.11+ with Chrome installed. From this directory, install the
requirements in a virtual environment once. Use an empty destination outside
the source tree. The default example needs no media directory.

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_web_studio
python web_studio.py release --brief site-brief.json --out delivery
```

`release` runs `build`, `audit` and `export` in order. Each can also run alone
with the same `--out`. To use a specific browser, set `CHROME_PATH` or supply
`--chrome /path/to/executable`. The audit serves the deployment on loopback,
blocks external page requests and checks 1920, 1440, 1024, 768 and 390 pixel
widths. It exercises keyboard, touch, downloads, price calculations, FAQ,
validation, draft contents and focus return. It reports actual font use,
contrast, overflow, text overlap, load errors and the initial viewport.
The first-view sample at DOM + 50 ms measures local rendering only.

The generated `deploy-bundle` and fixed-order, fixed-time ZIP contain only the
static site, downloads, notes and licenses. No upload happens. A changed file
invalidates export. Rebuilds refuse to overwrite manual edits. Keep audit
records and the input brief outside the served folder.

```sh
python web_studio.py qa --out delivery
python check_mcp.py /path/to/op-host-web-server
```

The optional QA command captures real desktop and phone states for manual
review. Fill the generated worksheet, then run `judge --out delivery` via the
same CLI to check the frame hashes. The optional MCP check uses standard
`batch_get` over stdio to read the six records from text layers in a disposable
document and verify the editable solar disc. It needs no host extension.

## Customize the example

[site-brief.json](site-brief.json) owns the copy, page and form labels, example
terms, rates, currency symbol, discounts, contact route, assets and credits.
Keep the three workflows, two comparison variants and three plan rows. Prices
are positive whole currency units. A null final rate means custom terms. The
annual label must include `{total}`. The example is fictional. Replace its
claims and verify rights and offer terms before publishing.

Leave `inbox` null for a local text draft. A configured address also enables a
mailto link. The visitor decides whether to send it. There is no backend,
booking, payment, analytics or automated submission.

With `artwork` set to `generated`, [artwork.py](artwork.py) constructs six SVGs
and a matching editable .op file. The two coast views share all geometry and
differ only in the fill of the Sun layer. For your own files, set `artwork` to
`local` and use bare filenames in a sibling `media` directory. Use cleared,
metadata-free PNG, JPEG or WebP files, 16:9 studies, a matching pair of
comparison sizes and inspected downloads. Local .op files may contain embedded
material. Check their contents separately before distribution.

The builder converts only the repository's DM Sans and JetBrains Mono variable
fonts from `crates/op-host-desktop/assets/fonts` to WOFF2. It copies both full
SIL OFL 1.1 notices from `packaging/shared/fonts` beside them. Keep these files
with the deployment.
