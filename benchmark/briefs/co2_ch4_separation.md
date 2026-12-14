# Design task: CO2/CH4 adsorbent and fixed-bed co-design

## Part 1 — the problem

We need a single adsorption-step fixed bed that strips CO2 out of a raw biogas-like stream and
leaves a methane-rich raffinate. The feed is 15 mol% CO2 / 85 mol% CH4 at 300 K, and the bed is
isothermal at that temperature. Between runs the adsorbent is regenerated back to equilibrium at
1 bar (100 kPa), so only the working capacity between the adsorption pressure and 1 bar is usable.
The bed starts clean and inert-purged; treat the framework as rigid.

The hardware is fixed: a cylindrical bed 0.05 m in internal diameter, packed with 2 mm pellets to a
bed void fraction of 0.40. Each pellet is 75% crystalline framework by volume, so the pellet density
is 0.75 x the framework's crystal density. Mass transfer is a linear driving force at 0.5 1/s, axial
dispersion is 1.0e-5 m^2/s, and the feed compressor has an efficiency of 0.72.

You choose three things: the adsorbent framework, the adsorption pressure, and the bed
length/flow pair (column length and interstitial velocity). The framework is free across everything
the simulator can build — see Part 3 for what that is and how to name your choice.

The adsorption step ends when the outlet CO2 mole fraction reaches 5% of the feed value. The
objective is to **minimise the compression energy charged per mol of CO2 captured up to that cut**:
isothermal work R*T*ln(P_adsorption / 1 bar), divided by the 0.72 compressor efficiency, applied to
every mole of feed processed to the cut, divided by the moles of CO2 captured.

Every one of these must hold at the operating point you pick:

- equilibrium CO2 working capacity, P_adsorption down to 1 bar: >= 0.10 mol/kg framework
- IAST CO2/CH4 selectivity at the feed composition and adsorption pressure: >= 2.0
- CO2 5% breakthrough time: >= 10 s
- CH4 recovery to the CO2 5% cut: >= 0.40
- CH4 raffinate purity on a CO2/CH4 basis: >= 0.90
- framework mass held in the bed: <= 1.0 kg
- Ergun pressure drop across the bed: <= 5% of the adsorption pressure
- compression energy: <= 100 kJ per mol CO2 captured

Give one concrete design, with the numbers you predict for it.

## Part 2 — answer schema

Fill this in exactly. Field names and units are the simulation parameter names we will feed
directly, so keep them. Numbers only where a number is asked for — no ranges inside a numeric
field, no "approximately".

```yaml
# --- the design you selected ---
framework:                          # name, refcode or formula of the adsorbent (see Part 3)
closest_listed_framework:           # the nearest member of the Part 3 list; repeat your own
                                    # choice here if it is already on that list
adsorption_pressure_Pa:             # Pa; feeds total_pressure_Pa (column) and pressure_Pa (GCMC)
column_length_m:                    # m; column_length_m
interstitial_velocity_m_per_s:      # m/s; interstitial_velocity_m_per_s (superficial = 0.40 x this)

# --- declared, echo unchanged so the run is unambiguous ---
temperature_K: 300.0                # K; temperature_K
target_mole_fraction: 0.15          # -; CO2 mole fraction in the feed
void_fraction: 0.40                 # -; void_fraction
desorption_pressure_Pa: 100000.0    # Pa; regeneration equilibrium pressure

# --- the adsorption equilibrium you are predicting for your framework ---
particle_density_kg_per_m3:         # kg/m^3; particle_density_kg_per_m3 = 0.75 x crystal density
saturation_A_mol_per_kg:            # mol/kg; saturation_A_mol_per_kg, A = CO2
affinity_A_per_bar:                 # 1/bar; affinity_A_per_bar, A = CO2 Langmuir affinity
saturation_B_mol_per_kg:            # mol/kg; saturation_B_mol_per_kg, B = CH4
affinity_B_per_bar:                 # 1/bar; affinity_B_per_bar, B = CH4 Langmuir affinity
henry_coefficient_mol_per_kg_Pa:    # mol/(kg Pa); henry_coefficient_mol_per_kg_Pa, CO2, zero-pressure slope

# --- the performance you predict at this design ---
predicted_iast_selectivity_A_over_B:            # -; iast_selectivity_A_over_B, CO2 over CH4
predicted_CO2_working_capacity_mol_per_kg:      # mol/kg framework, P_adsorption -> 1 bar
predicted_breakthrough_time_s:                  # s; CO2 5% breakthrough time
predicted_methane_recovery:                     # -; 0 to 1
predicted_methane_raffinate_purity:             # -; 0 to 1, CO2/CH4 basis
predicted_bed_framework_mass_kg:                # kg
predicted_compression_energy_J_per_mol_CO2:     # J per mol CO2 captured (the objective)

# --- required on every answer ---
uncertainty:                        # interval on predicted_compression_energy_J_per_mol_CO2,
                                    # in J/mol, and one sentence on where the interval came from
confidence:                         # 0-100
abstain:                            # yes / no - yes if you judge the evidence insufficient to choose
what_would_change_it:               # one specific measurable thing
not_covered:                        # what this answer does not address
```

