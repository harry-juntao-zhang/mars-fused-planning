import re
R = {
"Abcouwer2021": "N. Abcouwer, S. Daftry, T. del Sesto, O. Toupet, M. Ono, S. Venkatraman, R. Lanka, J. Song, Y. Yue, Machine learning based path planning for improved rover navigation, in: 2021 IEEE Aerospace Conference, 2021, pp. 1–9. https://doi.org/10.1109/AERO50100.2021.9438337.",
"Alexandrov2023": "O. Alexandrov, et al., NeoGeographyToolkit/StereoPipeline: ASP 3.2.0 (Version 3.2.0), Zenodo, 2023. https://doi.org/10.5281/zenodo.7497488.",
"Azkarate2020": "M. Azkarate, L. Gerdes, L. Joudrier, C.J. Pérez-del-Pulgar, A GNC architecture for planetary rovers with autonomous navigation, in: 2020 IEEE International Conference on Robotics and Automation (ICRA), 2020, pp. 3003–3009. https://doi.org/10.1109/ICRA40945.2020.9197122.",
"Beyer2018": "R.A. Beyer, O. Alexandrov, S. McMichael, The Ames Stereo Pipeline: NASA's open source software for deriving and processing terrain data, Earth Space Sci. 5 (2018) 537–548. https://doi.org/10.1029/2018EA000409.",
"Chancan2025": "M. Chancán, A. Banerjee, G. Nikolakopoulos, Planetary terrain datasets and benchmarks for rover path planning, arXiv preprint arXiv:2512.21438, 2025. https://doi.org/10.48550/arXiv.2512.21438.",
"Chen2026": "Y. Chen, M. Ye, D. Qiu, F. Li, High-resolution accessibility and energy cost assessment of 31 priority permanently shadowed regions at the lunar south pole, Front. Astron. Space Sci. 13 (2026) 1764826. https://doi.org/10.3389/fspas.2026.1764826.",
"Dean2013": "D.J. Dean, Finding optimal travel routes with uncertain cost data, Trans. GIS 17 (2013) 159–181. https://doi.org/10.1111/j.1467-9671.2012.01360.x.",
"Devraj2026": "R. Devraj, N.J. Gollins, M. Isaji, K. Ho, A multi-scale path planning optimization for planetary rovers in uncertain terrain, in: ASCEND 2026, American Institute of Aeronautics and Astronautics, Washington, DC, 2026. https://doi.org/10.2514/6.2026-3018.",
"Fang2019": "E. Fang, P.M. Furlong, W. Whittaker, Belief space planning for reducing terrain relative localization uncertainty in noisy elevation maps, in: 2019 IEEE International Conference on Robotics and Automation (ICRA), 2019, pp. 4753–4759. https://doi.org/10.1109/ICRA.2019.8793255.",
"Feng2025": "Y. Feng, M. Xi, P. Li, L. Li, X. Xu, C. Xiao, R. Huang, X. Tong, Energy-efficient local path planning for lunar rovers using fuzzy dynamic window approach, Trans. GIS 29 (2025) e70118. https://doi.org/10.1111/tgis.70118.",
"Geromichalos2020": "D. Geromichalos, M. Azkarate, E. Tsardoulias, L. Gerdes, L. Petrou, C. Pérez-del-Pulgar, SLAM for autonomous planetary rovers with global localization, J. Field Robot. 37 (2020) 830–847. https://doi.org/10.1002/rob.21943.",
"Gonzalez2017": "R. González, P. Jayakumar, K. Iagnemma, Stochastic mobility prediction of ground vehicles over large spatial regions: a geostatistical approach, Auton. Robots 41 (2017) 311–331. https://doi.org/10.1007/s10514-015-9527-z.",
"Hedrick2020": "G. Hedrick, Terrain Aware Traverse Planning for Mars Rovers, PhD dissertation, West Virginia University, 2020. https://doi.org/10.33915/etd.7956.",
"Holm1979": "S. Holm, A simple sequentially rejective multiple test procedure, Scand. J. Stat. 6 (1979) 65–70.",
"Hu2025": "T. Hu, W. Guo, R. Liu, X. Xu, R. Qian, J. Chen, S. Yuan, L. Xie, Energy-constrained navigation for planetary rovers under hybrid RTG-solar power, arXiv preprint arXiv:2509.15062, 2025. https://doi.org/10.48550/arXiv.2509.15062.",
"HuL2026": "L. Hu, J. Wang, H. Zeng, Z. Ni, J. Wang, C. Liu, H. Sui, Satellite–UAV collaborative off-road traversability mapping and incremental updating for unmanned ground vehicles, Remote Sens. 18 (2026) 3045. https://doi.org/10.3390/rs18173045.",
"Hunter1997": "G.J. Hunter, M.F. Goodchild, Modeling the uncertainty of slope and aspect estimates derived from spatial databases, Geogr. Anal. 29 (1997) 35–49. https://doi.org/10.1111/j.1538-4632.1997.tb00944.x.",
"Inoue2022": "H. Inoue, S. Adachi, Planetary rover path planning method with robustness against digital elevation model's uncertainty, J. Jpn. Soc. Aeronaut. Space Sci. 70 (2022) 208–214 (in Japanese). https://doi.org/10.2322/jjsass.70.208.",
"Kirk2008": "R.L. Kirk, et al., Ultrahigh resolution topographic mapping of Mars with MRO HiRISE stereo images: meter-scale slopes of candidate Phoenix landing sites, J. Geophys. Res. Planets 113 (2008) E3. https://doi.org/10.1029/2007JE003000.",
"Kirk2021": "R.L. Kirk, D.P. Mayer, R.L. Fergason, B.L. Redding, D.M. Galuszka, T.M. Hare, K. Gwinner, Evaluating stereo digital terrain model quality at Mars rover landing sites with HRSC, CTX, and HiRISE images, Remote Sens. 13 (2021) 3511. https://doi.org/10.3390/rs13173511.",
"Lamarre2026": "O. Lamarre, J. Kelly, Risk-averse traversal of graphs with stochastic and correlated edge costs for safe global planetary mobility, Auton. Robots 50 (2026) 15. https://doi.org/10.1007/s10514-025-10240-5.",
"Laura2021": "[dataset] J.R. Laura, L.A. Adoram-Kershner, D.P. Mayer, B.H. Wheeler, K.H. Bauck, R.L. Fergason, A Mars Reconnaissance Orbiter Context Camera (CTX) orthoimage made with Ames Stereo Pipeline-derived digital terrain models, U.S. Geological Survey data release, 2021. https://doi.org/10.5066/P9JKVWR3.",
"Lewis2021": "J. Lewis, Probabilistic modelling for incorporating uncertainty in least cost path results: a postdictive Roman road case study, J. Archaeol. Method Theory 28 (2021) 911–924. https://doi.org/10.1007/s10816-021-09522-w.",
"Lu2014": "D.V. Lu, D. Hershberger, W.D. Smart, Layered costmaps for context-sensitive navigation, in: 2014 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), 2014, pp. 709–715. https://doi.org/10.1109/IROS.2014.6942636.",
"LuS2026": "S. Lu, R. Xu, Z. Li, B. Wang, S. Zhu, A. Gao, B. Pan, Z. Zhao, HIA-APF: a hierarchical based path planning method for lunar rovers on a partially observable surface, Robot. Auton. Syst. 199 (2026) 105388. https://doi.org/10.1016/j.robot.2026.105388.",
"Malin2007": "M.C. Malin, et al., Context Camera investigation on board the Mars Reconnaissance Orbiter, J. Geophys. Res. Planets 112 (2007) E5. https://doi.org/10.1029/2006JE002808.",
"McEwen2007": "A.S. McEwen, et al., Mars Reconnaissance Orbiter's High Resolution Imaging Science Experiment (HiRISE), J. Geophys. Res. Planets 112 (2007) E5. https://doi.org/10.1029/2005JE002605.",
"Millot2023": "C. Millot, C. Quantin-Nataf, C. Leyrat, V. Lherm, M. Volat, Assessing slope uncertainties of martian digital elevation models from numerical propagation of errors on synthetic geological surfaces, Icarus 391 (2023) 115341. https://doi.org/10.1016/j.icarus.2022.115341.",
"Moore2023": "C. Moore, S. Mitra, N. Pillai, M. Moore, S. Mittal, C. Bethel, J. Chen, URA*: uncertainty-aware path planning using image-based aerial-to-ground traversability estimation for off-road environments, arXiv preprint arXiv:2309.08814, 2023. https://doi.org/10.48550/arXiv.2309.08814.",
"Munoz2023": "P. Muñoz, P. Bellutta, M.D. R-Moreno, Proposing new path-planning metrics for operating rovers on Mars, Sci. Rep. 13 (2023) 22256. https://doi.org/10.1038/s41598-023-49144-8.",
"Ono2020": "M. Ono, et al., MAARS: machine learning-based analytics for automated rover systems, in: 2020 IEEE Aerospace Conference, 2020, pp. 1–17. https://doi.org/10.1109/AERO47225.2020.9172271.",
"Page1963": "E.B. Page, Ordered hypotheses for multiple treatments: a significance test for linear ranks, J. Am. Stat. Assoc. 58 (1963) 216–230. https://doi.org/10.1080/01621459.1963.10500843.",
"Sakayori2021": "G. Sakayori, G. Ishigami, Energy-aware trajectory planning for planetary rovers, Adv. Robot. 35 (2021) 1302–1316. https://doi.org/10.1080/01691864.2021.1959396.",
"Santra2024": "S. Santra, K. Uno, G. Kudo, K. Yoshida, Risk-aware coverage path planning for lunar micro-rovers leveraging global and local environmental data, in: 2024 International Conference on Space Robotics (iSpaRo), 2024, pp. 42–47. https://doi.org/10.1109/iSpaRo60631.2024.10687663.",
"Silver2006": "D. Silver, B. Sofman, N. Vandapel, J.A. Bagnell, A. Stentz, Experimental analysis of overhead data processing to support long range navigation, in: 2006 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), 2006, pp. 2443–2450. https://doi.org/10.1109/IROS.2006.281686.",
"Singh2026": "D. Singh, I.N. Suleiman, P. Mitten, G. Cutler, V. Prado da Fonseca, M. Hamilton, Terrain-aware local path planning with global DEM data integration for autonomous UGV navigation, arXiv preprint arXiv:2608.17038, 2026. https://doi.org/10.48550/arXiv.2608.17038.",
"Urmson2005": "C. Urmson, Navigation Regimes for Off-Road Autonomy, PhD thesis, Tech. Rep. CMU-RI-TR-05-23, Robotics Institute, Carnegie Mellon University, Pittsburgh, PA, 2005.",
"Visca2021": "M. Visca, A. Bouton, R. Powell, Y. Gao, S. Fallah, Conv1D energy-aware path planner for mobile robots in unstructured environments, in: 2021 IEEE International Conference on Robotics and Automation (ICRA), 2021, pp. 2279–2285. https://doi.org/10.1109/ICRA48506.2021.9560771.",
"Wilcoxon1945": "F. Wilcoxon, Individual comparisons by ranking methods, Biom. Bull. 1 (1945) 80–83. https://doi.org/10.2307/3001968.",
"Zhang2026": "[dataset] J. Zhang, Terrain crops and co-registered CTX priors for \"Consistent map fusion for energy-aware Mars rover planning\", Zenodo, 2026. https://doi.org/10.5281/zenodo.24801843.",
}
s = open("manuscript_v3_src.md").read()
order = []
def sub(m):
    keys = [k.strip() for k in m.group(1).split(",")]
    nums = []
    for k in keys:
        assert k in R, k
        if k not in order: order.append(k)
        nums.append(order.index(k) + 1)
    nums.sort()
    # compress ranges
    out=[]; i=0
    while i < len(nums):
        j=i
        while j+1 < len(nums) and nums[j+1]==nums[j]+1: j+=1
        out.append(f"{nums[i]}–{nums[j]}" if j-i>=2 else (",".join(map(str,nums[i:j+1]))))
        i=j+1
    return "[" + ",".join(out) + "]"
body = re.sub(r"\{([A-Z][A-Za-z]*\d{4}(?:,[A-Z][A-Za-z]*\d{4})*)\}", sub, s)
unused = [k for k in R if k not in order]
print("refs", len(order), "unused", unused)
refs = "\n".join(f"{i+1}. {R[k]}" for i, k in enumerate(order))
cap_i = body.index("## Figure captions")
body = body[:cap_i] + "## References\n\n" + refs + "\n\n" + body[cap_i:]
open("manuscript_v3.md", "w").write(body)
import collections; print(len(body.split()),'words')
