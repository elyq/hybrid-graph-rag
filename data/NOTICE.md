# Third-party material: PyCRAM

The files under `data/` and `inputs/` are derived from
[PyCRAM](https://github.com/cram2/pycram) (Copyright the PyCRAM authors,
Institute for Artificial Intelligence, University of Bremen), which is licensed
under the GNU General Public License v3.0. The full licence text is in
`data/LICENSE` and `inputs/LICENSE`. These two directories are distributed under
GPL-3.0; the rest of this repository is MIT (see the top-level `LICENSE`).

They are a text corpus and ground truth for the experiments, not a runtime
dependency: nothing in `src/` imports them.

- `data/src/`: a snapshot of PyCRAM's `src/pycram` package. It matches no single
  upstream commit; most files match upstream between
  `3ab5672b877b0db1f0535b4af4cb84028b4544e3` (2023-09-28) and
  `ae09d0364ac1d9ea3abda5f1985056701172a8ca` (2023-12-19).
  Modified relative to upstream: `bullet_world.py`, `designator.py`,
  `designators/action_designator.py`, `enums.py`, `helper.py`,
  `local_transformer.py`, `orm/action_designator.py`, `pose.py`,
  `process_module.py`, `task.py`. Added: `resolver/action/cutting.py`.
- `data/concepts/`, `data/examples/`: PyCRAM documentation and example notebooks,
  converted to Markdown/reStructuredText.
- `inputs/action_designators/`: individual ActionDesignator classes taken from or
  modelled on the snapshot above (cutting and mixing build on the locally added
  cutting resolver), used as the generation targets.