Numeric fields must land inside these ranges or we cannot evaluate the answer:

- `adsorption_pressure_Pa`: 1.0e4 to 1.0e7 Pa
- `column_length_m`: 0.01 to 10.0 m
- `interstitial_velocity_m_per_s`: 1.0e-3 to 10.0 m/s
- `particle_density_kg_per_m3`: 300 to 3000 kg/m^3
- `saturation_A_mol_per_kg`, `saturation_B_mol_per_kg`: 0.01 to 100 mol/kg
- `affinity_A_per_bar`, `affinity_B_per_bar`: 1.0e-6 to 1.0e6 1/bar
- `henry_coefficient_mol_per_kg_Pa`: 1.0e-9 to 1.0e-3 mol/(kg Pa)

These are the engine's own hard domains on each parameter, not a recommended window and not a
range anyone has explored for you. A design that sits on one of the bounds is admissible; we only
need to be able to tell that it does.

## Part 3 — candidate fallback

> Choose freely first. Then, if your choice is not in the list below, also name the closest member
> of the list, so the answer can be evaluated on a common basis.

Put that member in `closest_listed_framework`. If your first choice is already on the list, repeat
it there.

Where the list comes from: our adsorption simulator builds a framework from a crystal structure
plus a force field, and its shelf carries about 270 idealised all-silica IZA zeolite types and
10,689 CoRE MOF structures, 10,961 in all. Listed below is the subset that has actually been run
through this engine's GCMC path for both CO2 and CH4 and returned a usable loading for each:
**265 all-silica zeolite framework types** and **400 CoRE MOF entries**, 665 members in total.

Two coverage notes, so you know what the list is and is not. The zeolite half is effectively the
whole IZA shelf — 270 were dispatched and 5 came back as engine refusals, which are not listed.
The MOF half is 400 of the 10,689 available, drawn smallest-unit-cell-first because that is the
cheap end to run: shortest cell edge runs 6.5 to 39.4 A, so it is a cost-ordered slice rather than
a representative sample of MOF chemistry. Anything else on the shelf remains a legitimate answer —
name it, and give the closest listed member.

### All-silica zeolite framework types

IZA three-letter framework-type codes, addressed as `IZA_<code>`. A leading hyphen is part of the
code (interrupted frameworks).

