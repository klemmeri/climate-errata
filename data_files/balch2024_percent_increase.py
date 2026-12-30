"""Balch et al. 2024 (Science): is it +249% or +149%?
Climate Errata, https://climateerrata.org/entries/balch-et-al-2024-science.html

The four averages are typed in from the paper's Table S8 (mean peak daily fire growth, hectares a day).
A value that is 249% OF the starting value is an INCREASE of 149%. Needs: Python 3 only.
"""
for region, y2001, y2020 in (("Western US", 1025, 2557), ("California", 1175, 4676)):
    share = 100 * y2020 / y2001
    print(f"{region}: {y2001} to {y2020}. 2020 is {share:.0f}% of 2001, an increase of {share - 100:.0f}%.")
