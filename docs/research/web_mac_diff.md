# W4 · Website and Mac comparison

Baseline web revision `24fb6e3d`. The reference is the 12 December 2026 set of 14 Mac images, including a 1120 × 740 window captured at 2×. Values are in points on Mac and CSS pixels on the web. In the tables, Web means the starting implementation. Yes means the web code now implements the reported change. No flags a remaining difference.

Compared `MacForecastWindow.swift`, `MacSettings.swift`, the shared screens and theme, and the Weather, Consensus, Marine and Settings views used by the Mac target. Checked generated HTML with cached local forecast data. Chrome could not run here, so these are source and reference image comparisons. Pixel placement, font rasterisation, native controls and scrolling still need a browser check.

## Window and controls

| Screen | Element | Mac | Web | Fixed and why |
| :--- | :--- | :--- | :--- | :--- |
| All tabs | Window | Sky behind native title bar and window controls | Browser chrome and menu | No. The browser owns the window controls and needs a Settings entry point. |
| All tabs | Scrolling | Sidebar and switcher stay put, detail scrolls | Document scrolled with switcher | Yes. The viewport holds the shell and the detail has its own scroll area. |
| All tabs | Redraw | Disclosures leave the reader in place | Replacing markup reset inner scroll positions | Yes. Restore the current view's vertical and horizontal offsets on redraw. |
| All tabs | Canvas | 248 sidebar plus 10 leading, content insets 8 top, 16 sides, 24 bottom | 268 total sidebar, main insets 12, 18, 28, 8 | Yes. Detail starts at x258 and cards at x274 at the reference size. |
| All tabs | Column break | Detail at least 820, maximum page widths 1100 and 640 | Different 1040, 860 and 820 viewport rules, single 1100 cap | Yes. Switch together at 1078 including sidebar and centre each width. |
| All tabs | Small screens | Mac window minimum width 760 | Drawer through 860 | Yes. Keep the sidebar from 760 up and use the web drawer below the Mac minimum. |
| All tabs | Living sky | 390 drawing repeated from the left, maximum scale 1.6, one sun or moon | Fixed three repeats cropped to fill | Yes. Compute the repeat count from viewport width and redraw on resize. |
| All tabs | Card surface | Navy glass, 28 corners, inset stroke, shadow offset 10 | Blur 18 and a border consuming space | Yes. Use sky-dependent opacity, inset stroke and shadow without card blur. |
| All tabs | Inner tiles | White at 5% over glass | Dark navy with extra borders | Yes. Scope the frost colour to cards and keep dark sidebar controls. |
| All tabs | Typography | Inter proportional labels and links, aligned digits where needed | Tabular figures inherited across all text | Yes. Scope numeric variants to readings and tables, inherit line height on controls. |
| All tabs | Icons | System symbols with per-view sizes | Original inline SVGs, some with competing stroke widths | No. Corrected weights, slots and silhouettes, keeping the licensed web artwork. |
| All tabs | Beta and info | Pale 20-high Beta with dark 11 bold text, compact info symbol | Dark outlined badge, 30 info slot | Yes. Restyled both and made forecast Beta open its explanation. |
| Sidebar | Placement | 10 leading, 46 top, 10 bottom, stack gap 12 | 10 all round, gap 10 | Yes. Reserve the Mac title bar inset. |
| Sidebar | Branding | Mark 38, 16 extra bold title and two-line 11.5 tagline | Tagline could run across one line | Yes. Constrain the tagline and restore the header spacing. |
| Sidebar | Place rows | 15 text, 2 vertical gap, save by context menu | 14.5 text, visible stars | Yes. Match row metrics and reveal save actions on hover, focus or touch. |
| Sidebar | Location | Follow me beside 44 × 20 switch, default location note | Far-edge 32 × 18 switch, empty note | Yes. Group the switch with its label and show the default note when idle. |
| Switcher | Position | Centred in detail at y10, 38 high, 6 below | Menu participated in centring, y12, 10 below | Yes. Position menu independently and retain the white 30-high selected tab. |

## Weather