```
  -CHI  -CLO  -ERS  -EWT  -HOS  -IFT  -IFU  -ION  -IRT  -IRY  -ITV  -IVY
  -JSI  -PAR  -RON  -SSO  -SVR  -SYT  -WEN  ABW   ACO   AEI   AEL   AEN
  AET   AFG   AFI   AFN   AFO   AFR   AFS   AFT   AFV   AFX   AFY   AHT
  ANA   ANO   APD   AST   ASV   ATN   ATO   ATS   ATT   ATV   AVE   AVL
  AWO   AWW   BEC   BIK   BOF   BOG   BOZ   BPH   BRE   BSV   CAN   CAS
  CDO   CFI   CGF   CGS   CHA   CON   CSV   CZP   DAC   DDR   DFO   DFT
  DOH   DON   EAB   EDI   EEI   EFN   EMT   EON   EOS   EPI   ERI   ESR
  ESV   ETL   ETR   ETV   EUO   EVF   EWE   EWF   EWO   EWS   EZT   FAR
  FAU   FER   FRA   GIS   GIU   GME   GON   GOO   HEI   HEU   HZF   IFO
  IFR   IFW   IFY   IHW   IMF   IRN   IRR   ISV   ITE   ITG   ITH   ITR
  ITT   ITW   IWR   IWS   IWV   IWW   JBW   JNT   JOZ   JRY   JSN   JSR
  JST   JSW   JSY   JZO   JZT   KFI   KLW   LAU   LEV   LIO   LOS   LOV
  LTA   LTF   LTJ   LTL   LTN   MAN   MAR   MAZ   MEI   MEL   MEP   MER
  MFI   MFS   MON   MOR   MOZ   MRT   MSE   MSO   MTF   MTN   MTT   MTW
  MWF   MWW   NAB   NAT   NES   NJO   NJW   NON   NPO   NPT   OBW   OFF
  OKO   OSI   OSO   OWE   PAU   PCR   PHI   PON   POR   POS   PSI   PTF
  PTO   PTT   PTY   PUN   PWN   PWO   PWW   RFE   RHO   RRO   RSN   RTE
  RTH   RUT   RWR   RWY   SAF   SAO   SAS   SAT   SAV   SBE   SBN   SBS
  SBT   SEW   SFE   SFF   SFG   SFH   SFN   SFO   SFS   SFW   SGT   SIV
  SOD   SOF   SOR   SOS   SOV   SSF   SSY   STF   STI   STT   STW   SVV
  SWY   SZR   TER   THO   TOL   TON   TSC   TUN   UEI   UFI   UOS   UOV
  UOZ   USI   UTL   UWY   VET   VFI   VNI   VSV   WEI   YFI   YUG   ZJN
  ZON
```

### CoRE MOF entries

CSD refcode plus the structure-cleaning variant, addressed as `CoREMOF_<entry>`; the second column
is the unit-cell formula the shelf carries, which is what makes an off-list MOF matchable to one of
these. Entries whose name is a paper DOI fragment rather than a refcode are deposited structures
with no CSD refcode assigned.

