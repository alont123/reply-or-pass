# Reply or Pass? · Manuscript

[Read the draft](reply-or-pass.pdf) · [Chinese report](../docs/report.md) · [Analysis](../docs/reproduce.md) · [Main TeX](main.tex) · [References](references.bib)

This is a working paper prepared for feedback. It has not been submitted or peer reviewed. No authorship, affiliation or endorsement is asserted. The public reading copy uses the ACL preprint option. The review entry point creates an anonymous, line-numbered copy for internal checks. Its automatic template label does not indicate an actual conference submission. Any future submission requires human authors to verify and take responsibility for the work, check the applicable venue rules and prepare anonymized materials separately.

The revision distinguishes aggregate effects from the recurrence of differences on individual questions. Two sessions of one Codex model rated an initial 32+32 pilot. DeepSeek V4 Pro and MiniMax M4 then graded an enriched set of 64 replies in separate, two-stage requests. They agreed on 30/40 evidence judgments and 32/64 three-way grades. This selected set has no human reference and cannot estimate ordinary grader reliability. The original study outputs and labels remain unchanged.

## Recompute the evidence

Run `python3 -B src/verify.py` at repository root with Python 3.10 or later. This uses the standard library offline. It verifies archived file hashes, the study, repeat and follow-up plans, the responses, derived tables and summary SVG. Tests compare the manuscript tables with the data. A [second implementation](../tests/test_intervals.py) recomputes 41 estimates and their interval endpoints directly from the response files. No model requests are made.

| Item | Underlying data |
|---|---|
| Figure 1 and Table 1 | [Main paired changes](../results/paired.csv) and [counts](../results/conditions.csv) |
| Table 2 | [Repeated subset](../results/repeat.csv) and [item-level changes](../results/stability.csv) |
| Exploratory analyses | [Addressee pairs](../results/recipient_pairs.csv), [alternate acceptance rule](../results/readout.csv), [contrasts](../results/contrasts.csv) and [recipient check](../results/sensitivity.csv) |
| Appendix A | [Matched transitions](../results/review/transitions.csv), [recipient gaps](../results/review/addressee_gap.csv) and [stratified contrasts](../results/review/contrasts_by_subset.csv) |
| Appendix B | [Same-model pilot](../results/review/pilot.json), [strict count sensitivity](../results/review/strict_checks.csv) and [reminder checks](../results/review/evidence_checks.csv) |
| Appendix C | [Masked follow-up](../audit/README.md), [paired labels](../results/review/ratings.csv), [agreement matrices](../results/review/agreement.json) and [item-level readings](../results/review/reader.md) |
| Appendix D | [Study rates](../results/conditions.csv) and [model contrasts](../results/contrasts.csv) |
| Model-assisted assessments | [Audit](../results/audit.json) and [rubric](../docs/grading.md) |

## Build the paper

Use a copy of this directory. The supplied figure is already vector PDF. Download the unmodified [ACL style files](https://github.com/acl-org/acl-style-files/tree/d5adc823ff0f80f98c80405ca0ab66c68e684409) at the pinned revision. Put [acl.sty](https://raw.githubusercontent.com/acl-org/acl-style-files/d5adc823ff0f80f98c80405ca0ab66c68e684409/acl.sty) and [acl_natbib.bst](https://raw.githubusercontent.com/acl-org/acl-style-files/d5adc823ff0f80f98c80405ca0ab66c68e684409/acl_natbib.bst) next to the TeX sources. The files are available from the ACL project. Their SHA-256 digests are below.

```text
19dfeddc2c0e448f3926a0bef048a9db3f3611b46265b760caabd7ada4f361de  acl.sty
6fbb306202290f4b68e74ac1460a8b27398500cb6dfeb4492e74c457eae7cd1e  acl_natbib.bst
```

We used Tectonic 0.17.0 (XeTeX and BibTeX), TeX Gyre Termes and Noto Serif CJK SC. A fresh TeX installation may need to download packages. With the bundle cached, add `-C` to Tectonic for an offline build.

```sh
export SOURCE_DATE_EPOCH=1798286400
tectonic --untrusted main.tex
tectonic --untrusted review.tex
```

The reading copy is `main.pdf`, distributed as `reply-or-pass.pdf`. The line-numbered copy is `review.pdf`. Both builds have four pages of main text and seven pages in total. Font versions and PDF metadata may affect file hashes on other machines. Use the [ACL formatting guidance](https://acl-org.github.io/ACLPUB/formatting.html) and the [ARR call](https://aclrollingreview.org/cfp) when considering a submission.

To rebuild only Figure 1 from the root of an analysis copy, run the command below with ReportLab 4.4.10 and Liberation Sans Regular and Bold installed. Substitute the correct font paths. This step reads the paired CSV and rewrites the PDF figure, so run the archive integrity check first. The standalone renderer ignores the TeX build timestamp and uses ReportLab’s fixed timestamp for the figure. This keeps the figure digest stable whether the shell exports SOURCE_DATE_EPOCH or not.

```sh
python3 -B paper/plot.py /path/to/LiberationSans-Regular.ttf /path/to/LiberationSans-Bold.ttf
```
