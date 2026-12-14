# Links from console messages to the documentation (no imports: loaded by
# modules that must stay light, e.g. linkguard)
#
# This file may be distributed under the terms of the GNU GPLv3 license.
TROUBLE_URL = ("https://github.com/tetsu97/klipper-phase-correction/blob/"
               "main/docs/troubleshooting.md")


def trouble(anchor):
    """Link to a troubleshooting entry (its heading's GitHub anchor)."""
    return "%s#%s" % (TROUBLE_URL, anchor)
