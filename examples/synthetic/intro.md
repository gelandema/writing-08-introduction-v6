# Introduction and Related Work

> **SYNTHETIC EXAMPLE.** Every citation, method, and result below is invented and is included only to demonstrate the post-write audit interface.

## Research background

Confidence calibration becomes especially difficult when supervision and retrieval evidence are both imperfect. The practical problem considered here is not calibration in an unrestricted setting, but calibration with five labels per class and a retrieval pool containing label noise. These constraints change the meaning of a confidence estimate: a model must use scarce annotations without treating every retrieved item as equally reliable. The supplied synthetic manuscript therefore treats label budget, retrieval noise, and evaluation language as separate conditions rather than assuming that gains in one condition transfer to another.

Existing studies establish parts of this problem. AlphaCal reports improved calibration on English benchmarks with 100 labels per class and clean reference data, but it does not evaluate five-label supervision or noisy retrieval [@alpha2021]. BetaRetrieve instead studies five-label supervision with clean retrieval on English datasets, leaving noisy pools and cross-lingual transfer untested [@beta2022]. More recently, GammaNoise examines noisy retrieval with 100 labels per class on English datasets; it does not evaluate five-label supervision or cross-lingual transfer, and it does not report inference cost [@gamma2024]. Together, these results motivate a joint examination of limited supervision and retrieval noise without implying that the supplied library exhausts the wider field.

## Related work

### Calibration under supervision and retrieval constraints

The three supplied works are compared by their label budget, retrieval condition, and evaluation language rather than treated as a chronological list. AlphaCal and GammaNoise both use 100 labels per class, whereas BetaRetrieve uses five; thus only BetaRetrieve supplies evidence for the few-label component of the target setting [@alpha2021; @beta2022; @gamma2024]. This difference prevents a direct conclusion that a method validated at the larger label budget will retain its behavior when annotations become scarce.

Retrieval condition separates the studies in a complementary way. AlphaCal and BetaRetrieve use clean reference or retrieval data, while GammaNoise explicitly studies noisy retrieval [@alpha2021; @beta2022; @gamma2024]. The recent work therefore extends the retrieval condition, but its 100-label setting does not establish the joint five-label and noisy-retrieval regime. Conversely, BetaRetrieve supplies few-label evidence only for clean retrieval. This common-dimension comparison identifies a missing combination without claiming that any individual method is universally inferior.

Evaluation scope and efficiency provide two further distinctions. All three supplied studies evaluate on English datasets, and neither AlphaCal nor BetaRetrieve reports cross-lingual transfer [@alpha2021; @beta2022; @gamma2024]. GammaNoise likewise leaves cross-lingual transfer untested and does not report inference cost [@gamma2024]. The supplied abstracts do not establish a broader cross-lingual or efficiency comparison for the earlier methods, so this introduction does not infer one from missing metadata.

## Research gap

Across the supplied studies, no cited evaluation combines five-label supervision with noisy retrieval: AlphaCal and GammaNoise use 100 labels, BetaRetrieve assumes clean retrieval, and GammaNoise's noise evaluation retains the larger label budget [@alpha2021; @beta2022; @gamma2024]. This is a bounded gap in the supplied evidence, not a claim that no other published work exists.

A second gap concerns evaluation language: all three cited studies report English-only evaluation and do not test cross-lingual transfer [@alpha2021; @beta2022; @gamma2024]. The target manuscript's six-language-pair evaluation addresses this specific limitation, while its six-language scope remains a boundary rather than evidence of universal multilinguality.

Finally, GammaNoise leaves inference cost unreported despite introducing noise-oriented retrieval [@gamma2024]. The absence of a reported cost in the supplied abstract does not prove that the method is costly; it only makes a direct efficiency comparison unavailable. The present manuscript consequently reports its own storage and latency measurements without assigning an unmeasured cost to prior work.

## Contributions

We introduce CrossNoise, a calibration method that combines language-agnostic representation alignment with noise-weighted retrieval for five-label supervision and noisy retrieval, as instantiated in the pipeline in Figure 1.

We evaluate CrossNoise on six language pairs under a common five-label split and thirty percent synthetic retrieval noise, reporting mean expected calibration error of 0.121 compared with 0.184 for the strongest synthetic baseline in Table 1.

We characterize efficiency on one synthetic hardware configuration, reporting forty percent less retrieval storage and two milliseconds of additional latency per example in Table 2; these measurements are not extrapolated to other hardware or unrestricted retrieval pools.
