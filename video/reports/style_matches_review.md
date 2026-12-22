# Style match review (Stage B gate)

Threshold: similarity >= 0.55 (similarity = 1/(1+distance), distance = RMS z-score gap within weight class, equal weights). Ranking uses similarity x 0.5^(years since fight / 3.0). The matched fight is the past opponent whose style (as of when they met) is closest to the upcoming opponent (as of the event).

## UFC 335: Oliveira vs. Lopes (2026-12-12)

### Bout 1: Charles Oliveira vs Diego Lopes (BMF)

**Charles Oliveira** (faces Diego Lopes)
- Last 3: 2025-06 vs Ilia Topuria; 2025-10 vs Mateusz Gamrot; 2026-03 vs Max Holloway
- Style match: Michael Chandler (2024-11), similarity 0.57, recency-adjusted 0.35
- Why: closest on ground_sh, dist_sh, clinch_sh; biggest gap height_cm (1.5 sd); stance Orthodox vs Orthodox. closest of 14 past opponents passing threshold 0.55

**Diego Lopes** (faces Charles Oliveira)
- Last 3: 2025-09 vs Jean Silva; 2026-01 vs Alexander Volkanovski; 2026-06 vs Steve Garcia
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

### Bout 2: Alex Pereira vs Sergei Pavlovich (Heavyweight)

**Alex Pereira** (faces Sergei Pavlovich)
- Last 3: 2025-03 vs Magomed Ankalaev; 2025-10 vs Magomed Ankalaev; 2026-06 vs Ciryl Gane
- Style match: Jiri Prochazka (2024-06), similarity 0.66, recency-adjusted 0.37
- Why: closest on height_cm, head_sh, clinch_sh; biggest gap reach_cm (1.4 sd); stance Southpaw vs Orthodox. closest of 3 past opponents passing threshold 0.55

**Sergei Pavlovich** (faces Alex Pereira)
- Last 3: 2025-02 vs Jairzinho Rozenstruik; 2025-08 vs Waldo Cortes Acosta; 2026-05 vs Tallison Teixeira
- Style match: Alexander Volkov (2024-06), similarity 0.62, recency-adjusted 0.35
- Why: closest on ground_sh, clinch_sh, dist_sh; biggest gap height_cm (1.3 sd); stance Orthodox vs Orthodox. closest of 6 past opponents passing threshold 0.55

### Bout 3: Charles Johnson vs Brandon Moreno (Flyweight)

**Charles Johnson** (faces Brandon Moreno)
- Last 3: 2026-03 vs Bruno Silva; 2026-06 vs Asu Almabayev; 2026-08 vs Eduardo Chapolin
- Style match: Lone'er Kavanagh (2025-08), similarity 0.56, recency-adjusted 0.42
- Why: closest on clinch_sh, td_a_15, ctrl_15; biggest gap reach_cm (1.3 sd); stance Orthodox vs Orthodox. closest of 4 past opponents passing threshold 0.55

**Brandon Moreno** (faces Charles Johnson)
- Last 3: 2025-12 vs Tatsuro Taira; 2026-02 vs Lone'er Kavanagh; 2026-09 vs Joseph Morales
- Style match: Steve Erceg (2025-03), similarity 0.61, recency-adjusted 0.41
- Why: closest on clinch_sh, dist_sh, ground_sh; biggest gap head_sh (1.3 sd); stance Switch vs Orthodox. closest of 2 past opponents passing threshold 0.55

### Bout 4: King Green vs Jared Gordon (Catch Weight)

**King Green** (faces Jared Gordon)
- Last 3: 2026-05 vs Jeremy Stephens; 2026-07 vs Terrance McKinney; 2026-10 vs Esteban Ribovics
- Style match: Jared Gordon (2023-04), similarity 0.86, recency-adjusted 0.37
- Why: closest on height_cm, clinch_sh, reach_cm; biggest gap ground_sh (0.3 sd); stance Orthodox vs Orthodox. closest of 9 past opponents passing threshold 0.55

**Jared Gordon** (faces King Green)
- Last 3: 2025-09 vs Rafa Garcia; 2026-05 vs Jim Miller; 2026-11 vs Melquizael Costa
- Style match: King Green (2023-04), similarity 0.92, recency-adjusted 0.40
- Why: closest on height_cm, leg_sh, head_sh; biggest gap ground_sh (0.2 sd); stance Orthodox vs Orthodox. closest of 8 past opponents passing threshold 0.55

