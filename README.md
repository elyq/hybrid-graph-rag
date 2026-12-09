# Hybrid Graph RAG for robotic plan generation

Can retrieval-augmented generation help a language model write code for a
cognitive robotics framework? This repository holds the code, data and result
files of my bachelor thesis *Retrieval-Augmented Generation for Robotic Plan
Generation* (Universität Bielefeld, Technische Fakultät, AG Semantic Computing,
2026; examiners Prof. Dr. Philipp Cimiano and Jan-Philipp Töberg).

## The question

[PyCRAM](https://github.com/cram2/pycram) describes robot behaviour as
*ActionDesignators*: Python classes such as `PickUpAction` or `NavigateAction`
that tie a plan step to the framework's motion designators, resolvers and
process modules. Writing one takes deep knowledge of the framework, and LLMs
asked to write one produce plausible code that does not fit it.

The experiment hides one ActionDesignator at a time (13 actions in
`inputs/action_designators/`), gives the model a natural-language request
("Please pick up this object."), and compares the generated class with the
real one. The question is what context gets the model closest: more examples,
retrieved documentation, or a knowledge graph of the framework.

## The four pipelines

| Flag | Pipeline | Context the model gets |
|---|---|---|
| `os` | One-shot | one other ActionDesignator as an example (pairwise) |
| `ns` | N-shot | all 12 sibling ActionDesignators |
| `nv` | Naive RAG | the top-k chunks of PyCRAM's documentation, by embedding similarity |
| `hg` | Hybrid Graph RAG | nodes retrieved from a Neo4j knowledge graph of the framework (vector + fulltext search, graph expansion), under four exemplar strategies |

The four Hybrid Graph RAG strategies (thesis section 4, `-e` flag):
S1 one random sibling, S2 all siblings, S3 designator context (the
designator modules and what they reference) and S4 graph reasoning (the model
walks the graph through tool calls).

Generated code is scored against the ground truth with AST similarity,
character and line similarity, CodeBERT embedding similarity, concept F1 and a
framework score (does it use the PyCRAM base classes, resolvers and
conventions correctly); see `src/metrics/`.

## The knowledge graph

Built from the PyCRAM source snapshot and documentation in `data/`
(`src/pipelines/d_hybrid_graph_rag/`, steps preprocess → embed → ingest):

- **Code nodes** come from parsing the Python AST: modules, classes, methods,
  functions, linked by `DEFINES`, `INHERITS_FROM` and `IMPORTS` edges that mirror
  the real code structure.
- **Concept nodes** are extracted by an LLM from code and documentation and
  connect the two (`RELATES_TO`, `ILLUSTRATES`, `DEMONSTRATES`, `DOCUMENTS`).
- Code and descriptions are embedded (CodeBERT, sentence-transformers) and stored
  as vector indexes in Neo4j next to Lucene fulltext indexes.

The thesis graph has 1,743 nodes of eight types (632 methods, 333 concepts,
275 classes, ...) and 12,243 edges; it is in
`_output/hybrid_graph_rag/nodes_relations.json`.

## Setup

Python 3.11 or newer (the thesis runs used 3.11; the tests also pass on 3.13) and
[uv](https://docs.astral.sh/uv/):

```bash
uv sync                 # creates .venv from pyproject.toml / uv.lock
uv run pytest           # smoke tests; the Neo4j test is skipped without a server
```

On NixOS, `nix-shell` (see `shell.nix`) provides Python 3.11, CUDA and the native
libraries; run `uv sync` inside it. A GPU is optional (CodeBERT runs on CPU, slowly).

API keys go in a `.env` file in the project root (not tracked):

```dotenv
OPENAI_API_KEY=...      # GPT-4.1, GPT-4o
GROQ_API_KEY=...        # Llama-3.3-70B (the default model, -m l3)
```

### Neo4j (Hybrid Graph RAG only)

The other three pipelines do not need it. Install Neo4j 5.x (the Python driver
is pinned below 6), then either run your own server or use the project-local one:

```bash
bash runner_tools/neo4j/njsetup.sh      # writes .neo4j/conf, sets the initial password
NEO4J_HOME=.neo4j neo4j console         # or: python neo.py start
python neo.py stats                     # node and edge counts
python neo.py view                      # open the Neo4j Browser
```

The connection is read from `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` and
`NEO4J_DATABASE`. The defaults (`bolt://localhost:7687`, `neo4j` / `security`)
are a local-development convenience; set your own password for anything else.

## Reproducing the results

```bash
uv run python -m src.main -r os -M all          # one-shot, GPT-4.1 + GPT-4o + Llama-3.3
uv run python -m src.main -r ns -M all          # n-shot
uv run python -m src.main -r nv -M all -k 1 2 5 8 12 -src docs_only -qm t   # naive RAG
uv run python -m src.main -r hg -M all          # hybrid: preprocess, embed, ingest, retrieve, generate
```

`python -m src.main -h` lists every option (single steps with `-o`, one strategy
with `-e`, a quick test with `-lim`). Each run writes to
`_output/<pipeline>/run_<n>_.../`.

The hybrid pipeline's first steps regenerate the embedding store in
`_vectorstore/` (not committed, ~35 MB) and load the graph into Neo4j; the
other pipelines rebuild what they need on the fly. LLM outputs vary between
calls, so a rerun lands near, not exactly on, the numbers below.

### Included runs

`_output/` keeps the four runs the thesis reports, one per pipeline:

| Pipeline | Run | Main summary file |
|---|---|---|
| One-shot | `one_shot/run_0_20260205_113605` | `<model>/results/evaluation_summary.json` |
| N-shot | `n_shot/run_0_20260205_121405` | `<model>/results/evaluation_summary.json` |
| Naive RAG | `naive_rag/run_0_20260205_123628` | `<model>_k<k>_docs_only_text_only/results/evaluation_summary.json` |
| Hybrid Graph RAG | `hybrid_graph_rag/run_0_hybrid_graph_rag_125345` | `generation_experiments/<strategy>/strategy_summary.json` |

## Results

All numbers are GPT-4.1, averaged over the 13 actions, and match the included
run files. Three values in the first table come from the thesis alone; the run
files do not store them: the framework scores of one-shot and n-shot and the
concept F1 of Hybrid Graph RAG.

**Pipelines** (thesis Table 3, section 5.2). The Hybrid Graph RAG row is
strategy S3 and the naive RAG row is k = 5:

| Pipeline | AST | Char | Line | CodeBERT | Concept F1 | Framework |
|---|---|---|---|---|---|---|
| One-shot | 0.327 | 0.379 | 0.410 | 0.871 | 0.756 | 0.853 |
| N-shot (12) | **0.496** | **0.500** | **0.516** | **0.906** | **0.840** | **0.904** |
| Naive RAG | 0.187 | 0.384 | 0.338 | 0.816 | 0.764 | 0.858 |
| Hybrid Graph RAG | 0.469 | 0.433 | 0.496 | 0.903 | 0.783 | 0.870 |

**Hybrid Graph RAG strategies** (Table 4, section 5.3):

| Strategy | AST | Char | Method AST | Method Char | Framework | Nodes | Time (s) |
|---|---|---|---|---|---|---|---|
| S1 random sibling | 0.316 | 0.328 | 0.496 | 0.513 | 0.838 | 7.00 | 19.89 |
| S2 all siblings | **0.479** | **0.464** | **0.742** | **0.744** | **0.877** | 73.00 | 15.65 |
| S3 designator context | 0.469 | 0.433 | 0.676 | 0.681 | 0.870 | 223.08 | 26.36 |
| S4 graph reasoning | 0.311 | 0.360 | 0.497 | 0.550 | 0.808 | 15.69 | 93.84 |

**Naive RAG by k** (Table 6), AST: k=1 0.199, k=2 0.204, k=5 0.187, k=8 0.211,
k=12 0.199.

What this says:

- More examples help most: twelve siblings lift AST similarity from 0.33 to 0.50
  (+52 %).
- Retrieving documentation hurts: naive RAG falls to 0.19, below one-shot. The
  retrieved prose does not carry the code structure the model has to reproduce.
- The graph pipeline comes close to the best context (0.48 AST with S2) and gives
  the best result for 5 of the 13 actions, but no strategy wins everywhere.
- Models copy concrete code patterns rather than reasoning from descriptions, so
  structural templates matter more than documentation. The graph's advantage is
  that the context it assembles is explicit, which makes generation easier to
  inspect and to carry over to other frameworks.

## Layout

```
src/main.py                    entry point (python -m src.main)
src/pipelines/a_oneshot/ ...   one pipeline per folder: a_ one-shot, b_ n-shot,
src/pipelines/d_hybrid_graph_rag/   c_ naive RAG, d_ hybrid graph RAG
src/metrics/                   similarity, concept and framework scores
data/                          PyCRAM source + docs: the corpus (GPL-3.0, see data/NOTICE.md)
inputs/                        the ActionDesignators to regenerate (GPL-3.0)
_output/                       the four thesis runs
runner_tools/                  Neo4j helpers, metadata viewer, plotting
neo.py                         Neo4j start / stats / browser
tests/                         smoke tests
```

## Licence

The code in this repository is MIT (`LICENSE`). `data/` and `inputs/` are derived
from PyCRAM and remain under GPL-3.0; see `data/NOTICE.md`.
