# RegulonDB data in this folder

Some files in this folder contain or are derived from RegulonDB data. RegulonDB's data is licensed under Creative Commons Attribution-NonCommercial 4.0 (CC BY-NC 4.0), which requires credit and does not allow commercial use. These files are therefore not covered by this repository's CC0 dedication; they remain under CC BY-NC 4.0 and are credited to RegulonDB. The author's own code and results in this folder are released under CC0.

Files that contain or are derived from RegulonDB 14.5 data:

- `motifs/crp_site_lists.yaml`, `motifs/laci_site_lists.yaml`: binding sites with RegulonDB identifiers, coordinates and sequences.
- `motifs/crp_cap.meme`, `motifs/laci_lacO.meme`: weight matrices built from those sites.
- `motifs/crp_pwm_validation.yaml`, `motifs/laci_pwm_validation.yaml`, `motifs/laci_pwm_recon.yaml`, `motifs/custom_pwm_registry.yaml`: validation and registry records that cite RegulonDB sites.
- `scripts/regulondb_crossref_results.json` and `docs/crp_lac_ara_trp_regulondb_validation_report.md`: the August 20, 2026 check against RegulonDB.
- `paper-data/manifests/` and the headers of `paper-data/sequences/`: window coordinates, transcription starts and evidence labels taken from RegulonDB's PromoterSet. The window sequences themselves are E. coli K-12 and phage lambda reference sequence from NCBI.

Credit: RegulonDB (https://regulondb.ccg.unam.mx), data release 14.5. Cite: Salgado H, Gama-Castro S, Lara P, et al. RegulonDB v12.0: a comprehensive resource of transcriptional regulation in E. coli K-12. Nucleic Acids Research 52(D1):D255–D264 (2024). doi:10.1093/nar/gkad1072.