| Screen | Element | Mac | Web | Fixed and why |
| :--- | :--- | :--- | :--- | :--- |
| Weather | Place and clock | 34 extra bold and 14 semibold, compact 24 without clock | 32 and 13.5 with time across sizes | Yes. Apply the large treatment only in wide Weather. |
| Weather | Searched place | Info control for the local record | Extra explanation below the clock | Yes. Keep the accessible info button and its explanation. |
| Weather | Clock values | Reference reads 10:51 PM | Offline Node preview at 05:51 UTC reads 9:51 PM | No. The runtime supplies local time zone rules. No offset or forecast value was forced to match a capture. |
| Weather | Hero geometry | Reading 400, gap 18, grid beginning at x708 | Reading capped at 390 | Yes. Use the wide grid and 16 card inset. |
| Weather | Landscape | Two blue ridges spanning the card behind the reading and tiles | Missing | Yes. Reproduce the 390 × 90 drawing at y150 in the observed and model cards. |
| Weather | Temperature | 108 with tracking −4.4 and unit 34, compact 84 and 28 | 96 and 32, compact 76 and 32 | Yes. Restore the type scale, unit offset and compact arrangement. |
| Weather | Condition | 64 symbol, 19 word, gap 6, compact symbol 72 | 64 symbol, 18 word, gap 4 | Yes. Resize the cloudy drawing, labels and stack. |
| Weather | Feels like and chips | 17 wide or 15 compact, close to the reading | 16 with larger stack spacing | Yes. Tighten the reading stack and align weather chips with the details. |
| Weather | High and low | 14 bold, 2 between rows, tinted arrows | Wider gaps and different arrow weights | Yes. Set the compact row spacing and contrasting arrows. |
| Weather | Summary | Bottom aligned, 15 semibold, inset 14, black at 30% | 14.5, vertical inset 13, black at 28% | Yes. Match the summary panel and leading symbol. |
| Weather | Tile grid | Three across, gap 8, centred content, More in compact mode | Left aligned with borders, collapsed at 860 | Yes. Use two compact rows, More below the wide break and two columns on phones. |
| Weather | Last hour | 22 tinted circle, 11.5 heading and note, value up to 20 | 12 labels, 17 value | Yes. Centre the amount and note and allow unit text to scale. |
| Weather | Wind | Compass 42 above speed and gusts | Compass 48 with different stack spacing | Yes. Resize the dial and cardinal labels, preserving calm and direction. |
| Weather | Sun | 30-high arc, dim endpoint at night, 14 times | Missing night marker and 12.5 times | Yes. Show the horizon, endpoint and two labelled time rows. |
| Weather | Humidity | 9 gradient and marker above value | 6 bar below value | Yes. Reorder the bar and clamp the dot within its track. |
| Weather | Pressure | 60 × 30 semicircle spanning 98 to 104 kPa, gradient and red curved trend | 240 degree scale spanning 97 to 105, plain chevron | Yes. Redraw the gauge against the Mac display scale and retain the measured pressure. |
| Weather | Moon | Phase graphic beside phase name, illumination below | Stacked graphic and labels | Yes. Use the outlined moon and two-column phase layout. |
| Weather | Paired cards | 16 between cards, 16 top, 12 sides, 14 bottom, matching heights | 14 gap and uniform 16 padding | Yes. Stretch the pair and span a lone card across the row. |
| Next 24 hours | Dayparts | Four stretching windows, room for fog and strength | Fixed internal bands with unequal bottom spacing | Yes. Align the windows, fog slots, badges and credit within the shared height. |
| Next 24 hours | Temperature trace | 17 pill and dotted 2,4 line with a shallower range | 16 pill, 2,5 line and deeper range | Yes. Match the pill, endpoints and line spacing. |
| Next 24 hours | Precipitation | Seeded rain, snow and water marks | Sparse window decoration | No. SVG streaks, flakes and ripples approximate the native drawing. Dry stays text only. |
| Hour by hour | Strip | 56 wide, 6 gaps, 30 glyph, 36 badge with 30 ring | 58 wide, 28 glyph and 34 badge | Yes. Align the strip, date dividers, ribbon and agreement centres. |
| 14-day forecast | Card header | 16, 12, 8 insets, 44 heading row, freshness above sky label | Uniform padding and different title spacing | Yes. Match the header grouping and align both halves. |
| 14-day forecast | Share | Native share-image action | No share flow | No. The website lacks the Mac image exporter and share sheet. No inactive button was added. |
| 14-day forecast | Rows | Straight dividers within 62 pitch, 44 date, gap 5 | Separate divider, rounded rows, 48 date, gap 8 | Yes. Restore the row pitch and align date, weather, chance and temperatures. |
| 14-day forecast | High, low and Certainty | 14.5 temperatures with gap 2, 44 badge, 41 ring, 12 text | Dimmer low, 38 badge, 36 ring, 10.5 text | Yes. Restore the weight, contrast and ring stroke. |
| Weather | Footer | Only a centred 44-high linked source pill | Pill with 10 × 16 padding, licence list and town sign-off | Yes. Keep the two destinations and put statements in Data and credits only. |
| Weather and Consensus | Provider | Visible space in “via Open-Meteo.com” and ordinary hyphen | Space lost at flex item boundary, widened punctuation | Yes. Keep the space in one inline text run with the link and use proportional Inter with normal tracking. |
| Consensus and Marine | Sign-off | 40 × 13 mountain beside Weather Consensus | Town sign-off | Yes. Restore the brand line and reserve the town wording for About. |

