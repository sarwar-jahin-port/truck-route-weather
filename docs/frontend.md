# Frontend

React, TypeScript (strict), Vite, MapLibre GL and Three.js.

## Screen

The map fills the screen beside a panel, which holds the form, the recommendation, three route cards and the checkpoints of the selected route, in that order. The forecast slider sits along the bottom.

### On a phone

The map fills the screen, as in a navigation app, and everything else floats on it:

| Part | Purpose |
| --- | --- |
| Trip bar at the top | Shows the trip. Before the first one it asks "Where are you driving?". Opens the form as a page of its own |
| Buttons below it | Risk, wind, rain, snow or off |
| Time bar | Date, time, truck position and play |
| Sheet at the bottom | Shows the recommended route, its time and arrival. Goes up for the routes and checkpoints |
| Full-screen button | Leaves only the map and the time bar. Wider screens have it too |

- The sheet is an ordinary scrolling area, so it moves like the rest of the phone. "Show details" and "Show map" do the same without dragging, and "See on map" lowers it after a choice.
- The recommendation names the worst weather on the way, with its time and mile. Pressing it shows the place on the map.
- A colour scale from Low to No travel replaces the legend's letters, which need names to make sense.
- The app can be added to the home screen and then opens without the browser's bars. It still needs a connection.

"When to leave" follows the recommendation. It suggests a later departure only if that avoids High or worse weather. One bar for each hour shows the worst level by height as well as colour, and a slider over the bars reads any hour. "Use this departure" plans the trip for that time.

After a trip is planned, the form shrinks to the trip bar with a "Change" button, so the answer comes first. On a phone it starts that way.

The app opens with a real trip, planned live, so there is a result before anything is typed. It is Sacramento - Reno: short enough to plan quickly, over a mountain pass, and with three clearly different routes.

## Main flow

1. Choose origin and destination from search results.
2. Set departure, load and checkpoint spacing (default 25 miles).
3. Read the recommendation and why it was chosen.
4. Compare cards: miles at each risk level, average risk, distance, time and arrival.
5. Select a route to highlight it, and a checkpoint for its ETA, weather and cause.
6. Move the slider to see the weather develop.

## States

| State | Behaviour |
| --- | --- |
| Loading | The form stays usable; progress is announced |
| Invalid input | Message beside the field |
| Provider failure | Plain explanation and a retry button; the previous result stays |
| Stale weather | Banner with the data's age |
| All routes No Travel | Prominent warning; no route marked as recommended |
| Unknown weather | Shown as Unknown, never as Low |

## State

- **Server data:** TanStack Query.
- **Form and selection:** local React state.
- **Slider hour:** kept inside the slider, which sits beside the cards and not above them, so dragging it does not re-render them.

There is no risk logic here. The map and cards colour the road halfway from each checkpoint to the next, which is how the API counts miles, and a test compares the two.

## API types

The types in `src/api/schema.ts` are generated from the API's schema. After changing the API, run this in `frontend`, with `UV_ENV_FILE=.env` set as in the [README](../README.md):

```bash
uv run --directory ../backend python manage.py spectacular --format openapi-json > src/api/openapi.json
npm run api:types
```

The automated checks fail if either file is out of date.

## Heatmap

1. All 49 hourly frames arrive with the plan.
2. When a plan loads, calculate once how each canvas pixel blends the four grid cells around it, and fade pixels far from any route.
3. For each slider position, recolour the canvas from those saved weights.
4. Draw at most once per display frame, using `requestAnimationFrame`.

Weather is known only along the routes, so the fade shows where the data ends. Users can switch between overall risk, wind, rain and snow. The slider starts at departure, can play by itself, and always shows the date and time; a truck marker shows the position at that hour. Choosing a checkpoint moves the slider to its arrival.

- The colours use the limits that the API sends, so wind, rain and snow change colour exactly where their level changes.
- Weather below Moderate gets fainter towards zero, so a dry hour leaves the map clear. For overall risk, Low is a light blue.
- A cell without data is grey, and does not change the colour of the cells around it.
- The route line shows the risk when the truck arrives. The shading shows one hour everywhere, so the two can differ.

## 3D view

The 3D view adds to the 2D map and uses the same data.

| Element | Driven by |
| --- | --- |
| Terrain and tilted camera | Real elevation data |
| Rain and snow | Forecast rate at that place and hour |
| Wind streaks | Forecast speed and direction |
| Truck | Position at the slider's hour, facing along the road |

- MapLibre draws the terrain. One Three.js layer draws the weather and truck in the same scene.
- The app starts in 2D. Three.js and the terrain load when the user switches to 3D, so they do not delay the first result.
- The view opens at the truck and moves only when the truck would leave the middle of the map. Going back to 2D shows the whole trip again.
- Heavier rain or snow draws more drops or flakes, up to the No Travel limit from the API. Faster wind draws more and longer streaks.
- Weather is blended between cells and fades with distance from the routes in the same way as the shading. Nothing is drawn where the forecast is Unknown.
- The slider and the choice of risk, wind, rain, snow or off work in both views.
- The app returns to 2D, and says why, when the view stays under 20 frames a second for about 5 seconds, when Three.js cannot load, or when the browser takes the graphics card away.
- With reduced motion, the weather is a still picture and the truck jumps instead of driving.
- Animation stops when the tab is hidden or when there is nothing to move.
- Heights are drawn 5 times taller for legibility, and the interface says so. The truck is drawn far larger than life.

## Visual rules

- Colour always has a label or icon with it, and the risk scale is colour-blind safe.
- One risk scale is used on the map, cards and legend. It runs from blue through yellow to dark red.
- The recommendation looks like a green highway guide sign, and like a yellow warning sign when no route is safe. The font, Overpass, comes from US road signs.
- The map credits OpenStreetMap and the other data sources.
- The recommended route is the most prominent. Others stay visible.

## Accessibility

Every control works by keyboard, including the slider. Checkpoints are also available as a list, because map markers are hard to reach with a keyboard or screen reader. Animation respects the reduced-motion setting.
