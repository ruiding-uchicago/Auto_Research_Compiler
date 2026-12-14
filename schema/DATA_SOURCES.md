# Data sources

Every file in `schema/` is original work by the ARC authors. The directory holds the public view of frozen device schema v5.0.2 and the files compiled from it. It contains no third-party dataset, no publisher text and no figures.

| Path | Origin | Third-party content |
|---|---|---|
| `spec/global_build_spec_v5_0_2.public.json` | Authored by the ARC authors (frozen schema v5.0.2, public view) | None |
| `contract/*.json` | Compiled from the same schema by the ARC authors | Sample DOIs in `material_dictionary.json` and the mirrored section of the spec (bibliographic identifiers only) |
| `templates/all.json`, `templates/README.md` | Expanded from the schema's rule index and architecture constraints | None |
| `README.md`, `DATA_SOURCES.md`, `verify_counts.py`, `SHA256SUMS` | Written by the ARC authors | None |

The material dictionary cites sample papers by DOI so that a reader can look up the literature behind a material-to-role prior. A DOI is a bibliographic identifier. The `rationale`, `reason`, `override_conditions` and `sample_evidence` fields next to it are written by the authors and reproduce no text from the cited papers.

These files are distributed under the license in the `LICENSE` file at the repository root.