## Consensus and Marine

| Screen | Element | Mac | Web | Fixed and why |
| :--- | :--- | :--- | :--- | :--- |
| Consensus | Layout and place | 20 column gap, 14 stack gap, compact 24 title and 20 pin | 16 column gap and large place style with 22 pin | Yes. Apply the compact title and common detail break. |
| Consensus | Introduction | 20 × 18 padding, 14 gap, 12.5 kicker, 14.5 copy, 96 diagram | 16 padding, 12 gap, 11.5 kicker and 14 copy | Yes. Match the hierarchy and diagram size. |
| Consensus | Gather and homework | 18 × 16 padding, 30 number, 18 title, 14 body, inset model chips | Generic card padding, different step and chip spacing | Yes. Match the numbered sections and source groups. |
| Consensus | Track record | 44 selectors, 104 name, 34 value, 58 weight | 38 selectors, 108, 36 and 56 columns | Yes. Align the controls, bars and numbers. |
| Consensus | Habits | 64 shift label and 13 note | 58 label and smaller note | Yes. Match the label space and correction note. |
| Consensus | Weight and Certainty | 14 labels, 6 spacing and flexible example dots | 8 spacing and fixed dots | Yes. Align the facts and distribute the examples across the card. |
| Consensus | Tested results | Navy comparison tiles with compact date punctuation | Different tile shade and missing weekday comma | Yes. Match tile treatment and short date format. |
| Marine | Header and columns | Compact title, 20 gap, 14 stack spacing | Large shared title and 16 gap | Yes. Apply the compact place style and common column rule. |
| Marine | Right now | Frosted cells, 58 compass and aligned readings | Dark cells with different dial and value spacing | Yes. Match the buoy card, units, strength pills and notes. |
| Marine | ECCC forecast | 13 lead, 15 body and close heading groups | Looser headings and smaller body | Yes. Match bulletin typography and the extended forecast control. |
| Marine | Next hours and trip | 377 plot width at default size, 12 knot, 10 scale and 11 time labels | 460 view box, 11, 9.5 and 10 labels, repeated gradient ID | Yes. Size the plot for the reference and give each fill a distinct ID. |
| Marine | Chart resizing | Fixed 196 height, 44 time labels with 6 clearance | SVG scaled with available width | Yes. Measure each card and reflow the labels on resize while preserving the plot height. |
| Marine | Next days | 10 vertical padding and baseline-aligned ranges | Same padding with different range alignment | Yes. Keep the row insets and align the ranges and units. |
| Marine | Trip controls | Mac date and time pickers | Browser date and time inputs | No. Reduced the padding and constrained the fields. The browser draws the pickers. |
| Marine | Tides and fishing | Light action capsule, compact selectors and frosted readings | Different control heights and interior colours | Yes. Match the visible controls and preserve the existing official links and estimates. |

