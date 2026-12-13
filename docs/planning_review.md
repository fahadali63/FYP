# Planning review of the generator outputs (sheet rows 19, 29, 33, 36, 38, 54)

Reviewed 13 Dec 2026 on both sites, balanced mix, default entrances (Test Area west, Serene site
south). Land at the 25 lakh/kanal proxy. Sheets and reports: `docs/results/`.

| Site | Layout | Plots | Per kanal | Res % | Roads % | Parks % | Comm % | LDA checks | Score | Profit |
|---|---|---|---|---|---|---|---|---|---|---|
| Test Area | hierarchy | 144 | 0.53 | 22.6 | 35.5 | 24.3 | 3.2 | 14/14 | 51.8 | Rs -44.1 cr |
| Test Area | **spine** | **219** | 0.80 | 36.9 | 29.5 | 20.7 | 4.5 | 14/14 | **63.2** | **Rs 13.1 cr** |
| Test Area | loop | 183 | 0.67 | 27.7 | 36.9 | 25.2 | 3.1 | 14/14 | 52.3 | Rs -25.1 cr |
| Test Area | radial | 164 | 0.60 | 31.3 | 34.2 | 25.2 | 2.2 | 14/14 | 51.3 | Rs -21.9 cr |
| Test Area | cul-de-sac | 193 | 0.71 | 33.7 | 29.6 | 24.1 | 4.5 | 14/14 | 59.7 | Rs 3.9 cr |
| Serene site | hierarchy | 526 | 0.82 | 36.1 | 31.6 | 18.0 | 2.2 | 14/14 | 60.0 | Rs 6.4 cr |
| Serene site | **spine** | **714** | 1.12 | 45.7 | 28.2 | 15.2 | 0.6 | 14/14 | **78.8** | **Rs 59.4 cr** |
| Serene site | loop | 277 | 0.43 | 18.9 | 41.1 | 27.2 | 3.9 | 14/14 | 47.3 | Rs -120.8 cr |
| Serene site | radial | 484 | 0.76 | 35.3 | 30.5 | 22.3 | 2.7 | 14/14 | 56.3 | Rs 0.0 cr |
| Serene site | cul-de-sac | 571 | 0.89 | 40.6 | 28.9 | 20.3 | 0.6 | 14/14 | 63.7 | Rs 22.7 cr |

All 10 options pass the 14 LDA checks. Passing the rules is not the problem; land efficiency is.

## Issues, worst first

| # | Issue | Seen in | Why it matters | Fix (owner) |
|---|---|---|---|---|
| 1 | **Too much green.** Parks 15 to 27 % against a 7 % minimum. Most of it is leftover slivers on angled edges and round cul-de-sac bulbs, not usable parks. | All | Each extra 1 % on the Serene site is about 6.4 kanal, roughly 28 five marla plots, about Rs 4.3 cr | Leftover pieces over 1,500 sq ft become stretched plots (plot_size_flex rule) before turning green; cap parks at 12 % (Turab) |
| 2 | **Low plot yield.** Best 1.12 plots/kanal against the 2015+ LDA median of 1.57 | All | Profit and the thesis claim | Follows from #1; also try 30 ft streets for 8 M rows (Turab) |
| 3 | **Commercial far below quota** on the Serene site spine and cul-de-sac (0.6 % against up to 10 %). Commercial is the highest priced land (9.6 lakh/marla vs 6 lakh) | Serene | Biggest single profit lever: going to 5 % adds about 28 kanal of shops | Put shops on both sides of the 120 ft boulevard and along the spine for 700 ft each way (Turab) |
| 4 | **No flats check.** Rule 10 wants 10 % 3 to 5 marla plots plus 10 % flats. We only check the plots part | Checks | Approval risk | Add a flats site (apartment block) or a check note that the 20 % is met by plots, LDA to confirm (Turab adds check, Fahad confirms reading) |
| 5 | Hierarchy, loop and radial lose on narrow sites (Test Area). Civic centre eats the width | Test Area | Expected; the optimizer already ranks spine first | Keep all layouts, show ranking in the viva |
| 6 | Local streets that run into the boundary end without a turning space | Spine, loop | Dead ends without turning are poor practice | Add a 45 ft turning circle at street ends over 150 ft (Turab) |
| 7 | Cul-de-sac bulbs leave green wedges | Cul-de-sac | About 140 fewer plots than spine on the Serene site | Fit wedge plots round the bulb (FYP 2) |
| 8 | Small utility labels overlap on the sheet | Render | Readability in the viva | Smaller font or leader lines (Turab) |
| 9 | Profit is thin on the Test Area (Rs 13 cr) once land is costed at the proxy | Test Area | Real land price could flip it | Fahad gets the mauza rate; app shows sensitivity |

## App review (row 36)
- Streamlit app runs, both modes work (single option, compare options). Cul-de-sac is now in the
  layout list. Land box empty uses the proxy and says so.
- Ask for the viva: show the compare table sorted by score and by profit side by side.

## Final check before the demo (row 38)
- [x] 14/14 LDA checks on both sites, all layouts
- [x] DXF, PDF, CSV, PNG export for the best two layouts per site (`docs/results/`)
- [x] Premiums and land price sourced; cul-de-sac spec written
- [ ] Issues 1 and 3 fixed (they move the headline numbers)
- [ ] Rehearse with the backup video `docs/demo/FYP_demo_backup.mp4`
