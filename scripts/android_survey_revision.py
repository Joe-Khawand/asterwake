"""Stable profile stamps for byte-equivalent survey outputs across APK updates."""


def equivalent(revision):
    # Adding 0100 to title admission changed the survey source hash. The same 0400 dump
    # still generates the same rows. Only this exact set of sources and hooks is equivalent.
    if revision == "fa281d27b450920503aa8e344872a339c3efc266f357f01fd90f9906bbb2e090":
        return "1aa4a878e9c2ca0eec6ec78847f673cfc1c1690afec084c1553c6dfa9e548e05"
    # Taking every vk* import as the host's (profile_guess.py) changes only games without NVN, which were refused before it.
    if revision == "f3a9b5c4d93e632a89851957c70e1c292d81866ac70dd84444cd5fea499fdf74":
        return "164bccdee838a29feebe9716293da9bc7fb2734b792be6fad0acba12d3e0312c"
    return revision
