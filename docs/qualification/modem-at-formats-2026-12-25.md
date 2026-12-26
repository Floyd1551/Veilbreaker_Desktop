# Cellular modem AT formats: vendor-manual reference

Date: 2026-12-25. This is the source for the vendor drivers in `src/veilbreaker/modem_vendors.py`.

All of these manuals were read as PDF text. The example lines are copied from the manuals. Where a PDF wrapped a line, it has been rejoined here, and the entry says so.

No driver here has been run against a physical modem. Every row is **fixture-tested, not physically qualified**.

## Rules the drivers follow

- **Read-only.** Only query and read commands are sent. A command that changes modem state is never sent, even where a manual uses one to turn on reporting (u-blox `AT+UCGED=2`).
- **Manual fields only.** A value is reported only from a field the manual defines. Scaling is applied only where the manual states it.
- **Unknown stays unknown.** A field with no stated unit or radix is kept as a vendor-prefixed raw value, and its unit is reported as unknown.
- **Personal identifiers are never stored.** That covers the IMSI, TMSI and MME identifiers in these responses.

## Implemented

### Quectel LTE Standard: `AT+QENG="servingcell"` (driver `quectel_lte`)

**Source:** *EC2x&EC9x&EG2x-G&EM05 Series AT Commands Manual* V2.0, 2021-02-24, §6.17. Read from a mirror of the Quectel PDF, https://bluerobotics.com/wp-content/uploads/2025/05/Quectel_AT_Commands_Manual_V2.0.pdf. The V2.2 manual on Quectel's own site needs a login.

**Models matched:** Quectel EC2x, EC9x, EG2x and EM05 (for example EG25-G and EC25). Quectel RM/RG 5G models stay on `quectel_rm5xx`. The EC200/EG200 series (EC200A, EC200U, EC200T, EG200N) has its own AT manual, not cited here, so it stays on the generic 3GPP driver.

**Syntax:**
```
+QENG: "servingcell",<state>,"LTE",<is_tdd>,<mcc>,<mnc>,<cellID>,<pcid>,<earfcn>,<freq_band_ind>,<ul_bandwidth>,<dl_bandwidth>,<tac>,<rsrp>,<rsrq>,<rssi>,<sinr>,<srxlev>
```

**Fields:**
- `cellID` is hexadecimal.
- `tac` is hexadecimal in the example; its definition states no radix.
- Bandwidth codes: 0=1.4, 1=3, 2=5, 3=10, 4=15 and 5=20 MHz.
- `<sinr>` is "Logarithmic value of SINR. Range: -20–+30. Unit: dB". It is reported as given, with no scaling.
- `rsrp`, `rsrq` and `rssi` are given in dBm/dB by the 3GPP reference.
- `-` marks an invalid value.

**Example** (rejoined from a wrapped line):
```
+QENG: "servingcell","NOCONN","LTE","TDD",460,00,82E8C80,87,38400,39,5,5,550A,-93,-13,-59,-4,46
```

### SIMCom SIM82xx/SIM83xx: `AT+CPSI?` (driver `simcom`)

**Source:** *SIM82XX_SIM83XX Series AT Command Manual* V1.02, 2021, §4.2.12. Read at https://www.cartft.com/support_db/support_files/SIM82XX_SIM83XX%20Series_AT%20Command%20Manual_V1.02.pdf.

**Models matched:** SIM82xx and SIM83xx (for example SIM8262A and SIM8202G).

**Syntax:**
- LTE: `+CPSI: <System Mode>,<Operation Mode>,<MCC>-<MNC>,<TAC>,<SCellID>,<PCellID>,<Frequency Band>,<earfcn>,<dlbw>,<ulbw>,<RSRQ>,<RSRP>,<RSSI>,<RSSNR>`
- EN-DC second line: `+CPSI: NR5G_NSA,<PCellID>,<Frequency Band>,<earfcn/ssb>,<RSRP>,<RSRQ>,<SNR>,<scs>,<NR_dl_bw>`
- SA: `+CPSI: NR5G_SA,<Operation Mode>,<MCC>-<MNC>,<TAC>,<SCellID>,<PCellID>,<Frequency Band>,<earfcn>,<RSRP>,<RSRQ>,<SNR>`

**Scaling, as the manual states it:**
- RSRP is "dBm x10".
- RSRQ is "dB x10".
- RSSI is "dBm x10".
- NR SNR runs −230..400, meaning −23.0..40.0 dB.
- LTE RSSNR is plain dB.

**Other fields:**
- TAC is hexadecimal with a `0x` prefix.
- SCellID is decimal.
- scs: 0=15, 1=30, 2=60 and 3=120 kHz.

