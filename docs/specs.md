# Planning specs for the generator (Fahad's CRP tasks)

Status: draft for FYP 1, written 13 Dec 2026. Every value says where it comes from. "Rule" means
LDA Private Housing Schemes Rules 2014 (amended 2017), which Fahad confirmed apply to the Test Area.
"Design default" means our choice where the rules are silent; change it here and in the JSON files.

## 1. Default plot set and plot mix (sheet rows 17, 44)

| Size | Plot (ft) | Area (sq ft) | Source |
|---|---|---|---|
| 5 marla | 25 x 45 | 1,125 | Serene, Nafeeshan, Central Park HS (plot_catalog.json) |
| 8 marla | 30 x 60 | 1,800 | Lahore market standard (Lake City, Park View) |
| 10 marla | 35 x 65 | 2,275 | Serene, FA Avenue studio |
| 1 kanal | 50 x 90 | 4,500 | Serene, Lake City, Park View |

- Largest plot 1 kanal by default. The Rule 10 cap is 2 kanal; 2 kanal plots sell slower in
  peri-urban schemes, so they are off unless the "upmarket" preset is picked.
- Plots stretch to fit odd geometry (plot_size_flex.json): class = largest nominal size not above
  the actual area, floor -5 %, no upper cap, priced by actual sq ft. Rule front to depth 1:1.5 to
  1:2.5 with up to 10 % odd sizes (LDA PHS Regulations 2021 draft, Reg 10(5)).
- Default mix by plot AREA: **5 M 30 %, 8 M 25 %, 10 M 25 %, 1 K 20 %** ("balanced").
  Why: Rule 10 needs at least 10 % of plots at 3 to 5 marla plus 10 % flats (20 % low income in
  total). Serene gives 5 marla about 45 % of plot count; 30 % of area gives about 45 to 50 % of
  count, which clears the rule with margin.
- Presets in the app: balanced, small plots (5 M 50 %), mid-market, upmarket (no 8 M, 1 K 50 %).

## 2. Road hierarchy (row 18)

| Level | Width | Rule / source | Where |
|---|---|---|---|
| Main boulevard | 80 ft (<500 K), 120 ft (500 to 1000 K) | Rule 10 major road by tier | Entrance to the roundabout or spine junction |
| Avenue / spine | 60 to 80 ft | Design default (LDA draft Reg 10(6): main road min 80 ft for large schemes) | Long axis of the site |
| Cross avenue, roundabout ring | 60 ft | Design default | Splits the scheme into sectors |
| Civic loop | 50 ft | Design default | Round the civic centre |
| Local streets | 30 ft (5 M), 35 ft (7 to 8 M), 40 ft (10 M to 1 K) | Rule 10: internal roads min 30 ft | Between plot rows |
| Cul-de-sac | 30 ft, max 400 ft, 45 ft radius turning circle | See section 4 | Residential closes only |
| Commercial parking | 30 ft strip | Rule 10(1)(b)(ix) | In front of every commercial row |
| Footpath (Radburn link) | 10 ft | Design default | Joins back to back closes |

Chamfers 5 x 5 ft on plots and 10 x 10 ft on corners of major roads (Rule 9(e)). Public building
sites need a 30 ft road up to 1 kanal, 40 ft above that (LDA draft Reg 10(6)).

## 3. Placement rules (row 24)

1. **Entrance:** on the access road side. Test Area entrance is the west side (Fahad).
2. **Commercial:** on the main boulevard first (both sides, 30 ft parking strip), then along the
   spine next to the roundabout. Never inside residential sectors.
3. **Civic centre:** at the end of the boulevard (roundabout or T junction): Jamia Mosque, central
   park, school; hospital and college when the tier needs more public building area. A masjid may
   have its park on the east side (LDA draft Reg 10(7)).
4. **Society office:** next to the entrance (visitors, security).
5. **Graveyard:** one compact parcel, no road through it, at the far end of the longest arm,
   facing a 30 ft road (20 kanal or less) or 40 ft (above 20 kanal) (draft Reg 10(8)).
6. **Utilities cluster** (grid station, disposal station, solid waste, tube well and overhead
   reservoir): at the far end, on the lowest ground and reachable by service trucks without
   crossing the civic centre. Tube well and reservoir sit next to a park but are not counted as
   open space (draft Reg 10(11)). Grid station only where the load needs it: above 10 to 20 MW a
   dedicated connection, above 20 MW a dedicated grid station of 12 kanal (GIS) or 20 kanal (AIS)
   (draft Reg 10(14)). Below that we keep a 2 to 4 kanal substation site.
7. **Neighbourhood parks and mosques:** one per sector, so every plot is within about 400 m
   (1,300 ft) of a park. Open space min 7 % (Rule 10); we target 8 to 12 %.
8. **Schools:** primary school per sector, higher secondary in the civic centre.
9. **Low income:** 3 to 5 marla plots spread through sectors, not in one corner.

## 4. Cul-de-sac spec (row 28)

The LDA rules (2014 and the 2021 draft regulations) have no cul-de-sac clause. Values below follow
published codes elsewhere and are design assumptions until an LDA planner confirms them
(data/culdesac_spec.json):

- Max length 400 ft from the mouth to the centre of the turning circle (Norfolk code 400 ft;
  Delaware DOT 500 to 1,000 ft; Hampstead 1906 Act 500 ft). Min 120 ft.
- Turning circle radius 45 ft (Delaware: 50 ft right of way, 38 ft paving).
- Street 30 ft (Rule 10 minimum). Max about 20 plots per close (Delaware guidance).
- Only off the spine or local streets, never off the main boulevard or roundabout, never for
  commercial, public buildings or the graveyard.
- Back to back closes are joined by a 10 ft footpath so people can walk through.
- Plots round the bulb are wedge shaped and fall under the 10 % odd-size allowance.

## 5. What is still Fahad's call
- Land price for the real site (proxy now: 25 lakh/kanal, Bedian Road median).
- Whether flats (10 % low income) go in the plan or are met by 3 to 5 marla plots alone.
- Whether an LDA planner accepts the 400 ft cul-de-sac limit.
