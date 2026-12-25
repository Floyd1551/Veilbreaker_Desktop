"""PLMN codes reserved for test and private networks.

A cell whose MCC/MNC falls here belongs to a test or private deployment (for example a
private LTE/5G network on CBRS), so public cell references are not expected to list it.
Sources: ITU-T E.212 (MCC 001 test networks; MCC 999 internal use) and the CBRS Alliance
shared HNI 315-010.
"""
from typing import Optional

STATUS = 'private or test network'


def _digits(value) -> Optional[str]:
    text = str(value).strip() if value is not None else ''
    return text if text.isdigit() else None


def private_network_label(mcc, mnc) -> Optional[str]:
    """A label for a test or private PLMN, else None. MNC '10' and '010' are the same network."""
    mcc_text = _digits(mcc)
    if mcc_text is None:
        return None
    code = int(mcc_text)
    if code == 1:
        return 'test network (MCC 001)'
    if code == 999:
        return 'private network (MCC 999, ITU-T E.212 internal use)'
    mnc_text = _digits(mnc)
    if code == 315 and mnc_text is not None and int(mnc_text) == 10:
        return 'CBRS shared HNI 315-010 (private network)'
    return None