**Example:**
```
+CPSI: LTE,Online,460-11,0x5A1E,187214780,257,EUTRAN-BAND3,1850,5,5,-94,-850,-545,15
+CPSI: NR5G_NSA,644,NR5G_BAND78,627264,-960,-120,95,1,12
```

**Not matched: SIM7500/SIM7600.** The *SIM7500_SIM7600 Series AT Command Manual* (V3.00, 2021-11-18, §4.2.14; also checked V1.10) has the same field order. But it gives no units for RSRQ, RSSI or RSSNR, and it has no LTE example. SIM7600 modems therefore stay on the generic 3GPP driver until a real capture settles the units.

### Telit LE910Cx: `AT#RFSTS` (driver `telit`)

**Source:** *LE910Cx AT Commands Reference Guide* 80502ST10950A Rev. 18, 2023-05-18, for software 25.21.xx and 25.30.xx, §3.4.38. Read at https://multitech.com/wp-content/uploads/80502ST10950A_LE910Cx-AT-Command-Reference.pdf.

**Models matched:** Telit LE910Cx (for example LE910C1-NF and LE910C4-NF).

**Syntax** (LTE):
```
#RFSTS:<PLMN>,<EARFCN>,<RSRP>,<RSSI>,<RSRQ>,<TAC>,[<TXPWR>],<DRX>,<MM>,<RRC>,<CID>,<IMSI>,[<NetNameAsc>],<SD>,<ABND>,<SINR>
```

**Fields:**
- PLMN is quoted and space-separated, for example "262 25".
- TAC is hexadecimal (40A5).
- TXPWR is in 1/10 dBm.
- `<SINR>` runs 0–250 and converts as "( SINR * 2 ) / 10 - 20 = dB", which is SINR/5 − 20.
- CID radix is not stated for LTE. It is kept raw.
- IMSI is never stored.

**Example:** the manual gives example values per field but no complete response line. The fixture `tests/fixtures/modems/telit.txt` is built from those per-field examples and is labelled that way.

**Not matched: FN980/FN990.** The *FN990Axx AT Commands Reference Guide* sits behind a Telit login, and no authoritative NR `#RFSTS` format was found. These models stay on the generic driver.

### Fibocom FM350: `AT+GTCCINFO?` (driver `fibocom`)

**Source:** *FM350 AT Commands User Manual* V2.10, ©2023, §11.1.15. Read at https://www.minipc.de/support_db/support_files/Fibocom_FM350_AT%20Commands%20User%20Manual_V2.10.pdf.

**Models matched:** Fibocom FM350.

**Layout:** a `+GTCCINFO:` header line, then un-prefixed cell lines:
```
<IsServiceCell>,<rat>,<mcc>,<mnc>,<tac>,<cellid>,<earfcn|narfcn>,<physicalcellId>,<band>,<bandwidth>,<rssnr|ss_sinr>,<rxlev>,<rsrp|ss_rsrp>,<rsrq|ss_rsrq>
```
- IsServiceCell: 1 = service cell.
- rat: 4 = LTE, 9 = NR.

**Signal values are index codes.** The conversions below come from the manual's tables and give the lower bound of each bin:
- LTE RSRQ: (idx − 40) / 2 dB.
- LTE rssnr: idx / 2 dB. 255 means invalid.
- NR ss_rsrp: idx − 157 dBm.
- NR ss_rsrq: (idx − 87) / 2 dB.
- NR ss_sinr: (idx − 47) / 2 dB. 255 means unknown.
- **LTE RSRP:** the manual defines only "0 = < −140 dBm". The index is kept raw, and LTE RSRP is reported as unknown.

**Radix:** TAC and cell ID are "integer type", with ranges written in hex, and the output radix is not stated. They are kept raw.

**Example:** the manual has no example lines. The fixture is built from the syntax and is labelled that way.

**Not matched: FM150 and L850-GL.** No manual was found for them.

### Cinterion/Thales PLS62-W and ELS62-W: `AT^SMONI` (driver `cinterion`)

**Sources:**
- *ELS62-W AT Command Set* Rev. 02.200, 2026-07-27, §8.9. Read at https://cdn.lantronix.com/wp-content/uploads/pdf/TC_ELS62-W_AT_Command_Set_User_Guide_v02.200_r3.pdf.
- *PLS62-W AT Command Set* V02.000, 2020-05-12. Read at https://www.euromobile.ru/upload/iblock/f23/pls62_w_atc_v02000%20(1).pdf.

**Models matched:** PLS62 and ELS62.

