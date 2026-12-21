# Cover and brand kit

Generate six editable OP Studio documents offline. The social set includes a layered architectural cover, a banner with a square-safe title, a break-even chart and a single-layer edit comparison. The two client sheets add an A4 quote and a landscape identity guide.

Use Python 3.12 in this directory. Work in a virtual environment and choose an empty output directory.

```sh
python -m pip install -r requirements.txt
python build.py --out out/set
python build.py briefs/02-wechat-banner-235x1.json --out out/social \
  --watermark custom --signature 'Demo Studio'
python -m unittest -v test_cover
```

Open a file in [masters](masters) directly or copy a [brief](briefs) and edit its values. Keep the ID and choose the corresponding schema. Examples carry a visible disclosure. Verified figures need a source. For 03, change the three expense amounts along with the fixed total. For 04, the test reverts only the photo caption and checks the changed pixel bounds.

The default is `--watermark none` with an empty signature. Only 01–04 accept custom text. The generator rejects signatures on 05 and 06, including unrecognized fields in a brief. Review your actual copy, including contact and studio names, before release.

## Copy policy

`--policy path/to/rules.json` replaces selected lists from [policy.json](policy.json). Omitted groups inherit their defaults. An empty list disables a group. Terms are literal substrings, normalized with Unicode NFKC, case folding and whitespace removal. For example, to enable a comparison check and disable promotions, save this JSON locally.

```json
{"comparisons":["twice as fast"],"promotions":[]}
```

The five groups are claims, placeholders, promotions, comparisons and terminology. The first two have built-in terms. Policy checks run on the brief and rendered copy. Layout, color, glyph, signature and disclosure checks stay active independently. These checks do not establish the truth of a claim.

## Print and proofs

The generator measures and embeds subsets of the repository's DM Sans and Noto Sans SC files. To change either, supply `--latin-font` or `--cjk-font`, or set `COVER_LATIN_FONT` or `COVER_CJK_FONT`. Flags take precedence. Use licensed variable TrueType faces spanning weights 400–700 with coverage for your copy. Review [the licenses](LICENSE.md) before replacing fonts or photos.

The PNG proof renderer supports the primitives in these six templates. Rendering in an editor with different font resolution may vary. PyMuPDF reopens each PDF, checks text and glyphs, verifies embedded fonts and vector counts, then compares the rasterized page to the independent PNG proof. Inspect the resulting `.proof.png` and JSON before printing. These are RGB proofs, with no press profile or bleed.

The three registered photo crops already live in the masters. The build verifies their hashes, dimensions and metadata. Keep the original masters intact and write revisions elsewhere.