### Bout 5: Damian Pinas vs Chris Ewert (Light Heavyweight)

**Damian Pinas** (faces Chris Ewert)
- Last 3: 2026-02 vs Wes Schultz; 2026-07 vs Cesar Almeida; 2026-10 vs Andrey Pulyaev
- Style match: none (faced_similar_style = false). upcoming opponent has too few earlier UFC fights to describe

**Chris Ewert** (faces Damian Pinas)
- Last 0: none
- Style match: none (faced_similar_style = false). no earlier opponents outside the last fights could be described

## UFC Fight Night: Adesanya vs. Kopylov (2026-12-05)

### Bout 1: Israel Adesanya vs Roman Kopylov (Middleweight)

**Israel Adesanya** (faces Roman Kopylov)
- Last 3: 2024-08 vs Dricus Du Plessis; 2025-02 vs Nassourdine Imavov; 2026-03 vs Joe Pyfer
- Style match: Sean Strickland (2023-09), similarity 0.57, recency-adjusted 0.27
- Why: closest on ground_sh, clinch_sh, dist_sh; biggest gap sig_a_pm (1.8 sd); stance Southpaw vs Orthodox. closest of 11 past opponents passing threshold 0.55

**Roman Kopylov** (faces Israel Adesanya)
- Last 3: 2025-11 vs Gregory Rodrigues; 2026-05 vs Marco Tulio; 2026-10 vs Ateba Gautier
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

### Bout 2: Ian Machado Garry vs Yaroslav Amosov (Welterweight)

**Ian Machado Garry** (faces Yaroslav Amosov)
- Last 3: 2025-04 vs Carlos Prates; 2025-11 vs Belal Muhammad; 2026-08 vs Islam Makhachev
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

**Yaroslav Amosov** (faces Ian Machado Garry)
- Last 2: 2025-12 vs Neil Magny; 2026-05 vs Joel Alvarez
- Style match: none (faced_similar_style = false). no earlier opponents outside the last fights could be described

### Bout 3: Gabriel Santos vs Luke Riley (Featherweight)

**Gabriel Santos** (faces Luke Riley)
- Last 3: 2023-06 vs David Onama; 2024-09 vs Yizha; 2025-02 vs Jack Jenkins
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

**Luke Riley** (faces Gabriel Santos)
- Last 3: 2025-11 vs Bogdan Grad; 2026-03 vs Michael Aswell Jr.; 2026-07 vs Kai Kamaka III
- Style match: none (faced_similar_style = false). no earlier opponents outside the last fights could be described

### Bout 4: Islam Dulatov vs Levan Chokheli (Welterweight)

**Islam Dulatov** (faces Levan Chokheli)
- Last 1: 2025-07 vs Adam Fugitt
- Style match: none (faced_similar_style = false). upcoming opponent has too few earlier UFC fights to describe

**Levan Chokheli** (faces Islam Dulatov)
- Last 1: 2026-06 vs Leon Shahbazyan
- Style match: none (faced_similar_style = false). upcoming opponent has too few earlier UFC fights to describe

### Bout 5: Akbar Abdullaev vs Mairon Santos (Lightweight)

**Akbar Abdullaev** (faces Mairon Santos)
- Last 0: none
- Style match: none (faced_similar_style = false). no earlier opponents outside the last fights could be described

**Mairon Santos** (faces Akbar Abdullaev)
- Last 3: 2025-03 vs Francis Marshall; 2025-05 vs Sodiq Yusuff; 2025-12 vs Muhammad Naimov
- Style match: none (faced_similar_style = false). upcoming opponent has too few earlier UFC fights to describe

## UFC Fight Night: Prochazka vs. Stirling (2026-11-21)

### Bout 1: Navajo Stirling vs Jiri Prochazka (Light Heavyweight)

**Navajo Stirling** (faces Jiri Prochazka)
- Last 3: 2026-03 vs Bruno Lopes; 2026-06 vs Ion Cutelaba; 2026-08 vs Jan Blachowicz
- Style match: Rodolfo Bellato (2025-09), similarity 0.56, recency-adjusted 0.43
- Why: closest on height_cm, clinch_sh, sig_a_pm; biggest gap reach_cm (2.0 sd); stance Orthodox vs Orthodox. closest of 1 past opponents passing threshold 0.55

