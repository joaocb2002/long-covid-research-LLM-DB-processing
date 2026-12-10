# Research page maintenance

The [research page](https://joaocb2002.github.io/long-covid-research-LLM-DB-processing/) connects the clinical question to corpus selection, case-informed symptom pairs, domain overlap and the contribution of replies. The primary download is the five-page [supplementary materials PDF](../docs/companion/Supplementary-Materials.pdf). The site also includes downloadable figures, illustrated anatomical context from the paper and an interactive symptom-pair comparison. When the supplement changes, replace the PDF, update its checksum and refresh its first-page preview in `website/images/supplement-cover.webp`. The two earlier manuscript URLs remain available for existing links.

## Local preview

From the repository root, use Python 3.10 or later. The build uses the standard library and runs offline.

```bash
python3 website/build.py
python3 -m http.server 8074 --bind 127.0.0.1 --directory work/pages
```

Open [the local research page](http://127.0.0.1:8074/long-covid-research-LLM-DB-processing/). It also works when opened directly from the generated index on disk. Tables, figures and downloads remain accessible with JavaScript disabled.

The builder verifies the [original output checksums](../results/SHA256SUMS) and [companion files](../docs/companion/SHA256SUMS). It packages only the named aggregates, report files and local assets. The pair explorer reads the account-history pair matrix. Swapping the two features retains the number of accounts reporting both features anywhere in the selected material and changes the denominator to the new anchor’s marginal. [Source guide and additional analyses](../docs/companion/README.md)

## Publication

GitHub Pages serves the root of `gh-pages` at the default project address. Edit the sources on `main`. To release a reviewed build, use a separate checkout of the publication branch. From the repository root, clone it once, then run the remaining commands for each release.

```bash
git clone --single-branch --branch gh-pages "$(git remote get-url origin)" work/pages-release
git -C work/pages-release pull --ff-only
python3 website/build.py
rsync -a --delete --exclude=/.git --exclude=/.nojekyll work/pages/long-covid-research-LLM-DB-processing/ work/pages-release/
touch work/pages-release/.nojekyll
git -C work/pages-release add -A
git -C work/pages-release diff --cached --stat
git -C work/pages-release commit -m "Update the research companion"
git -C work/pages-release push origin gh-pages
```

In the repository’s Pages settings, use **Deploy from a branch**, **gh-pages**, **/ (root)** and leave the custom domain blank. After deployment, open the public page and check the manuscript downloads.

The site serves DM Sans locally under its [font license](fonts/DMSans-OFL.txt).
