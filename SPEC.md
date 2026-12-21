# Goal
Local web page showing a live map .
# Acceptance criteria
- Overlay a live map onto the existing CTA map, with a flashing dot at each train station if the train is there, each flashing dot should correspond to that lines color - inspiration for the map should be found in ./artifacts/cta_map.png
- if there is a stoppage, or a train blocked, it should show it on the map, and make it known if it is a complete blockage, or just that station, come up with an idea and discuss with the manager.
- Refreshes every 30 seconds and shows when data was last updated, in a small, translucent font in the lower right corner
- Clear message if CTA is down, slow, or returns an error
- Server logs errors (without the key) and has a /health endpoint
- Tests cover parsing and error cases; README explains setup
- core builds for thumbv7em-none-eabihf; app holds no parsing logic
# Out of scope
Accounts, deployment, buses