**Jiri Prochazka** (faces Navajo Stirling)
- Last 3: 2025-01 vs Jamahal Hill; 2025-10 vs Khalil Rountree Jr.; 2026-04 vs Carlos Ulberg
- Style match: Alex Pereira (2024-06), similarity 0.62, recency-adjusted 0.35
- Why: closest on body_sh, reach_cm, height_cm; biggest gap sig_a_pm (1.2 sd); stance Orthodox vs Orthodox. closest of 5 past opponents passing threshold 0.55

### Bout 2: Aljamain Sterling vs Kevin Vallejos (Featherweight)

**Aljamain Sterling** (faces Kevin Vallejos)
- Last 3: 2024-12 vs Movsar Evloev; 2025-08 vs Brian Ortega; 2026-04 vs Youssef Zalal
- Style match: Petr Yan (2022-04), similarity 0.79, recency-adjusted 0.27
- Why: closest on sig_a_pm, height_cm, ctrl_15; biggest gap ground_sh (0.5 sd); stance Switch vs Switch. closest of 12 past opponents passing threshold 0.55

**Kevin Vallejos** (faces Aljamain Sterling)
- Last 3: 2025-08 vs Danny Silva; 2025-12 vs Giga Chikadze; 2026-03 vs Josh Emmett
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

### Bout 3: Dan Hooker vs Brian Ortega (Lightweight)

**Dan Hooker** (faces Brian Ortega)
- Last 3: 2025-11 vs Arman Tsarukyan; 2026-01 vs Benoit Saint Denis; 2026-09 vs Salahdine Parnasse
- Style match: Arnold Allen (2022-03), similarity 0.73, recency-adjusted 0.25
- Why: closest on dist_sh, height_cm, head_sh; biggest gap sig_a_pm (0.8 sd); stance Switch vs Southpaw. closest of 11 past opponents passing threshold 0.55

**Brian Ortega** (faces Dan Hooker)
- Last 3: 2024-02 vs Yair Rodriguez; 2024-09 vs Diego Lopes; 2025-08 vs Aljamain Sterling
- Style match: Yair Rodriguez (2022-07), similarity 0.62, recency-adjusted 0.23
- Why: closest on body_sh, dist_sh, clinch_sh; biggest gap reach_cm (1.7 sd); stance Switch vs Orthodox. closest of 2 past opponents passing threshold 0.55

### Bout 4: Kyoji Horiguchi vs Asu Almabayev (Flyweight)

**Kyoji Horiguchi** (faces Asu Almabayev)
- Last 3: 2025-11 vs Tagir Ulanbekov; 2026-02 vs Amir Albazi; 2026-06 vs Manel Kape
- Style match: Ali Bagautinov (2016-11), similarity 0.58, recency-adjusted 0.06
- Why: closest on ground_sh, height_cm, clinch_sh; biggest gap ctrl_15 (1.5 sd); stance Orthodox vs Orthodox. closest of 1 past opponents passing threshold 0.55

**Asu Almabayev** (faces Kyoji Horiguchi)
- Last 3: 2025-07 vs Jose Ochoa; 2025-11 vs Alex Perez; 2026-06 vs Charles Johnson
- Style match: none (faced_similar_style = false). no earlier opponent outside the last fights passes the similarity threshold

### Bout 5: Jared Cannonier vs Ikram Aliskerov (Middleweight)

**Jared Cannonier** (faces Ikram Aliskerov)
- Last 3: 2025-02 vs Gregory Rodrigues; 2025-08 vs Michael Page; 2026-07 vs Christian Leroy Duncan
- Style match: Caio Borralho (2024-08), similarity 0.65, recency-adjusted 0.39
- Why: closest on head_sh, clinch_sh, ctrl_15; biggest gap sig_a_pm (1.5 sd); stance Southpaw vs Southpaw. closest of 6 past opponents passing threshold 0.55

**Ikram Aliskerov** (faces Jared Cannonier)
- Last 3: 2025-04 vs Andre Muniz; 2025-10 vs JunYong Park; 2026-06 vs Brunno Ferreira
- Style match: Robert Whittaker (2024-06), similarity 0.61, recency-adjusted 0.35
- Why: closest on ground_sh, td_a_15, leg_sh; biggest gap reach_cm (1.6 sd); stance Switch vs Orthodox. closest of 3 past opponents passing threshold 0.55
