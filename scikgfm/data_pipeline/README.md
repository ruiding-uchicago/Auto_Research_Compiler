# SciKGFM data pipeline

Download and build scripts for the 149 public graphs of the SciKGFM pretraining panel. Each script
fetches one upstream release and writes it in the unified triple schema below. No graph data ships
with the repository; sources and licenses are listed in [`../DATA_SOURCES.md`](../DATA_SOURCES.md).

## Running

Run from the module root (the directory that holds `data_pipeline/`). Outputs go to
`$SCIKGFM_DATA` (default `./data`).

```bash
export SCIKGFM_DATA=$PWD/data
export SCIKGFM_CONTACT_EMAIL=you@example.org   # optional; sent as the polite-pool contact to Crossref and similar APIs

python -m data_pipeline.run --list              # registry: layer, role, license
python -m data_pipeline.run zif_orr             # graphs with a parser in data_pipeline/parsers/
python -m data_pipeline.harvest_zeosyn          # graphs with a harvest_<kg>.py script
python -m data_pipeline.validate_kg zeosyn      # acceptance check of a built graph
```

Graphs with both a parser and a `harvest_<kg>.py` script (enanomapper, mc2d, mekg, mkg, mofkg,
nanomine, perovskite, thermoelectric) are built by the parser; the harvest script then adds the
optional per-edge `year` / `doi` columns. `harvest_provenance.py` adds those columns for the
electrocatalysis and device graphs (battery, co2rr, dash, matgo, mea, pem_electrolyzer,
pemfc_npmc, zif_orr). The `backfill_*.py` scripts fill entity types and names for chembl, mekg,
mofkg and pubchem after their first build. Each script's docstring gives its download command,
license notes and sampling rule. A few sources need a manual download step (registration-free),
which the docstring states.

Core requirements: `pandas`, `pyarrow`, `numpy`. Individual scripts also import `requests`,
`rdkit` (molecule canonicalization), `h5py` (HDF5 releases), `ijson` (streaming JSON), `lxml`,
`rdflib` (RDF releases), `lmdb` and `ase` (Open Catalyst releases), `datasets` and `huggingface_hub`
(Hugging Face releases), `ord_schema` (Open Reaction Database), `jarvis-tools`, `py7zr`,
`pycountry`, `scipy` and `pyyaml`; each script imports only what its source needs.

## Harvest conventions

Scripts and registry entries refer to these sections by number.

### 1. Output

For a graph `<kg>` (lowercase snake_case):

```
$SCIKGFM_DATA/processed/<kg>/triples.parquet   # the graph
$SCIKGFM_DATA/processed/<kg>/entities.tsv      # id, text, type (may be gzipped)
$SCIKGFM_DATA/processed/<kg>/relations.tsv     # relation_id, relation_text
$SCIKGFM_DATA/raw/<kg>/                         # upstream download
```
plus one entry in `registry.py`.

### 2. Triple schema

Ten required columns and two optional ones (`schema.py`):

| column | rule |
|---|---|
| `head_id`, `tail_id` | `typeprefix:normalized_text`, for example `mat:ba0.2la1.8cu1o4-y`, `elem:ba` |
| `relation_id` | snake_case verb phrase, for example `contains_element` |
| `head_text`, `relation_text`, `tail_text` | human-readable surface forms |
| `head_type`, `tail_type` | CamelCase class: `Material`, `Element`, `Class`, `Molecule`, `Device`, ... |
| `source_domain` | the graph id or a finer subdomain |
| `provenance` | per-row origin: record id or DOI |
| `year`, `doi` (optional) | publication or measurement year and DOI when the source provides them; never fabricated |

Ids are lowercase, whitespace-collapsed and free of tabs and newlines. Stable prefixes: `mat:`
material, `elem:` element, `mol:` molecule, `dev:` device, `proc:` process, `meas:` measurement
event, `class:` category, `bin:` binned value, `spec:` species, `samp:` sample. Shared prefixes such
as `elem:` and `mol:` bridge graphs.

### 3. Continuous values become bins

Raw floats are never tails. Values are binned into physically meaningful ranges or per-graph
quantiles (typically 4 to 10 bins), with ids `bin:<property>_<lo>_<hi>_<unit>` and type `Bin`.

### 4. Measurement events are reified

When a value depends on temperature, pressure, solvent, method or instrument, the measurement is a
node (`meas:`) with `measures_property`, `at_temperature_bin`, `has_value_bin`, `used_method`
edges, instead of condition-specific relation ids. Unconditional properties stay plain triples.

### 5. Relaxation datasets: final state only

Structure-relaxation datasets (OC20, OC22, ODAC23, OMat24 and similar) contribute the final or
relaxed state only, one value per (system, adsorbate, site).

### 6. What is not harvested

Pure time series; sources whose license forbids redistribution of derived data (non-commercial,
no-derivatives, no-redistribution, registration-walled bulk). ShareAlike sources are recorded with
`share_alike=True`. A `harvest_<kg>.py` graph is capped at about 2 million triples by
deterministic, seeded subsampling, stated in its script. The five largest panel graphs (pubchem,
primekg, mekg, matkg, hetionet) are built whole by their parsers.

### 7. Size

A graph of 20,000 to 500,000 triples with 5 to 50 relation types is typical; panel graphs span
1,794 to 10,360,892 triples.

### 8. Registry entry

`registry.py` records `layer` (near / bridge / far), `role`, `fmt`, `license`, `domains` and
`source`, plus optional lineage fields (`primary_doi`, `upstream_dataset_ids`,
`generation_process`, `extraction_pipeline`, `retrieved_at`).

### 9. Validation

`python -m data_pipeline.validate_kg <kg>` checks columns and dtypes, id format, entity and relation
tables, duplicates and the registry entry, and prints `PASS`.
