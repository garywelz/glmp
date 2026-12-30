---
title: GLMP - Genome Logic Modeling Project
emoji: 🧬
colorFrom: green
colorTo: blue
sdk: static
pinned: true
license: cc0-1.0
---

# 🧬 GLMP - Genome Logic Modeling Project

Decoding the logic of gene regulation. GLMP reads regulatory circuits as logic: flowcharts with explicit AND/OR/NOT gates and branch conditions, drafted with LLMs and then checked against observed molecular behavior. GLMP is a working engine of the CopernicusAI Knowledge Engine; it uses the shared Knowledge Base (corpus, embeddings, search) and contributes its decoded circuits back into it.

**Contact:** [gwelz@gc.cuny.edu](mailto:gwelz@gc.cuny.edu) (CUNY Graduate Center)

## Current method: layered hybridization

A literature-first flowchart makes a circuit's Boolean logic legible but tends to leave real biosynthesis steps implicit. A RegulonDB-style wiring diagram has complete regulatory entities but no explicit gate logic. GLMP's current methodological contribution is to keep both rather than choose between them. It is worked out in detail for the *E. coli* lac operon as a case study, with a recommended four-step workflow: regulatory backbone, interpretive overlay, parts audit, identifier layer.

## How this works, and what is still open

1. LLMs generate logic-gate flowcharts for regulatory circuits across organisms.
2. A qualified molecular biologist validates that the flowcharts accurately reflect observed molecular behavior. **This is the pivotal open step.** Neither PI is a molecular biologist, so this judgment has to come from outside the project.
3. Computational methods extract and verify the logic directly from DNA sequences, using motif scanning and a custom parser.
4. Validated results are written up and scaled to advanced methods, including Evo 2 and single-cell regulatory inference.
5. At scale, the theory is either confirmed or refined.

## 📄 The research arc

Theory, framework, empirical test, synthesis, methods (full-title HTML on Google Cloud Storage where linked):

- **Paper I:** [Primitive Relations, Computational Complexity, and a Conjecture on the Genomic Computational Class](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/mathematics-processes-database/GLMP_Foundational_Typology.html) (foundational typology; the five-class complexity ladder)
- **Paper II:** [The Genome as Computer: Logical Primitives, Runtime States, and the Computational Limits of Biological Prediction](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/mathematics-processes-database/genome_as_computer_v2.html) (a 22-primitive logical vocabulary; nine falsifiable predictions)
- **Paper III:** [Circuit Class Predicts Virtual Cell Model Accuracy: An Empirical Test of the Genomic Computational Complexity Hypothesis](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/mathematics-processes-database/empirical_sequel_draft.html) (780 genes in K562 Perturb-seq, where Class III genes are systematically harder to predict, t = −3.55, p = 0.0015)
- **Synthesis:** *Genomic Regulatory Complexity and the Limits of Perturbation Prediction* (bioRxiv draft)
- **Methods:** *Mermaid flowcharts for perturbation design: diagrams-as-code, curated databases, and the* E. coli *lac operon as a worked example* (preprint, version 1.6, June 2026; not peer reviewed). The working draft is under active revision. Zenodo, [doi.org/10.5281/zenodo.20831780](https://doi.org/10.5281/zenodo.20831780)
- **Decoder:** *Toward a Decoder for DNA Regulatory Logic: First Results and Limitations* (provisional preprint, version 2, December 2026; not peer reviewed): what the sequence decoder reads from *E. coli* promoter DNA today, a pre-registered test of AND, and what it cannot yet see. Zenodo, [doi.org/10.5281/zenodo.25505848](https://doi.org/10.5281/zenodo.25505848)

**Teaching (April 2026):** [Flowcharts, Mermaid & smarter perturbation design](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/glmp-v2/slides/GLMP_Krampis_Combined_April_2026.html) — guest seminar slide deck (Prof. Konstantinos Krampis, CUNY BIO 37105 / 77105).

**Companion article (HTML):** [*Mermaid Flowcharts and Smarter Perturbation Design*](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/glmp-v2/slides/Mermaid_Flowcharts_and_Perturbation_Design.html) — expanded notes, hands-on preface, and references aligned with the deck.

## 🗄️ The catalog

The full catalog of regulatory-process flowcharts is in the [GLMP database table](https://storage.googleapis.com/regal-scholar-453620-r7-podcast-storage/glmp-database-table.html), with interactive viewers on the Space page. The Space page shows the current number of processes, read live from the suite's status file. Each flowchart is stored as JSON in Google Cloud Storage (`glmp-v2/`) with its Mermaid syntax, metadata and source-paper links.

**Known limit:** the Circuit Class (I–V) labels in the catalog are a first-pass stratification, and parts of it are already known to be wrong. Ongoing expert review is finding these errors case by case; once that review is complete, the classification will be rebuilt from what it teaches, not patched piecemeal.

## 🔗 Related Projects

- [Programming Framework](https://huggingface.co/spaces/garywelz/programming_framework) - The flowchart method GLMP builds on
- [CopernicusAI](https://huggingface.co/spaces/garywelz/copernicusai) - The knowledge engine GLMP is part of
- [Research Paper Metadata Database](https://huggingface.co/spaces/garywelz/metadata_database) - Source papers for the flowcharts

### How to Cite This Work

Welz, G. (2024–2026). *Genome Logic Modeling Project (GLMP)*.
Hugging Face Spaces. https://huggingface.co/spaces/garywelz/glmp

## 💻 Technology Stack

- **Flowchart drafting:** LLMs
- **Visualization:** Mermaid.js
- **Storage:** JSON in Google Cloud Storage
- **Frontend:** Static HTML + Tailwind CSS

---

**Part of the CopernicusAI Knowledge Engine**

Gary Welz, 2024–2026. Contents dedicated to the public domain under CC0 1.0.
