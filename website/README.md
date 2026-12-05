# Local research companion

The project page connects the clinical question to corpus selection, case-informed symptom pairs, domain overlap and the contribution of replies. It includes both manuscript PDFs, downloadable publication figures and an interactive comparison of feature pairs.

## Local preview

From the repository root, use Python 3.10 or later. The build uses the standard library and runs offline.

```bash
python3 website/build.py
python3 -m http.server 8074 --bind 127.0.0.1 --directory work/pages
```

Open [the local research page](http://127.0.0.1:8074/long-covid-research-LLM-DB-processing/). It also works when opened directly from the generated index on disk. Tables, figures and downloads remain accessible with JavaScript disabled.

The builder verifies the [original output checksums](../results/SHA256SUMS) and [companion files](../docs/companion/SHA256SUMS). It packages only the named aggregates, report files and local assets. The pair explorer reads the published co-reporting matrix. Swapping the two features retains the pair count and changes the denominator to the new anchor’s marginal. [Source guide and additional analyses](../docs/companion/README.md)

## Publication

The [GitHub Pages workflow](../.github/workflows/pages.yml) runs on manual dispatch. For an authorized release the repository must use GitHub Actions as its Pages source. The build job uses the publication inputs and uploads the generated project site. The deployment job publishes that artifact.

The site serves DM Sans locally under its [font license](fonts/DMSans-OFL.txt).