**Idle syntax:**
```
^SMONI: ACT,EARFCN,Band,DL bandwidth,UL bandwidth,Mode,MCC,MNC,TAC,Global Cell ID,Physical Cell ID,Srxlev,RSRP,RSRQ,…
```
- On the ELS62-W the line continues `LTEA,Conn_state,CA_DL,CA_UL,RS-SINR,CSGid`. On the PLS62-W it ends at `Conn_state`.
- In a dedicated connection (Conn_state CONN), position 12 is `TX_power` in 1/10 dBm instead of `Srxlev`.
- RS-SINR has no stated unit. It is kept raw as `cinterion_rs_sinr`.
- `^SMONI: 4G,SEARCH` means no cell, and nothing is reported.

**Examples:**
```
^SMONI: 4G,6300,20,10,10,FDD,262,02,BF75,0345103,350,33,-94,-7,,NOCONN,,,0,
^SMONI: 4G,6300,20,10,10,FDD,262,02,BF75,0345103,350,33,-94,-7,NOCONN
```

**Not matched: ELS61 and EXS82.** Their manuals were not retrieved.

### u-blox SARA-R4, SARA-R5 and LARA-R6: `AT+UCGED?` (driver `ublox`)

**Sources:**
- SARA-R5: UBX-19047455 R06 (2020-09-28), §7.16.
- LARA-R6: UBX-21046719 R07 (2022-08-22), §7.15.
- SARA-R4: UBX-17003787 R22 (2021-06-28), §7.17.

These were read at cdn.sparkfun.com.

**Read-only limit.** The detailed report comes only in reporting mode 2, which is set with `AT+UCGED=2`. That command changes modem state, so Veilbreaker never sends it. If `AT+UCGED?` answers in another mode, the driver reports that the mode is not 2 and leaves the values unknown.

**Radio access technology.** Line 2 starts with `<rat>`. All three manuals give the same list: 2 2G, 3 3G, 4 4G, 5 unknown, 6 LTE Cat M1, 7 NB-IoT (LARA-R6 §7.15; read from the SparkFun copies, 2026-12-25). The LTE layout below is used for 4, 6 and 7 only. For 2, 3 and 5 the driver reports the technology and leaves the values unknown; 2G and 3G have other layouts that Veilbreaker does not read.

**SARA-R5 and LARA-R6.**
- Line 2: `<rat>,<svc>,<MCC>,<MNC>`.
- Line 3:
  ```
  <EARFCN>,<Lband>,<ul_BW>,<dl_BW>,<TAC>,<LcellId>,<P-CID>,<mTmsi>,<mmeGrId>,<mmeCode>,<RSRP>,<RSRQ>,<Lsinr>,…
  ```
- RSRP is an index: idx 1..96 covers −140..−44 dBm (idx − 141). 255 means unknown.
- LARA-R6 RSRQ is an index 0–34 in 0.5 dB steps from −19.5 dB.
- SARA-R5 RSRQ is "extended" (−30..46) with no stated mapping. It is kept raw.
- Lsinr is in dB.
- TAC and LcellId are hexadecimal.

Example, with lines 1 to 3 rejoined from a table column:
```
+UCGED: 2
6,0,001,01
2525,5,25,50,2b67,69f6bc7,111,00000000,ffff,ff,67,19,0.00,255,255,255,67,11,255,0,255,255,0,0
```

**SARA-R4.**
- Line 2: `<rat>,<MCC>,<MNC>`.
- Line 3:
  ```
  <EARFCN>,<Lband>,<ul_BW>,<dl_BW>,<TAC>,<P-CID>,<RSRP_value>,<RSRQ_value>,<NBMsinr>,…
  ```
- RSRP is in dBm and RSRQ in dB.
- NBMsinr is in 1/5 dB: SINR/5 − 20.
- There is no cell ID field.

Example:
```
6,310,410
5110,12,10,10,830e,162,-86,-14,131,-1,3,255,128,"FB306E02"
```

## Existing drivers: points to confirm on hardware

**`quectel_rm5xx`.** The RM500Q (V1.1) and RM520N (V1.0.0) manuals state that LTE SINR in `+QENG` is coded: "Y = (1/5) × X × 10 − 20", which is dB = 2X − 20. The existing driver reports the raw value. Two things argue against changing it now:
- the RM500Q manual's own examples contradict its ranges (an NSA SINR of 160 against a stated range of −20..30);
- the driver has not been run on hardware.

Since the 1.0 review (I-12) the driver keeps the value as `quectel_lte_sinr_raw` and leaves `lte_sinr` unknown, so no wrong dB figure reaches the findings. Qualification item: compare `AT+QENG` with `AT+QCSQ` and the modem's own UI on a real RM520N, then convert.

## Not implemented: no authoritative format

- Telit FN980/FN990 (manual behind a login)
- Fibocom FM150 and L850-GL
- Cinterion ELS61 and EXS82
- SIMCom SIM7500/SIM7600 (units not stated)

All of these use the generic 3GPP driver.
