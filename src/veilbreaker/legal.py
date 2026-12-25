"""Copyright and attribution text shown in the app, the installer and every exported report."""
from html import escape

COPYRIGHT_HOLDER = "Jesse C. Floyd"
CONTACT_EMAIL = "Floyd1551@gmail.com"
FIRST_YEAR = 2026
OPENCELLID_ATTRIBUTION = "Contains cell data from OpenCellID (opencellid.org), licensed CC BY-SA 4.0."
_FOOTER_CLASS = "veilbreaker-copyright"


def copyright_line(year: int = FIRST_YEAR) -> str:
    years = str(FIRST_YEAR) if year <= FIRST_YEAR else f"{FIRST_YEAR}–{year}"
    return f"Copyright © {years} {COPYRIGHT_HOLDER}. All rights reserved."


def about_text() -> str:
    from . import __version__
    return (f"Veilbreaker Desktop {__version__}\n{copyright_line()}\n\n"
            "Field diagnostics. Veilbreaker is receive-only for radio: it does not transmit radio signals, intercept "
            "communications or change device configuration. Network tests send traffic only when you choose them.\n\n"
            "Third-party notices: Veilbreaker includes open-source components under their own licences, "
            "including the GNU LGPL for Qt and Qt for Python. See THIRD-PARTY-NOTICES.txt and the "
            "third-party-licenses folder in the application folder, which also describe how to obtain their source code.\n"
            f"{OPENCELLID_ATTRIBUTION} (when an included cell reference is used)\n\n"
            f"Contact: {CONTACT_EMAIL}")


def footer_html() -> str:
    return f'<footer class="{_FOOTER_CLASS}"><p>{escape(copyright_line())}</p></footer>'


def finish_html(page: str) -> str:
    """Put the copyright footer before </body> once; append it to a fragment."""
    if _FOOTER_CLASS in page:
        return page
    index = page.rfind("</body>")
    return page[:index] + footer_html() + page[index:] if index >= 0 else page + footer_html()
