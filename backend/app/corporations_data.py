"""
Vendored copy of the corporation lists from the main project's
corporations.py - backend/ is deployed as a standalone container (Cloud Run)
that doesn't have access to the parent Tkinter project's files, so this data
is duplicated here rather than imported across projects via sys.path (that
approach worked for local dev but broke in the actual container, since
Docker only COPYs backend/app, not the parent directory).

Keep this in sync with ../../corporations.py manually until this becomes a
shared package - these rarely change, but if group1/2/3 membership is ever
edited in the Tkinter app, mirror the change here too.
"""

group1_corporations = {
    "ATLANTIC STARGEM", "GALLIUM GRANITE", "GOLD BARS", "GREEN AMBER (J)",
    "KING-ASIA GROUP", "KRYPTON KNIGHT", "MAXI-WEALTH", "METROGOLD STAR",
    "NORTH-WESTERN PACIFIC", "PACIFIC METROSTAR", "PUREGOLD KARAT",
    "SAN SEBASTIAN SILVER", "WORLDCREST", "WORLDGEM"
}

group2_corporations = {
    "ASIAPHIL STAR", "MAJOREVIM", "MEGAWORLD DOMESTIC", "NORTHERN SUNSTAR",
    "SAINT BARBARA PRIME", "SAN RAMON PLATINUM", "SILVERSTAR (J)"
}

group3_corporations = {
    "ALEXITE (J)", "GOLDSTAR ATLANTIC", "GOOD QUALITY ASSURANCE", "HOMENEEDS",
    "INTER WORLD GEM", "KRISTAL CLEAR DIAMOND (J)", "MONEYMAX", "MULTIGAINED",
    "PRIMARY MAX", "PRINCESS CUT (J)", "SAFELOCK",
    "SUREPLEDGE", "UNIWORLD-ASIA", "YELLOW ENDURANCE"
}

# Global Reliance Management and Holdings Corp branches - NOT a corporation
# set like the three groups above. It's a specific branch-name allowlist
# that sits WITHIN Group 1's corporations (same corporations, a named
# subset of branches), so it has to be checked by branch name, not by
# resolving the branch's corporation to a group.
global_reliance_branches = {
    "Agoo", "Alabang Center", "Alfonso", "Aliaga", "Amoranto", "Antipolo 1", "Antipolo 2",
    "Aringay", "Aurora", "Avenida", "Bagbag", "Baguio 2", "Bajac-Bajac", "Baler 1", "Baler 2",
    "Baligatan", "Bambang", "Banawe 2", "Barreto 1", "Bauang", "Bayani", "Bayawan", "Benin",
    "Berces Tabaco", "Binalbagan", "Binangonan", "Bluewave", "Bocaue 2", "Bombon Tabaco",
    "Boracay 1", "Buenavista 1", "Buenavista 2", "Bulan", "Burgos", "Butuan", "Buug",
    "Calabanga", "Calamagui", "Calatrava", "Calumpang", "Camacal", "Camp Tinio", "Canaynay",
    "Cannery", "Canonade", "Capas", "Carig Sur", "Carriedo", "Catanauan", "Cauayan",
    "Cavite St.", "Chestnut New", "Citrus", "City Hall", "Cm Danao", "Cm Sta. Rosa", "Cogeo",
    "Colt", "Commonwealth 2", "Daet", "Davao", "Del Monte", "Del Remedio", "Dinalupihan",
    "Diplahan", "Dumalinao", "Dumangas", "Einthoven", "Evacom", "Fatima Joyas", "Gen. Luis",
    "Gen. T", "Gen. Tinio", "Genmar", "Goa", "Gonzaga", "Graceville", "Guadalupe", "Guimba",
    "Guimbal", "Gumaca", "Handumanan", "Head Office", "Herbosa", "Hinobaan", "Ice Monster",
    "Igbaras", "Iligan", "Ilustre", "Imall", "Kabasalan", "Kaligayahan", "Kibawe", "Koronadal",
    "Krus na Ligas", "La Carlota", "La Salle", "La Trinidad", "Labo Cam Norte", "Laurel",
    "Letre", "Leveriza", "Leviste", "Lipa 1", "Lipa 3", "Lotus Mall", "Mabini Bohol",
    "Mabuhay 1", "Maharlika", "Makati Cinema Square", "Malanday", "Malaria", "Malay Aklan",
    "Malibay", "Mambusao", "Manila Times", "Marilao 1", "Marilao 3", "Miag-Ao", "Mulanay",
    "Nabua", "Nabunturan", "Nangka", "Narraque", "Nasugbu", "Ninoy Aquino", "Orani", "Pag-Asa",
    "Pagadian", "Palanca", "Panghulo", "Park Piazza", "Pateros", "Pedro Gil", "Peseta",
    "Phase 11", "Pontevedra", "Port Area", "Prosperidad", "Pusok", "Quirino Highway", "Retiro",
    "Rodriguez", "Rosario", "Roxas Isabela", "Saguin", "Sampaloc", "San Benito",
    "San Carlos Negros", "San Felipe", "San Fernando", "San Mateo", "San Pascual",
    "San Rafael", "San Roque", "Santiago", "Santiago 2", "Seaside", "Sigma", "Signal",
    "Sipalay", "Sjdm 2", "Solano", "Solis Manila", "Spark Mall", "Sta. Ana Cagayan",
    "Sta. Cruz Joyas", "Sta. Lucia", "Sta. Monica", "Sta. Rita", "Stateside", "Sto. Niño",
    "Sucat", "Sum-ag", "Sun Valley", "Surallah", "Tagum", "Talisay", "Tanay", "Tandag",
    "Tandang Sora", "Tayug", "Tayuman", "Tigbauan", "Tikling", "Tomas Mapua", "Toril New",
    "Tupi", "Ugong 2", "Ups 5", "Urdaneta", "Villa Sta. Barbara", "Vilsan", "Westaf",
    "Westbank", "Zapote Joyas", "Zapote Pcortez", "bocaue"
}
