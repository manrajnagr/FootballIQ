# From two match feeds to one pitch

## Why the join matters

Season tables, match reports and event logs have different identifiers. A score alone cannot identify a game. Even a name can be misleading. OpenFootball writes Bayer 04 Leverkusen while other sources use Bayer Leverkusen. A missing report is preferable to an incorrect lineup.

1. The season determines the league. A click passes the fixture's UTC date, ordered home and away club names, status and final score when available.
2. The adapter folds accents and resolves explicit aliases. It searches the corresponding ESPN competition and requires one matching fixture. It verifies the event ID and both teams again on the returned report. Completed results must agree. Archive matches allow a one-day date difference to accommodate date-only listings. MLS checks the previous scoreboard day when necessary.
3. StatsBomb's competition files are indexed separately by exact date, ordered teams and full-time score. A matching record gives the event file ID. The app requests the large file only when the heatmap is opened.
4. If a feed fails, the UI retains the original score and form. Missing reports, unknown formations and absent coordinates are shown explicitly. The app never projects a formation dot onto a heatmap.

## Measuring events

The ESPN adapter accepts shots with an identified shooter and foul incidents with named participants. It counts each provider play ID only once and excludes ambiguous names. Two participants in a foul can share a location. These coordinates are sparse and follow the source's representation. Shot assists are not placed at the shot location.

The richer StatsBomb layer uses selected action starts, including passes, receipts, pressures and carries. Coordinates are converted from a 120 by 80 field to percentages. A pass and a receipt are distinct records. Counts are neither unique touches nor distance traveled. The event feed does not continuously observe the player.

The pitch bins locations into 60 columns and 40 rows. A Gaussian kernel with a 1.65-cell standard deviation smooths neighboring cells. Each view divides by its own largest density. Equal colors across different players do not imply equal action counts. Show locations reveals the underlying points. Filter by a single action and half before comparing counts.

## Concrete checks

- The featured game is Bayer Leverkusen against Bayern Munich on 10 February 2024. The app found 333 selected events for Eric Dier, including 119 pass starts. Source is [StatsBomb Open Data](https://github.com/statsbomb/open-data), match 3895232.
- Fixture keys matched 34 Bundesliga games from 2023/24, 32 Ligue 1 games from 2022/23 and 26 Ligue 1 games from 2021/22. This is index coverage. Each event file is still requested on demand.
- One completed report from each supported league returned 22 starting players. Future lineups depend on publication, provider changes and network access.
- The tests check aliases, reversed teams, score conflicts, shared foul coordinates, invalid locations, duplicated events, orientation, pitch normalization, escaping player names and malformed formations.

## Running a demo

Start on Overview, click a recent match, then open Lineups and Stats. Choose Player heatmaps in the sidebar to load the featured archive game independently of the league filter. Try Pass and First half. Compare the counts before and after changing the filter. Return to the full match before switching players.

Use a network connection for live summaries and event maps. The archive CSV and evaluation work offline. ESPN is an unofficial source. Check the provider terms before public use. For published analysis from StatsBomb, retain the source credit and use the official logo from the [media pack](https://statsbomb.com/media-pack/). The local app links to the StatsBomb product icon from Hudl. No third-party API credentials, raw event files or match summaries are in the package.

## Engineering discussion

This is a software and data engineering project. The parts worth explaining in an interview are the validation boundary between services, the cost of network calls, the difference between an event and a sensor sample, and the regression test that catches a mirrored coordinate grid. Describe the portions you designed, implemented with AI assistance and verified yourself accurately. No hosted service or hardware tracking system is implied.
