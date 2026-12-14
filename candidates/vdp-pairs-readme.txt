vdp-pairs-evidence.csv
======================
9 common proper motion pairs from Gaia DR4, found 14 December 2026.
One row per pair. The 3 pairs shown in the mail come first.

Source data
  Gaia DR4 gaia_source, bulk files GaiaSource_0010, 0011, 0012 and 0013 (region in Taurus).
  Sample: parallax > 2 mas, parallax_over_error > 10, G < 15.

Selection of a pair (after El-Badry, Rix & Heintz 2021, MNRAS 506, 2269)
  separation >= 1 arcsec and projected separation <= 20,000 au
  parallax difference <= 3 sigma
  proper motion difference <= 0.21095 * plx^1.5 / sqrt(sep) + 2 sigma   [mas/yr, mas, arcsec]
  The constant 0.21095 is stricter than the 0.44 of that paper.
  The list here keeps pairs with separation >= 2 arcsec, a radial velocity difference
  below 2.5 sigma where Gaia has both, and two separate sources in 2MASS.
  Two pairs that 2MASS does not resolve are in vdp-pairs-followup.csv, same columns, no number.

Not found in (checked 14 December 2026)
  WDS summary file (match radius 10 arcsec), WDSS summary file (3 arcsec),
  El-Badry et al. 2021 catalogue (3 arcsec, both components), SIMBAD (3 arcsec),
  VizieR catalogues tagged Multiple_Stars or Proper_Motions (3 arcsec).

Columns
  no                         running number, ordered by right ascension
  shown_in_mail              yes for the 3 pairs listed in the mail
  wds_style_designation      hhmmm+ddmm from the primary's position
  ra_primary_deg, dec_primary_deg, epoch   Gaia DR4 position of the primary, ICRS, epoch 2017.5
  pa_deg, sep_arcsec         position angle and separation of the secondary, Gaia DR4, epoch 2017.5
  projected_sep_au           sep_arcsec * 1000 / mean parallax
  g_primary, g_secondary     Gaia G magnitudes
  plx_*_mas, plx_*_err       Gaia DR4 parallax and standard error
  plx_diff_sigma             |plx1 - plx2| / sqrt(err1^2 + err2^2)
  pmra_*, pmdec_*            Gaia DR4 proper motions, mas/yr
  pm_diff_masyr              length of the proper motion difference vector
  pm_diff_limit_bound_orbit_masyr   the limit from the selection above, including the 2 sigma term
  rv_*_kms, rv_*_err         Gaia DR4 radial velocity and error. Empty when Gaia has none
  rv_diff_sigma              |rv1 - rv2| / sqrt(err1^2 + err2^2)
  astrometry_origin_*        Gaia DR4 flag for the module that provided the astrometry
  dr3_plx_*_mas, dr3_ruwe_*  Gaia DR3 parallax and RUWE of the same star, for comparison
  twomass_epoch              mean date of the 2MASS observation of the two stars
  twomass_sep_arcsec, twomass_pa_deg   separation and position angle from the 2MASS positions
  twomass_rel_shift_arcsec   change of the relative position between 2MASS and Gaia DR4
  twomass_shift_expected_if_optical_arcsec   primary's proper motion * years between the epochs
  twomass_result             consistent_with_cpm: shift below half the expected optical shift and below
                             3 sigma (1 sigma = 0.11 arcsec for a relative position). not_significant: expected shift below 3 sigma.
                             unresolved: 2MASS has one source for the pair
  gaia_dr4_primary, gaia_dr4_secondary   Gaia DR4 source_id of each star

Contact: Vincent van der Plas
