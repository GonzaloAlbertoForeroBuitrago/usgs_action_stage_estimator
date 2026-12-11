# Limitations and appropriate next validation

**Current release is research-only.** Predictive stages should not be issued as official flood alerts, bankfull levels, or measured hydraulic thresholds. NOAA Action Stage and actual bankfull stage are different concepts.

1. V33 weights arose from retrospective analysis on the 3,717-station population; testing another split of the same repeatedly inspected population is not a fully independent validation.
2. The stage-feature interface assumes supplied V27 and V20 values were produced without NOAA. It checks a signed provenance declaration, but cannot independently establish the truth of that declaration, completeness of P00 series or datum compatibility.
3. A missing V27 yields no estimate; a missing V20 yields unmodified V27. Do not fill missing stages or move predictions just below known NOAA references.
4. NOAA Action Stage observations should be checked against exact USGS site ID, reference date, units, and compatible gage datum, with separate no-crossing and pending-datum groups.
5. Historical P00 event-peak reachability is not a confirmed census of all raw continuous hydrograph observations. No crossing is not proof that the NOAA threshold is wrong.
6. A hydrodynamic response proxy is not necessarily a physical bankfull stage; survey, rating-break or mapped connectivity can supply independent validation.
7. For future generalization, calculate **new** V27/V20 features from valid USGS observations and freeze predictions before viewing NOAA; require independently verified reference and report complete outcomes including abstentions. Do not reoptimize 75/25 using those references.
8. Versioned, measured upstream calculations and per-station event support must be retained to allow audit of sampled flood history.

The next engineering milestone is integration testing of the upstream V27/V20 feature generator as a unified NOAA-free API. This release does not claim that integration exists.