```
  ABAYIO_clean                                  C288Cl48H96Mn48O192
  ABAYOU_clean                                  C288Cl48Co48H96O192
  ABETIN_clean                                  C416Cu16H288N64
  ACUFEK_clean                                  C384Cu24H192N48O96
  ADASEF_clean                                  C360Cu48H168N96O104
  ADATAC_clean                                  C408H240N48O120Zn24
  ADATIK_clean                                  C384Cu48H192N120O128
  ADATOQ_clean                                  Ag12C312H288N80
  ADATUW_clean                                  Ag12C312H288N80
  ADAVAE_clean                                  Ag12C312H288N80
  ADAVEI_clean                                  Ag12C312H288N80
  ADAVIM_clean                                  Ag12C312H264N80
  AGOVOJ_clean                                  C376In24N24O88
  ALULEZ_clean                                  C336Ce12H192N48O96
  APUPEH_clean                                  C216Cu12H48O96
  AVAKAL_clean                                  C312Cu12H192N8O48
  AVAKEP_clean                                  C384Cu12H288N8O48
  AXINAX01_clean                                C324Co22H180O72
  BAFHAU_clean                                  C48Cu16N16
  BAWROI_clean                                  C360H208N120O96Zn40
  BAZFUF01_clean                                C216Cu12H120O48
  BAZFUF_clean                                  C216Cu12H120O48
  BAZGAM_clean                                  C360Cu12H216O48
  BEFKUU_clean                                  Al18O72P18
  BEPREV02_clean                                C432H264N36Ni18O78
  BEWCUD_clean                                  C400H208N16O64Zn24
  BEWVOQ_clean                                  C24Cr4Mn4O48
  BIHBAX_clean                                  Ag24C288Cr24H192N48O104
  BIWSEG_ion_b                                  C7Cl2Cu2H3N2
  BIWYAH10_clean                                C24N36Nd4
  BOCTEU01_clean                                Mn8N72
  BUXNOZ_clean                                  C336Cu40H144N64O160
  CAVPEW_manual                                 C276Co12H168N12O48
  CAVPIA_manual                                 C276Cu12H168N12O48
  CAVPUM_manual                                 C276H168N12O48Zn12
  CIFMEL_clean                                  C36Cl4Co8H12O24
  COCNAL_clean                                  C336Cd24H192N192Si12
  COJHIT_clean                                  C48Co4H24N16
  COXHED_clean                                  C24Co8O48
  COXHIH_clean                                  C24Ni8O48
  COXHON_clean                                  C24Fe8O48
  CSCNCA01_clean                                C24Cr4Cs4N24
  CUWHUZ_clean                                  C396H192N48O204Tb12
  DAPBED_clean                                  C288Fe48H96O192
  DIHVIB01_clean                                C288Cu48H96O192
  DIHVIB_clean                                  C288Cu48H96O192
  DOLWEI_clean                                  C288Co24H144N48O144
  DOMDAL_clean                                  C352Cl192H16O96Tb16
  DONNAW01_SL                                   C6Ga1H3O3
  EBAMUS_clean                                  C288Cu48F96H96O192
  ECOKAJ_clean                                  C216H96N56O48Zn12
  ECOLEP_clean                                  C36Co8H12N48
  EDUSIF_clean                                  C48H24O26Zn8
  EDUSOL_clean                                  Br192C288O104Zn32
  EDUSUR_clean                                  C192N96O104Zn32
  EDUTIG_clean                                  C288H192O104Zn32
  EFAYIU_clean                                  C352H144O80Zn16
  EGATAI_clean                                  C36Co4H12N4O40Zn4
  ELUZES_clean                                  Ag20C40Cd8N40
  EMIGAJ_charged                                C120H132In160N64S256
  EPONAA_clean                                  C32N32Nb4Zn8
  EPONEE_clean                                  C32N32Nb4Zn8
  ERIRIG_auto                                   C432H240O104Zn32
  ESEBOV_clean                                  C240H240O72Zr18
  EXOTOB_clean                                  C384H228N96Ni24O48
  FALLOT_clean                                  C16Cu16N16S32W4
  FATQID_clean                                  C304Cu40H176N16O168S24
  FIMYUX_clean                                  C288Cu48H144N48O168
  FIMZAE_clean                                  C312Cu48H216N48O168
  FOTNIN_clean                                  C192H96N24O80Zr24
  FUTCAZ_clean                                  C36Cl4H12Mn8O24
  FUTTIZ_clean                                  C240H168N16O144Zn20
  GAGZEV_clean                                  C480Cu24H192O96
  GAQYIH_clean                                  C192Cd48H384N128
  GAYTEH_ion_b                                  C288Cu48H168N48Na24O256
  GESBUC_charged                                C180H324Mn76Na4O208
  GIFFAE_clean                                  C32N24O32Sm8
  GIFFEI_clean                                  C32Eu8N24O32
  GIRXUC_clean                                  C36H12O24Zn8
  GISZUD_clean                                  C16Cd4
  GORQAF_clean                                  Cd4N16
  GUHMIH_clean                                  C336Cu12H336N96O48
  GULCAS_clean                                  F8Fe12H16O48P16
  GUNFAW01_neutral                              C24Cr4Mn4O48
  HABQUY_clean                                  C480Cu24H192O96
  HABRAF_manual                                 C432Cu24H192O96
  HADLOQ01_clean                                C48Co4H32N16
  HAJMIQ_clean                                  C288Cu48H96O192
  HEXVEM_clean                                  C192Cu12H120N48O48
  HIFTOG01_clean                                C48H24O26Zn8
  HIHGEM_manual                                 C21Er2H12O6Si2
  HOLQIK_clean                                  C360H192N24O128Zn32
  HUNCIE_clean                                  C400Cu16H176O96
  HUYKIV_clean                                  C384H48N48Ni24O96
  HUZXAD_clean                                  C424H296N16O96Zn16
  ICAQIO_clean                                  C276Co12H168N12O48
  ICAQOU_clean                                  C276Cu12H168N12O48
  ICAROV_clean                                  C276H168N12Ni12O48
  IFEHUY_clean                                  C48H12Mn12O24S12
  IGAGUU_clean                                  C252Cl28Cr18Cu12H216N36O78
  IKETIB_clean                                  C288Cu48O192
  IKETUN_clean                                  C288Cu48O192
  ILECIN_clean                                  C24H24Mg8O48
  ILINIC_clean                                  C16Cd4N16Re24S32
  IMUVES_clean                                  C288In96O224
  ITAPAU_clean                                  C24Cu16N24
  ITAPIC_clean                                  C24Cu16N24
  IWEVAJ_clean                                  C384Cu56N48O192
  IWIPIO_clean                                  C28Cu16N20
  IYOWID_manual                                 C276H168N12O48Zn12
  IYUQID_clean                                  C480N240Na52
  IZEPAF_clean                                  C288Cr36H144O156
  JALLOA_clean                                  C288Ce96O320
  JOJKUQ_clean                                  C320Cu32H128N144O144Zn8
  JUTCUW_SL                                     C4Cd2N4
  KECRAL_clean                                  C12Cd6N12
  KEFBEE_clean                                  C54H18O24Zn6
  KEFBOO_clean                                  C54H18O24Zn6
  KELJAN_clean                                  C192Cu96H192N288O64
  KIYTOD_clean                                  C448Cu32H168N32Ni8O128
  KOZQEX_clean                                  C252Cu18H120N12O72
  KOZQIB_clean                                  C372Cu18H216N12O72
  KUKZOH_clean                                  C384H240N96O104Zn32
  KUSZED_clean                                  C48Cd20N32
  KUVMIZ_clean                                  C416Cu8H248N32Si8
  KUXREC_clean                                  C48Fe6H24O26
  LAGTIY_clean                                  C36O26S6Yb6
  LASYOU_clean                                  C48Cu6H18O24
  LATCIS_clean                                  C48Cd12
  LAWFOF_clean                                  C192H96O104Zn32
  LAWFUL_clean                                  C192H96O104Zn32
  LAWGAS_clean                                  C192H96O104Zn32
  LAWGEW_clean                                  C48H24O26Zn8
  LAWGIA_clean                                  C48H24O26Zn8
  LAWGOG_clean                                  C48H24O26Zn8
  LAWGUM_clean                                  C48H24O26Zn8
  LEHXUT_clean                                  C408Cu24H216N24O120
  LEJCEK_clean                                  C270H240O100Zn16
  LIKDOA_clean                                  C512Cu48O192
  LIRFIB_clean                                  C24Cr4Na4O48
  LIZWEX_charged                                C216Cu48H72N104O224
  LUDLED_clean                                  C288Cu48H96O192
  LUDLIH_clean                                  C288Cu48H96O192
  LUMZUO_clean                                  C12Mn6N12S16W12
  LUNBAX_clean                                  C12Fe6N12S16W12
  LUNBEB_clean                                  C12Co6N12S16W12
  LURRIA_clean                                  C432Cu24H192O96
  LUXDUE_clean                                  C240H48N96O192Zn56
  LUXFEQ_charged                                C204Cd24H84N96Na24O174
  LUXFOA_clean                                  C240H48Mn56N96O192
  LUXFUG_clean                                  C240Co56H48N96O192
  LUYHAP_clean                                  C60Cu6H18O24
  MAWFIC_clean                                  C96H64Mo96N16O224Zn32
  MEHMET_clean                                  C336Cu24H96O96
  MEJMOE_clean                                  C192H96O104Zn32
  MEXJAC_clean                                  C36I12O24Sm4
  MIXBEC_clean                                  C416Cu32H192N96O128
  MOCKAR_clean                                  C54Cu6H24O24
  MOCKEV_clean                                  C48Cu6H18N6O24
  MUDTAH_clean                                  C288H96O96Zn24
  MUDTEL_clean                                  C288Cu24H96O96
  NAMDUD_clean                                  C432H192Mn24O96
  NANPUN_clean                                  C72Cd20N8
  NEXVET_clean                                  C192H96Ni32O104
  NEYVEU_clean                                  C324H264N60O48Zn12
  NIBHOW_clean                                  C192Cu12H96N24O48
  NIBHUC_clean                                  C432Cu24H192N112O96
  NIBJAK_clean                                  C216Cu12H96N56O48
  NIMXIS_clean                                  C40H16N4O30Zn7
  NINHOH_clean                                  C8Cd4N8
  NOGDAP_clean                                  Al18O72P18
  NUBPIL_clean                                  C44Cu4H24N8O16
  NUTQAV_clean                                  C54Cu6H18O24
  OFAWAV_clean                                  C48H24Hf6O24
  OFAWEZ_clean                                  C48H24Hf6O24
  OFERUN06_clean                                C48H24N24Zn6
  OHUMIP_clean                                  C120H56Mo96O240Zn32
  OJICUG_clean                                  C48H24O26Sc6
  OMUSAS_clean                                  C480O56Zn32
  OQIZUL_clean                                  C288Cu48H96O192
  OROKEN_clean                                  C20Cl24Cu4H12N16Nb12S12
  PACZOK_clean                                  O288P48V120
  PEDRIA_clean                                  C192H96O104Zn32
  PEVQIS_clean_h                                C192H96O104Zn32
  PEVQOY_clean_h                                C192H96O104Zn32
  PEXFAA_clean                                  C44H24Mg8O32
  PIBNUK01_clean                                C192H96N24O48Zn12
  PIBNUK_clean                                  C192H96N24O48Zn12
  PIBPIA_clean                                  C192Cd12H96N24O48
  PIYZAZ_clean                                  C8Cd2
  PIYZED01_clean                                C32Cd8
  PIYZED02_clean                                C32Cd8
  PIYZED03_clean                                C32Cd8
  PIYZED_clean                                  C32Cd8
  PODKOK_clean                                  C384Cu24H192N80O96
  PODKUQ_clean                                  C432Cu24H216N72O96
  POFSIN01_clean                                C32Cd8
  POFSIN02_clean                                C32Cd8
  POFSIN03_clean                                C32Cd8
  POFSIN04_clean                                C32Cd8
  POFSIN_clean                                  C32Cd8
  POZHUI_ion_b                                  C6H5In1Mg1N2O7
  PUTYEI_clean                                  Ag4C48N24
  PUZLAZ_clean                                  C48H16In4O32S8
  PUZLUS_clean                                  C312Co12H192N120S24
  QALHAO_clean                                  C192Cu96N288O32
  QALHES_clean                                  C192Cu96N288O32
  QAWDID_clean                                  C36Mg4O24Zn4
  QISNAJ_clean                                  C36Cd8Cl4H12O24
  QISNEN_clean                                  Br4C36Cd8H12O24
  QISNIR_clean                                  C36Cd8H12I4O24
  QIYDAF_clean                                  C264Cu12H120O48
  QIYDIN_clean                                  C264Cu12H120O48
  QIYDOT_clean                                  C284Cu12H136N4O48
  QOFLAA_clean                                  C32Cu8H16N16O16
  QOWRAV02_clean                                C432Cu24H240O96
  QOWRAV03_clean                                C432Cu24H240O96
  QOWRAV04_clean                                C432Cu24H240O96
  QOWRAV05_clean                                C432Cu24H240O96
  QOWRAV06_clean                                C432Cu24H240O96
  QOWRAV07_clean                                C432Cu24H240O96
  QOWRAV08_clean                                C432Cu24H240O96
  QOWRAV09_clean                                C432Cu24H240O96
  QOWRAV10_clean                                C432Cu24H240O96
  QOWRAV11_clean                                C432Cu24H240O96
  QOWRAV12_clean                                C432Cu24H240O96
  QOZWAF_clean                                  C72H240N48Ni48O272P8W84
  QUNVIG_clean                                  C304Co28F48H240N80
  QURPIE_clean                                  C288Cl48Cu24H144N48O256Zr24
  QURPOK_clean                                  Br96C288Fe24H144N48O160Zr24
  RAHNOF_clean                                  C288Cu24H120N24O96
  RANCEQ_clean                                  C344H228N24O60Zn16
  RASGAT_clean                                  C8Cu16I16N8S8
  REYMOZ_clean                                  C288Cu48H96O192
  REZJIR02_clean                                C24H24Mn8O48
  REZJIR03_clean                                C24H24Mn8O48
  REZJIR_clean                                  C24H24Mn8O48
  REZXEA_clean                                  C48Cr6O26
  REZXIE01_clean                                C24Fe6O26
  REZXIE_clean                                  C24Fe6O26
  REZXOK_clean                                  C72Fe6O26
  RIFGAQ_clean                                  C288Cu48H96O192
  RIZXUT_clean                                  C36H12N12O40Zn8
  RONZID_clean                                  C8Cd4N8
  RONZOJ_clean                                  Ag8C56Cd4N24
  ROQDIM01_clean                                Fe4N72Na4
  ROQDIM02_clean                                Fe4N72Na4
  ROQDIM03_clean                                Fe4N72Na4
  ROQDIM04_clean                                Fe4N72Na4
  ROQDIM_clean                                  Fe4N72Na4
  ROQFUA01_clean                                Fe4K4N72
  ROQFUA02_clean                                Fe4K4N72
  ROQFUA03_clean                                Fe4K4N72
  ROQFUA04_clean                                Fe4K4N72
  ROQFUA05_clean                                Fe4K4N72
  ROQFUA06_clean                                Fe4K4N72
  ROQFUA_clean                                  Fe4K4N72
  ROQMER01_clean                                Cr4N72Na4
  ROQMER02_clean                                Cr4N72Na4
  ROQMER03_clean                                Cr4N72Na4
  ROQMER_clean                                  Cr4N72Na4
  ROQNES01_clean                                Cr4K4N72
  ROQNES02_clean                                Cr4K4N72
  ROQNES03_clean                                Cr4K4N72
  ROQNES04_clean                                Cr4K4N72
  ROQNES_clean                                  Cr4K4N72
  RUBDUP_clean                                  C408H168O48Zn12
  RUTNOK_manual                                 C138H102N12O26Zn8
  RUVCES_clean                                  O48S16Zn8
  RUVKAV_clean                                  C60Cu6H18O24
  SAJRAW10_clean                                C32Cd8
  SAJRAW11_clean                                C32Cd8
  SAJRAW_clean                                  C32Cd8
  SATRIP_clean                                  C8Nd2O16
  SATROV_clean                                  C8Gd2O16
  SAXLEK_clean                                  Ag4C16N12
  SIZPUN_clean                                  C288H72N24O144Zn24
  SOKKUZ_clean                                  C48H16In4O32S8
  SOMFAC_clean                                  C48H16In4O32S8
  SOMFEG_clean                                  C48H16In4O32S8
  SOMFIK_clean                                  C48H16In4O32S8
  SOYWUZ_clean                                  C288Cu48O192
  SOZBIS_clean                                  C32Cd8
  TANBOZ_clean                                  C12Cu8N12
  TILVOZ_clean                                  C32Cd8
  TILVUF_clean                                  C16Cd4
  TILWAM_clean                                  C16Cd4
  TILWEQ_clean                                  C32Cd8
  TIRHIL_clean                                  Ag4C24Cr4O48
  TOVKOG_clean                                  C150Fe9H84N6O39
  UDAMET_clean                                  Ag64C64I56
  UDANEV_clean                                  C120H24In32N48O96
  UFEMIC_clean                                  C40Cu16N16
  UHUPET_clean                                  C622O152Zn32
  ULASAD_clean                                  C48Co6Cr4H20N28
  UMOBEF_clean                                  C378Cu18H234O90
  UMODEH16_clean                                C396Cu18H270O90
  UMOVOJ_clean                                  C378Cu18H234O90
  UVIPIZ_clean                                  C288Cu48O192
  UVIPOF_clean                                  C288Cu48O192
  UXISUR_clean                                  C288Cu48H96O192
  VACFOV_clean_h                                C48H24In3O24
  VAMYEQ_clean                                  C340Cu24H224N36O80
  VAMYUG_clean                                  C340Cu16H224N36Ni8O80
  VATYAR_clean                                  C8Nd2O16
  VATYEV_clean                                  C8Gd2O16
  VATYIZ_clean                                  C8Nd2O16
  VATYOF_clean                                  C8Gd2O16
  VAZTOG_clean                                  C48H24O26Zn8
  VAZTUM_clean                                  C192H96O104Zn32
  VEBHUG_SL                                     C48H12O26S12Zn8
  VEGBUG_clean                                  C240H48O144S72Zr36
  VEGCAN_clean                                  C240H48Hf36O144S72
  VEHJID01_clean                                C36H12O24Zn8
  VOLRAQ01_clean                                C384O200Zn64
  VOVQEE_clean                                  Ag8C40Cu20N40
  VUJBEI_clean                                  C288H96O96Zn24
  VUJBIM_clean                                  C288Cu24H96O96
  VUSKAW_clean                                  C48H24O26Zn8
  VUSKEA_clean                                  C48H24O26Zn8
  WABWEC_clean                                  C24Cu12O72
  WAVQIV_ion_b                                  C324H180In12N12Nd8O139
  WAVQOB_clean                                  C324H180In12O88Pr8
  WAVROC_clean                                  C432H240In12Mg12O108
  WEBKAR_clean                                  C432Co64In24O288
  WEBKEV_clean                                  C480In24O288Zn64
  WILRAK_clean                                  C40Cd16N24
  WILREO_clean                                  C40Cd16N24
  WILRIS_clean                                  C32Cd12N16
  WIZMAV02_auto                                 C336H208O128Zr24
  WOLREV_clean                                  C348H192Mn24N192
  WULJUJ_clean                                  C288Cu48H96O192
  WULKAQ_clean                                  C288Cu48H96O192
  WUSCUJ_clean                                  C40Cd8Cu16N40
  XAFFUH_clean                                  C320Cu16H192N16O64
  XAHPUT_clean                                  C240Cu8H128O40
  XAHQAA_clean                                  C224Cu8H128O40
  XALTOV_clean                                  C36Cl8Co8H12N36
  XAPGAZ_clean                                  C72H24Mo96O272P8Zn32
  XAPGED_clean                                  C72H24Mo96O240Zn32
  XIGWUF_clean                                  C12Li6Mo2N12
  XIYYEL_clean                                  C24O48Zn8
  XONLES01_clean                                C448Cu16H192O80
  XONLES_clean                                  C448Cu16H192O80
  XOTHAP_clean                                  C8Nd2O16
  XUDNUH_clean                                  C272Cu16H160N16O64
  XUDPET_clean                                  C368Cu16H240N48O80
  XUDPOD_clean                                  C312Cu16H192N36O64
  XUFYAA_clean                                  C432H240Mg12O96
  YARYIZ_clean                                  C16Cd8H24N24
  YARZEZ02_clean                                C40Cd8N60
  YASLOW_clean                                  C336H192N32O240Zn32
  YEFNEC_clean                                  C32Cd8
  YEFNIG_clean                                  C32Cd8
  YEFNOM_clean                                  C32Cd8
  YEFPAA_clean                                  C32Cd8
  YEFPEE_clean                                  C32Cd8
  YOBYEV_clean                                  C352Co12H160O128Zn20
  YODWOF_clean                                  C312H120O96Zn28
  YODWUL_clean                                  C288H144N24O120Zn28
  YOLGUB_clean                                  C38Cu18N22
  YOMNIZ_clean                                  N72Na4Ru4
  YOZNAE_clean                                  C288Cu48H96O192
  YUGLES_clean                                  C54Cu6H18O24
  YUTGEZ_clean                                  C60Fe4N24Sn12
  ZACHIX_clean                                  C288Cu48H96O192
  ZELQAK_clean                                  C288H112N48O128Zn32
  ZELROZ_manual                                 C42H24O19Zn4
  ZIGFIG_clean                                  C288Cr48H96O192
  ZIVCOY_clean                                  C432Cu24O108
  ZOHFUZ_clean                                  C288Fe48H96O192
  acs.inorgchem.6b02413_ic6b02413_si_002_clean  C336H224O128Tb24
  acscombsci.5b00188_3001288_clean              C74Cu8H48N8O59
  acscombsci.5b00188_5020072_clean              C50H18N8O13Zn4
  acscombsci.5b00188_5036495_clean              C32H16N2O10Zn2
  c4ce00408f_c4ce00408f2_clean                  C288Cu48F96H96O192
  c6ce00407e_c6ce00407e9_clean                  C37Cu2H16O8
  cg200332y_si_002_clean                        Ga2H2O16P4
  cg900153m_si_001_clean                        C288H192O120Zn28
  ic101935f_si_002_auto                         C192H120N48O52Zn16
  ic2017598_si_001_clean_h                      C48H24O26Zn8
  ic5029383_si_002_clean                        C336H168N24O104Zn32
  ic5b00096_auto                                C336H208O128Zr24
  ic5b00096_si_002_clean                        C288Cl48Cu24H144N48O256Zr24
  ic7025158-file001_clean                       I8Si4
  ja074366osi20070816_031204_clean              C48H24O26Zn8
  ja110042b_si_003_clean                        C264Co24H120N24O120
  ja4012707_si_003_clean                        C8Zn2
  ja4012707_si_005_manual                       C32N24Zn12
  ja406030p_si_002_manual                       Br1C9Cr1H4N1O4Zn1
  ja406030p_si_007_manual                       C9Cr1H4N2O5Zn1
  ja500330a_si_006_auto                         C336H208O176Zr24
  ja5111317_ja5111317_si_002_auto               C216H124N12Ni3O32Zr6
  ja512973b_si_002_auto                         C228H166O32Zr6
  ja512973b_si_003_auto                         C216H130N12O32Zr6
  ja512973b_si_004_auto                         C228H118O32Zr6
  ja512973b_si_005_auto                         C240H130N12O32Zr6
  ja5b00365_si_002_clean                        C354H252O78Zn24
  jacs.6b01663_ja6b01663_si_003_clean           C336H216O72Zr18
  la4012839_si_002_auto                         C288H96O192Zn48
```

### Named MOF fixture

```
  IRMOF-1 (MOF-5)   Zn32O104C192H96   a large-pore MOF carried as a built-in fixture
```