## Settings

| Screen | Element | Mac | Web | Fixed and why |
| :--- | :--- | :--- | :--- | :--- |
| Settings | Window | Separate sky window, captures 900 × 592 and 900 × 648 | Solid modal capped at 860 and 86vh with Done footer | Yes. Give the dialog its own sky, captured sizes, scrolling body and viewport limits. |
| Settings | Navigation | Native title bar and back control | Web close control and labelled Back button | No. Match the 32 and 88 header areas and centred chevron, keeping browser close and Escape. |
| Settings | Columns | Break at window width 680, gap 20, narrow cap 600 | Break at viewport 820 and gap 14 | Yes. Use a container query on the Settings window. |
| Settings | Cards | Navy 28 corners, 14 top and sides, 6 bottom, 12.5 heading | Uniform inset 14 with extra row spacing | Yes. Match section surfaces, insets and dividers. |
| Settings | Rows | 34 chips, 60 minimum, 16 title and 13 subtitle | 54 minimum, 15.5 and 12.5 text | Yes. Restore the row hierarchy and heights. |
| Settings | Places | Selected place, check status and Place search and location Beta switch | Missing | Yes. Open the weather view and persist the switch locally. Off hides the controls and stops Follow me. |
| Settings | Units and Living sky | 44 unit buttons and 72 sky row | 38 buttons and shorter row | Yes. Match selector size and switch proportions. |
| Settings | Notifications | No release card | Two unavailable notification rows | Yes. Remove the extra rows from the release layout. |
| Settings | Version and privacy | Native version and on-this-Mac wording | Browser version and longer storage subtitle | No. Use Web and “Your places stay in this browser” for the actual platform. |
| How Consensus works | Destination and mark | Opens Consensus, three coloured discs | Same destination, rings icon | Yes. Use the three-disc chip and the updated Consensus screen. |
| Sources | Destination and row | Opens Consensus with model count and normal in the Settings row | Same destination in a shorter row | Yes. Keep the shared destination and match row height, typography and chip. |
| Questions and answers | Search and answers | 17 questions, 48 minimum row, 16 question, 15 answer, 44 links | Same count with different row and link metrics | Yes. Match disclosure layout and adapt device, search, widget and warning instructions to the web. |
| About | Hero | 120 mark over glow and two ridges, 28 title, 17 and 13 supporting type | 112 mark and no full hero landscape | Yes. Add the ridge paths, glow and matching type. |
| About | Steps and promises | 18 headings, 15 promise text, 60 tiles, 40 × 13 mountain | 56 tiles and smaller illustration | Yes. Match the groups and keep “Made in Kitimat, BC” here. |
| Data and credits | Statements | Four Kitimat statements with corresponding licence links | Published statements also duplicated below Weather | Yes. Show every supplied statement here in order, without adding unrelated statements to other places. |
| Data and credits | Attribution text | 15 body, 44 links, standard hyphen | 14.5 body, 36 links and nonbreaking hyphen in BY-SA | Yes. Restore typography and normalise Open-Meteo in incoming statements. |
| Data and credits | Icon credit | Native system artwork | MIT web SVG credit | No. Keep the required web attribution. |
| Acknowledgements | Links and licence | Section cards, 44 links and single-column licence text | Smaller links and unconstrained text area | Yes. Apply shared typography and centre the 13 Inter licence within 600. |
| Privacy policy | Content and grouping | Native storage, location and services in two columns | Web storage wording omitted cached areas and Follow me | No. Match card layout and explain browser storage, search, location and hosting accurately. |

## W4 round 2

- Weather Moon now draws a 30 px dark disc with a pale yellow lit area. The fraction controls its width and waxing puts it on the right. The Mac uses a fixed symbol for each phase.
- Next 24 hours rain now has a level bright edge, a highlight 4 px below, and faint staggered 18 px waves over the daypart depth gradient. Shallow fills omit lines that would touch the bottom.
- Marine now centres a bold 20 px lowercase i in the existing 44 px round glass button. Other information buttons keep their rings.
- External links now share a plain up-right arrow in Marine, Data and credits, About and other views that use the same icon.
